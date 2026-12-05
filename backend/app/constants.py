"""Canonical decision checklists and validation constants for BriefReady."""

from typing import Final

WEBSITE_DECISIONS: Final[tuple[str, ...]] = (
    "What is being made",
    "Pages",
    "Features",
    "Who provides content",
    "Deadline",
    "Definition of done",
    "Budget",
    "Design references",
    "Revisions",
    "Hosting/domain",
)

# Decisions 1-6 determine whether a website project is "Ready to give a price".
WEBSITE_PRICE_DECISIONS: Final[tuple[str, ...]] = WEBSITE_DECISIONS[:6]

NON_WEBSITE_DECISIONS: Final[tuple[str, ...]] = (
    "What is being made",
    "Deadline",
    "Who provides materials",
    "Budget",
    "Definition of done",
)

CHECKLISTS_BY_PROJECT_TYPE: Final[dict[str, tuple[str, ...]]] = {
    "website": WEBSITE_DECISIONS,
    "non_website": NON_WEBSITE_DECISIONS,
}

# Trivial filler words that cannot serve as meaningful proof of a client claim.
TRIVIAL_QUOTE_WORDS: Final[frozenset[str]] = frozenset(
    {
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "is",
        "are",
        "was",
        "were",
        "to",
        "of",
        "in",
        "for",
        "on",
        "with",
        "we",
        "i",
        "it",
        "this",
        "that",
        "yes",
        "no",
        "ok",
        "hi",
        "hello",
    }
)

MAX_CLIENT_MESSAGE_LENGTH: Final[int] = 15_000
