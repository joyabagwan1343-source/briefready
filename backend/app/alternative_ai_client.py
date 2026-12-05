"""Optional compliant OpenAI-compatible AI provider fallback."""

import json
import logging
import re

import httpx
from pydantic import ValidationError

from app.exceptions import (
    GeminiUpstreamError,
    MalformedModelResponseError,
    MissingApiKeyError,
)
from app.prompts import SYSTEM_INSTRUCTION, build_extraction_prompt
from app.schemas import ProjectType, RawAnalysisExtraction

logger = logging.getLogger("briefready.alternative_ai")

_KEY_REDACTION_PATTERN = re.compile(r"\b(?:sk-|gsk_|AQ\.|AIza)[A-Za-z0-9._-]{8,}")


def _clean_secret(raw_value: str) -> str:
    """Strip whitespace and accidental surrounding quotes from API keys."""
    if not raw_value:
        return ""
    cleaned = raw_value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1].strip()
    return cleaned


class AlternativeAIAnalyzer:
    """Calls an OpenAI-compatible chat completions API when Gemini is unavailable."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.groq.com/openai/v1",
        model: str = "llama-3.3-70b-versatile",
        timeout_seconds: int = 30,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = _clean_secret(api_key)
        self.base_url = base_url.rstrip("/")
        self.model = model.strip()
        self.timeout_seconds = timeout_seconds
        self._injected_http_client = http_client

    @property
    def is_configured(self) -> bool:
        """Return True when an alternative AI API key is configured."""
        return bool(self.api_key)

    def extract_analysis(
        self,
        client_message: str,
        project_type: ProjectType,
    ) -> RawAnalysisExtraction:
        """Extract RawAnalysisExtraction JSON from an OpenAI-compatible endpoint."""
        if not self.api_key:
            raise MissingApiKeyError("Alternative AI provider API key is not configured.")

        schema_json = json.dumps(RawAnalysisExtraction.model_json_schema())
        user_prompt = (
            f"{build_extraction_prompt(client_message=client_message, project_type=project_type)}\n\n"
            "Respond with a single JSON object matching this JSON Schema:\n"
            f"{schema_json}"
        )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_INSTRUCTION},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.1,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        endpoint = f"{self.base_url}/chat/completions"

        try:
            if self._injected_http_client is not None:
                response = self._injected_http_client.post(
                    endpoint,
                    json=payload,
                    headers=headers,
                    timeout=self.timeout_seconds,
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.post(endpoint, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            logger.warning("Alternative AI request timed out after %ss", self.timeout_seconds)
            raise GeminiUpstreamError("Alternative AI analysis timed out.") from exc
        except httpx.HTTPError as exc:
            logger.warning("Alternative AI HTTP failure (%s)", type(exc).__name__)
            raise GeminiUpstreamError("Unable to reach alternative AI provider.") from exc

        if response.status_code >= 400:
            sanitized = _KEY_REDACTION_PATTERN.sub("[REDACTED]", response.text[:200])
            logger.warning(
                "Alternative AI returned status=%s model=%s: %s",
                response.status_code,
                self.model,
                " ".join(sanitized.split()),
            )
            raise GeminiUpstreamError(
                f"Alternative AI provider returned HTTP {response.status_code}."
            )

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            extraction = RawAnalysisExtraction.model_validate_json(content)
        except (KeyError, IndexError, TypeError, ValidationError, json.JSONDecodeError) as exc:
            logger.warning("Malformed alternative AI JSON (%s)", type(exc).__name__)
            raise MalformedModelResponseError(
                "Alternative AI returned malformed JSON."
            ) from exc

        extraction.project_type = project_type
        return extraction
