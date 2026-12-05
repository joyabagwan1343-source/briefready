"""Conservative rule-based fallback extractor when AI services are unavailable.

Never invents requirements, budgets, deadlines, or assumptions.
Every proposed Confirmed item carries an exact verbatim substring verified
downstream by Python's NO QUOTE, NO CLAIM validator.
"""

import re

from app.quote_verifier import normalize_line_endings
from app.schemas import (
    ProjectType,
    RawAnalysisExtraction,
    RawDecisionExtraction,
    RawDeliverableExtraction,
)

_MONTH_DATE_RE = re.compile(
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{1,2}(?:,\s*\d{4})?\b|\b\d{4}-\d{2}-\d{2}\b",
    re.IGNORECASE,
)
_VAGUE_DEADLINE_RE = re.compile(
    r"\b(?:soon|asap|next\s+(?:week|month)|ideally\s+ready[^.!?\n]*|before\s+our\s+demo\s+day[^.!?\n]*)\b",
    re.IGNORECASE,
)
_CURRENCY_RE = re.compile(
    r"(?:[$€£]\s?\d[\d,]*(?:\.\d{2})?(?:\s*[kKmM])?|\b(?:USD|EUR|GBP|INR)\s*\d[\d,]*)",
    re.IGNORECASE,
)
_VAGUE_BUDGET_RE = re.compile(
    r"\b(?:affordable|cheap|flexible\s+budget|tight\s+budget|budget\s+is\s+tbd)\b",
    re.IGNORECASE,
)
_WEBSITE_WHAT_RE = re.compile(
    r"(?:\b\d+[-\s]page\s+)?(?:marketing\s+|company\s+|portfolio\s+|e-commerce\s+|landing\s+page\s+)?website(?:\s+for\s+[^.!?\n]+)?",
    re.IGNORECASE,
)
_NON_WEBSITE_WHAT_RE = re.compile(
    r"(?:\b\d+[-\s]slide\s+)?(?:investor\s+pitch\s+deck|pitch\s+deck|mobile\s+app|brand\s+style\s+guide|logo\s+design)(?:\s+for\s+[^.!?\n]+)?",
    re.IGNORECASE,
)
_PAGES_EXACT_RE = re.compile(
    r"\b(?:[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?,\s*)+(?:and\s+)?[A-Z][a-zA-Z]+\s+pages?\b"
    r"|\b\d+[-\s]pages?\b",
)
_PAGES_VAGUE_RE = re.compile(r"\b(?:a\s+few\s+pages|several\s+pages|some\s+pages)\b", re.IGNORECASE)
_FEATURES_RE = re.compile(
    r"\b(?:appointment\s+booking\s+request\s+form|contact\s+form|booking\s+form|"
    r"google\s+maps\s+location\s+embed|google\s+maps\s+embed|newsletter\s+signup|"
    r"e-commerce\s+checkout|user\s+login|payment\s+integration)\b",
    re.IGNORECASE,
)
_CONTENT_PROVIDER_RE = re.compile(
    r"\b(?:We|I|Client|Our\s+team)\s+will\s+(?:provide|supply|send(?:\s+over)?)\s+[^.!?\n]+",
    re.IGNORECASE,
)
_DONE_RE = re.compile(
    r"\b(?:Definition\s+of\s+done\s+is|Done\s+means|ready\s+for\s+sign-off\s+when)[^.!?\n]+",
    re.IGNORECASE,
)
_DESIGN_URL_RE = re.compile(
    r"(?:https?://[^\s,]+|\b[a-z0-9-]+\.(?:com|io|org|net|co|design|dev)\b|brand\s+guidelines)",
    re.IGNORECASE,
)
_DESIGN_VAGUE_RE = re.compile(
    r"\b(?:looking\s+(?:super\s+)?(?:modern|clean|sleek|minimalist)|"
    r"feel\s+(?:crisp|modern|clean|trustworthy)[^.!?\n]*|"
    r"modern\s+and\s+clean|crisp\s+and\s+trustworthy)\b",
    re.IGNORECASE,
)
_REVISIONS_EXACT_RE = re.compile(
    r"\b\d+\s+(?:rounds?\s+of\s+)?revisions?\b",
    re.IGNORECASE,
)
_REVISIONS_VAGUE_RE = re.compile(r"\brevisions?\b", re.IGNORECASE)
_HOSTING_RE = re.compile(
    r"\b(?:own\s+our\s+domain(?:\s+and\s+hosting[^.!?\n]*)?|"
    r"hosting\s+on\s+[A-Za-z0-9_-]+|already\s+have\s+hosting[^.!?\n]*)\b",
    re.IGNORECASE,
)


def _add_date_decision(text: str, decisions: list[RawDecisionExtraction]) -> None:
    date_matches = _MONTH_DATE_RE.findall(text)
    distinct_dates = list(dict.fromkeys(m.strip() for m in date_matches))
    if len(distinct_dates) > 1:
        for quote in distinct_dates:
            decisions.append(
                RawDecisionExtraction(
                    decision="Deadline",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                    is_contradictory=True,
                )
            )
        return
    if len(distinct_dates) == 1:
        quote = distinct_dates[0]
        decisions.append(
            RawDecisionExtraction(
                decision="Deadline",
                status="Confirmed",
                summary=f"Target date: {quote}",
                exact_quote=quote,
            )
        )
        return

    vague_match = _VAGUE_DEADLINE_RE.search(text)
    if vague_match:
        decisions.append(
            RawDecisionExtraction(
                decision="Deadline",
                status="Unclear",
                summary="Approximate timing mentioned without a fixed date.",
                exact_quote=vague_match.group(0),
                reason="Timing phrase is relative or approximate; a specific calendar date is needed.",
            )
        )


def _add_budget_decision(text: str, decisions: list[RawDecisionExtraction]) -> None:
    budget_matches = _CURRENCY_RE.findall(text)
    distinct_amounts = list(dict.fromkeys(m.strip() for m in budget_matches))
    if len(distinct_amounts) > 1:
        for quote in distinct_amounts:
            decisions.append(
                RawDecisionExtraction(
                    decision="Budget",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                    is_contradictory=True,
                )
            )
        return
    if len(distinct_amounts) == 1:
        quote = distinct_amounts[0]
        decisions.append(
            RawDecisionExtraction(
                decision="Budget",
                status="Confirmed",
                summary=f"Stated budget: {quote}",
                exact_quote=quote,
            )
        )
        return

    vague_match = _VAGUE_BUDGET_RE.search(text)
    if vague_match:
        decisions.append(
            RawDecisionExtraction(
                decision="Budget",
                status="Unclear",
                summary="Budget mentioned vaguely without a number.",
                exact_quote=vague_match.group(0),
                reason="No concrete budget figure or range was stated.",
            )
        )


def extract_with_rule_based_fallback(
    client_message: str,
    project_type: ProjectType,
) -> RawAnalysisExtraction:
    """Extract only explicit verbatim quote-backed items without inventing claims."""
    text = normalize_line_endings(client_message)
    decisions: list[RawDecisionExtraction] = []
    deliverables: list[RawDeliverableExtraction] = []

    if project_type == "website":
        what_match = _WEBSITE_WHAT_RE.search(text)
        if what_match:
            quote = what_match.group(0).strip()
            decisions.append(
                RawDecisionExtraction(
                    decision="What is being made",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                )
            )
            deliverables.append(
                RawDeliverableExtraction(
                    title=quote,
                    status="Confirmed",
                    exact_quote=quote,
                )
            )

        pages_match = _PAGES_EXACT_RE.search(text)
        if pages_match:
            quote = pages_match.group(0).strip()
            decisions.append(
                RawDecisionExtraction(
                    decision="Pages",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                )
            )
        else:
            vague_pages = _PAGES_VAGUE_RE.search(text)
            if vague_pages:
                decisions.append(
                    RawDecisionExtraction(
                        decision="Pages",
                        status="Unclear",
                        summary="Page count is vague.",
                        exact_quote=vague_pages.group(0),
                        reason="Exact list of pages was not specified.",
                    )
                )

        feature_matches = _FEATURES_RE.findall(text)
        if feature_matches:
            first_quote = feature_matches[0].strip()
            combined = ", ".join(dict.fromkeys(m.strip() for m in feature_matches))
            decisions.append(
                RawDecisionExtraction(
                    decision="Features",
                    status="Confirmed",
                    summary=combined,
                    exact_quote=first_quote,
                )
            )
            for feat in dict.fromkeys(m.strip() for m in feature_matches):
                deliverables.append(
                    RawDeliverableExtraction(
                        title=feat,
                        status="Confirmed",
                        exact_quote=feat,
                    )
                )

        content_match = _CONTENT_PROVIDER_RE.search(text)
        if content_match:
            quote = content_match.group(0).strip()
            decisions.append(
                RawDecisionExtraction(
                    decision="Who provides content",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                )
            )

        _add_date_decision(text, decisions)

        done_match = _DONE_RE.search(text)
        if done_match:
            quote = done_match.group(0).strip()
            decisions.append(
                RawDecisionExtraction(
                    decision="Definition of done",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                )
            )

        _add_budget_decision(text, decisions)

        design_url = _DESIGN_URL_RE.search(text)
        if design_url:
            quote = design_url.group(0).strip()
            decisions.append(
                RawDecisionExtraction(
                    decision="Design references",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                )
            )
        else:
            design_vague = _DESIGN_VAGUE_RE.search(text)
            if design_vague:
                decisions.append(
                    RawDecisionExtraction(
                        decision="Design references",
                        status="Unclear",
                        summary="Subjective aesthetic wording used without reference examples.",
                        exact_quote=design_vague.group(0).strip(),
                        reason="Style adjectives are subjective without concrete reference sites or brand assets.",
                    )
                )

        revisions_exact = _REVISIONS_EXACT_RE.search(text)
        if revisions_exact:
            quote = revisions_exact.group(0).strip()
            decisions.append(
                RawDecisionExtraction(
                    decision="Revisions",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                )
            )
        else:
            revisions_vague = _REVISIONS_VAGUE_RE.search(text)
            if revisions_vague:
                decisions.append(
                    RawDecisionExtraction(
                        decision="Revisions",
                        status="Unclear",
                        summary="Revisions mentioned without a specific round limit.",
                        exact_quote=revisions_vague.group(0).strip(),
                        reason="Exact number of included revision rounds was not specified.",
                    )
                )

        hosting_match = _HOSTING_RE.search(text)
        if hosting_match:
            quote = hosting_match.group(0).strip()
            decisions.append(
                RawDecisionExtraction(
                    decision="Hosting/domain",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                )
            )

    else:
        what_match = _NON_WEBSITE_WHAT_RE.search(text)
        if what_match:
            quote = what_match.group(0).strip()
            decisions.append(
                RawDecisionExtraction(
                    decision="What is being made",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                )
            )
            deliverables.append(
                RawDeliverableExtraction(
                    title=quote,
                    status="Confirmed",
                    exact_quote=quote,
                )
            )

        _add_date_decision(text, decisions)

        materials_match = _CONTENT_PROVIDER_RE.search(text)
        if materials_match:
            quote = materials_match.group(0).strip()
            decisions.append(
                RawDecisionExtraction(
                    decision="Who provides materials",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                )
            )

        _add_budget_decision(text, decisions)

        done_match = _DONE_RE.search(text)
        if done_match:
            quote = done_match.group(0).strip()
            decisions.append(
                RawDecisionExtraction(
                    decision="Definition of done",
                    status="Confirmed",
                    summary=quote,
                    exact_quote=quote,
                )
            )
        else:
            design_vague = _DESIGN_VAGUE_RE.search(text)
            if design_vague:
                decisions.append(
                    RawDecisionExtraction(
                        decision="Definition of done",
                        status="Unclear",
                        summary="Subjective quality wording without acceptance criteria.",
                        exact_quote=design_vague.group(0).strip(),
                        reason="Subjective quality wording is not a concrete sign-off criterion.",
                    )
                )

    return RawAnalysisExtraction(
        project_type=project_type,
        decisions=decisions,
        deliverables=deliverables,
        questions=[],
    )
