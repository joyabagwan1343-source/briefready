"""Official Google Gen AI SDK wrapper for structured brief extraction."""

import json
import logging
import re
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from app.exceptions import (
    GeminiRegionUnsupportedError,
    GeminiUpstreamError,
    MalformedModelResponseError,
    MissingApiKeyError,
)
from app.prompts import SYSTEM_INSTRUCTION, build_extraction_prompt
from app.schemas import ProjectType, RawAnalysisExtraction

logger = logging.getLogger("briefready.gemini")

_SECRET_PATTERN = re.compile(r"(?:AQ\.|AIza)[A-Za-z0-9._-]{8,}")

# Simplified OpenAPI-subset Schema for Gemini response_schema compatibility.
# Avoids Pydantic JSON Schema constructs (default, minLength, $defs, anyOf)
# that can cause HTTP 400 INVALID_ARGUMENT rejections across Gemini endpoints,
# while RawAnalysisExtraction.model_validate_json() still enforces full validation.
GEMINI_EXTRACTION_SCHEMA = types.Schema(
    type=types.Type.OBJECT,
    required=["project_type", "decisions", "deliverables", "questions"],
    properties={
        "project_type": types.Schema(
            type=types.Type.STRING,
            enum=["website", "non_website"],
            description="Must match the requested project_type ('website' or 'non_website').",
        ),
        "decisions": types.Schema(
            type=types.Type.ARRAY,
            description="Evaluated entries for every decision in the active checklist.",
            items=types.Schema(
                type=types.Type.OBJECT,
                required=["decision", "status", "is_contradictory"],
                properties={
                    "decision": types.Schema(
                        type=types.Type.STRING,
                        description="Exact checklist decision name (e.g., 'Budget', 'Deadline').",
                    ),
                    "status": types.Schema(
                        type=types.Type.STRING,
                        enum=["Confirmed", "Unclear", "Missing"],
                        description="One of 'Confirmed', 'Unclear', or 'Missing'.",
                    ),
                    "summary": types.Schema(
                        type=types.Type.STRING,
                        nullable=True,
                        description="Short factual summary if Confirmed or Unclear; null if Missing.",
                    ),
                    "exact_quote": types.Schema(
                        type=types.Type.STRING,
                        nullable=True,
                        description="Exact verbatim substring copied from the client message, or null.",
                    ),
                    "reason": types.Schema(
                        type=types.Type.STRING,
                        nullable=True,
                        description="Why this decision is Unclear, Missing, or contradictory.",
                    ),
                    "is_contradictory": types.Schema(
                        type=types.Type.BOOLEAN,
                        description="True if conflicting statements exist for this decision.",
                    ),
                },
            ),
        ),
        "deliverables": types.Schema(
            type=types.Type.ARRAY,
            description="Deliverables explicitly requested or implied in the client message.",
            items=types.Schema(
                type=types.Type.OBJECT,
                required=["title", "status"],
                properties={
                    "title": types.Schema(
                        type=types.Type.STRING,
                        description="Short name of a requested deliverable.",
                    ),
                    "status": types.Schema(
                        type=types.Type.STRING,
                        enum=["Confirmed", "Tentative"],
                        description="'Confirmed' only with an exact quote; otherwise 'Tentative'.",
                    ),
                    "exact_quote": types.Schema(
                        type=types.Type.STRING,
                        nullable=True,
                        description="Exact verbatim substring supporting this deliverable, or null.",
                    ),
                },
            ),
        ),
        "questions": types.Schema(
            type=types.Type.ARRAY,
            description="Suggested clarification questions for unclear or missing details.",
            items=types.Schema(
                type=types.Type.OBJECT,
                required=["question", "priority"],
                properties={
                    "question": types.Schema(
                        type=types.Type.STRING,
                        description="Clear, polite clarification question to ask the client.",
                    ),
                    "priority": types.Schema(
                        type=types.Type.STRING,
                        enum=["high", "medium", "low"],
                        description="Priority level: 'high', 'medium', or 'low'.",
                    ),
                    "related_decision": types.Schema(
                        type=types.Type.STRING,
                        nullable=True,
                        description="Checklist decision this question helps clarify, if any.",
                    ),
                    "reason": types.Schema(
                        type=types.Type.STRING,
                        nullable=True,
                        description="Brief explanation of why this question matters.",
                    ),
                },
            ),
        ),
    },
)


def _normalize_api_key(raw_key: str) -> str:
    """Strip whitespace and accidental surrounding quotes from env var values."""
    if not raw_key:
        return ""
    cleaned = raw_key.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1].strip()
    return cleaned


def _sanitize_error_detail(message: str | None) -> str:
    """Redact potential API key tokens and truncate upstream error text for logs."""
    if not message:
        return ""
    redacted = _SECRET_PATTERN.sub("[REDACTED]", message)
    return " ".join(redacted.split())[:240]


def _is_region_unsupported_error(
    code: Any, status_text: str, detail: str
) -> bool:
    """Return True when Gemini blocks the hosting region (400 FAILED_PRECONDITION)."""
    lowered = detail.lower()
    return code == 400 and (
        "location" in lowered
        or "region" in lowered
        or status_text == "FAILED_PRECONDITION"
    )


def _classify_api_error_message(code: Any, status_text: str, detail: str) -> str:
    """Return a safe user-facing error message without leaking keys or internals."""
    lowered = detail.lower()
    if code == 400:
        if "api key" in lowered or "api_key" in lowered:
            return (
                "Server Gemini API key was rejected by Google. "
                "Verify GEMINI_API_KEY in the backend environment."
            )
        if _is_region_unsupported_error(code, status_text, detail):
            return (
                "Gemini API is not available from this backend server's hosting region "
                "(HTTP 400 FAILED_PRECONDITION). Move the backend to a supported US region "
                "(such as Render Oregon/Ohio), configure an alternative AI provider, or use "
                "the quote-verified rule-based analyzer."
            )
        return "AI analysis service rejected the request format (HTTP 400). Please try again."
    if code == 429 or status_text == "RESOURCE_EXHAUSTED":
        return "AI service quota or rate limit was reached. Please wait a moment and try again."
    if code == 504 or status_text == "DEADLINE_EXCEEDED":
        return "AI analysis request timed out upstream. Please try again."
    return "AI analysis service returned an error. Please try again."


class GeminiAnalyzer:
    """Calls Gemini with structured JSON output and parses RawAnalysisExtraction."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.6-flash",
        timeout_seconds: int = 30,
        client: Any | None = None,
    ) -> None:
        self.api_key = _normalize_api_key(api_key)
        self.model = model.strip() if model else "gemini-3.6-flash"
        self.timeout_seconds = timeout_seconds
        self._injected_client = client

    def _get_client(self) -> Any:
        """Create or return the Google Gen AI client using server-side credentials."""
        if not self.api_key:
            raise MissingApiKeyError(
                "Gemini API key is not configured on the server. "
                "Set GEMINI_API_KEY in backend/.env."
            )
        if self._injected_client is not None:
            return self._injected_client

        return genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(timeout=self.timeout_seconds * 1000),
        )

    def extract_analysis(
        self,
        client_message: str,
        project_type: ProjectType,
    ) -> RawAnalysisExtraction:
        """Send client_message to Gemini and return unverified RawAnalysisExtraction."""
        client = self._get_client()
        prompt = build_extraction_prompt(
            client_message=client_message,
            project_type=project_type,
        )

        try:
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                    response_schema=GEMINI_EXTRACTION_SCHEMA,
                ),
            )
        except genai_errors.APIError as exc:
            code = getattr(exc, "code", "unknown")
            status_text = str(getattr(exc, "status", "unknown"))
            safe_detail = _sanitize_error_detail(getattr(exc, "message", None))
            logger.warning(
                "Gemini API error (code=%s status=%s model=%s) for project_type=%s: %s",
                code,
                status_text,
                self.model,
                project_type,
                safe_detail or "no detail",
            )
            message = _classify_api_error_message(code, status_text, safe_detail)
            if _is_region_unsupported_error(code, status_text, safe_detail):
                raise GeminiRegionUnsupportedError(message) from exc
            raise GeminiUpstreamError(message) from exc
        except TimeoutError as exc:
            logger.warning("Gemini request timed out after %ss", self.timeout_seconds)
            raise GeminiUpstreamError(
                "AI analysis request timed out. Please try again."
            ) from exc
        except Exception as exc:
            logger.warning(
                "Unexpected Gemini client failure (%s)", type(exc).__name__
            )
            raise GeminiUpstreamError(
                "Unable to reach AI analysis service right now. Please try again."
            ) from exc

        raw_text = getattr(response, "text", None)
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise MalformedModelResponseError(
                "AI model returned an empty response."
            )

        try:
            extraction = RawAnalysisExtraction.model_validate_json(raw_text)
        except (ValidationError, json.JSONDecodeError, ValueError) as exc:
            logger.warning(
                "Malformed structured JSON from Gemini (%s)", type(exc).__name__
            )
            raise MalformedModelResponseError(
                "AI model returned malformed JSON that did not match the expected schema."
            ) from exc

        # Enforce the user-selected checklist type regardless of what the model echoed.
        extraction.project_type = project_type
        return extraction
