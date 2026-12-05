"""Custom exceptions for BriefReady input and validation errors."""


class BriefReadyError(Exception):
    """Base exception for BriefReady domain errors."""


class EmptyClientRequestError(BriefReadyError):
    """Raised when the client request text is empty or whitespace only."""


class ClientRequestTooLongError(BriefReadyError):
    """Raised when the client request exceeds the maximum allowed length."""


class InvalidExtractionError(BriefReadyError):
    """Raised when structured extraction data fails validation."""
