"""Official Google Gen AI SDK wrapper for structured brief extraction."""

import json
import logging
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from app.exceptions import (
    GeminiUpstreamError,
    MalformedModelResponseError,
    MissingApiKeyError,
)
from app.prompts import SYSTEM_INSTRUCTION, build_extraction_prompt
from app.schemas import ProjectType, RawAnalysisExtraction

logger = logging.getLogger("briefready.gemini")


class GeminiAnalyzer:
    """Calls Gemini with structured JSON output and parses RawAnalysisExtraction."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.8-flash",
        timeout_seconds: int = 30,
        client: Any | None = None,
    ) -> None:
        self.api_key = api_key.strip() if api_key else ""
        self.model = model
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
                    response_schema=RawAnalysisExtraction,
                ),
            )
        except genai_errors.APIError as exc:
            logger.warning(
                "Gemini API error (code=%s) for project_type=%s",
                getattr(exc, "code", "unknown"),
                project_type,
            )
            raise GeminiUpstreamError(
                "AI analysis service returned an error. Please try again."
            ) from exc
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
