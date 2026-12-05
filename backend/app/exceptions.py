"""Custom exceptions for BriefReady input, AI, and validation errors."""


class BriefReadyError(Exception):
    """Base exception for BriefReady domain errors."""


class EmptyClientRequestError(BriefReadyError):
    """Raised when the client request text is empty or whitespace only."""


class ClientRequestTooLongError(BriefReadyError):
    """Raised when the client request exceeds the maximum allowed length."""


class InvalidExtractionError(BriefReadyError):
    """Raised when structured extraction data fails validation."""


class MissingApiKeyError(BriefReadyError):
    """Raised when GEMINI_API_KEY is missing or empty."""


class GeminiUpstreamError(BriefReadyError):
    """Raised when the Gemini API call fails or times out."""


class GeminiRegionUnsupportedError(GeminiUpstreamError):
    """Raised when Gemini rejects the server region (400 FAILED_PRECONDITION)."""


class MalformedModelResponseError(BriefReadyError):
    """Raised when Gemini returns empty, non-JSON, or schema-invalid output."""
