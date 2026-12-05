"""Deterministic quote verification implementing the NO QUOTE, NO CLAIM rule."""

from dataclasses import dataclass

from app.constants import TRIVIAL_QUOTE_WORDS


@dataclass(frozen=True)
class QuoteCheckResult:
    """Result of checking a supporting quote against the original client text."""

    is_valid: bool
    quote: str | None = None
    start_index: int | None = None
    end_index: int | None = None
    reason: str | None = None


def normalize_line_endings(text: str) -> str:
    """Normalize CRLF/CR line breaks to LF without altering words or casing."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def verify_exact_quote(client_message: str, quote: str | None) -> QuoteCheckResult:
    """Verify that a supporting quote exists verbatim inside client_message."""
    if quote is None:
        return QuoteCheckResult(is_valid=False, reason="Missing supporting quotation.")

    cleaned_quote = normalize_line_endings(quote).strip()
    if not cleaned_quote:
        return QuoteCheckResult(
            is_valid=False, reason="Supporting quotation is empty."
        )

    if len(cleaned_quote) < 2 or not any(ch.isalnum() for ch in cleaned_quote):
        return QuoteCheckResult(
            is_valid=False,
            reason="Supporting quotation is too short or contains no alphanumeric text.",
        )

    if cleaned_quote.casefold() in TRIVIAL_QUOTE_WORDS:
        return QuoteCheckResult(
            is_valid=False,
            reason="Supporting quotation is a trivial filler word and cannot prove a claim.",
        )

    normalized_message = normalize_line_endings(client_message)
    start_index = normalized_message.find(cleaned_quote)
    if start_index == -1:
        return QuoteCheckResult(
            is_valid=False,
            reason="Quotation was not found verbatim in the original client request.",
        )

    return QuoteCheckResult(
        is_valid=True,
        quote=cleaned_quote,
        start_index=start_index,
        end_index=start_index + len(cleaned_quote),
    )
