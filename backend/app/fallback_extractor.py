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
    r"(?:[^.!?\n]*\bbudget\b[^.!?\n]*"
    r"|\b(?:affordable|cheap|cost[- ]effective|low[- ]cost)\b[^.!?\n]*)",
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
_NAMED_PAGES_PREFIX_RE = re.compile(
    r"\b(?:(?i:the)\s+)?(?i:pages?)\s+(?i:should\s+include|will\s+include|include|are|:)\s+"
    r"[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?"
    r"(?:\s*,\s*[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)*"
    r"(?:\s*,?\s*(?i:and)\s+[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)?",
)
_NAMED_PAGES_SUFFIX_RE = re.compile(
    r"\b(?:[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?\s*,\s*)+"
    r"(?:\s*and\s+)?[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?\s+pages?\b",
)
_PAGE_COUNT_ONLY_RE = re.compile(r"\b\d+[-\s]pages?\b", re.IGNORECASE)
_PAGES_VAGUE_RE = re.compile(
    r"\b(?:a\s+few\s+pages|several\s+pages|some\s+pages)\b", re.IGNORECASE
)
_FEATURES_RE = re.compile(
    r"\b(?:appointment\s+booking\s+request\s+form|contact\s+form|booking\s+form|"
    r"google\s+maps\s+location\s+embed|google\s+maps\s+embed|photo\s+gallery|"
    r"image\s+gallery|portfolio\s+gallery|newsletter\s+signup|"
    r"e-commerce\s+checkout|user\s+login|payment\s+integration|"
    r"client\s+testimonials|blog\s+section|live\s+chat)\b",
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
_DESIGN_VAGUE_PHRASE_RE = re.compile(
    r"\b(?:(?:make\s+it\s+)?simple\s+and\s+professional|"
    r"looking\s+(?:super\s+)?(?:modern|clean|sleek|minimalist)|"
    r"feel\s+(?:crisp|modern|clean|trustworthy)[^.!?\n]*|"
    r"modern\s+and\s+clean|crisp\s+and\s+trustworthy)\b",
    re.IGNORECASE,
)
_DESIGN_VAGUE_WORD_RE = re.compile(r"\bmodern\b", re.IGNORECASE)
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
                exact_quote=vague_match.group(0).strip(),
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
        quote = vague_match.group(0).strip()
        decisions.append(
            RawDecisionExtraction(
                decision="Budget",
                status="Unclear",
                summary="Budget was mentioned, but no finalized amount or range was confirmed.",
                exact_quote=quote,
                reason="Budget is mentioned without a finalized figure or range.",
            )
        )


def _extract_pages_decision(text: str) -> RawDecisionExtraction | None:
    """Extract explicitly named pages first, falling back to vague/count checks."""
    prefix_match = _NAMED_PAGES_PREFIX_RE.search(text)
    if prefix_match:
        quote = prefix_match.group(0).strip()
        raw_list = re.sub(
            r"^(?:the\s+)?pages?\s+(?:should\s+include|will\s+include|include|are|:)\s+",
            "",
            quote,
            flags=re.IGNORECASE,
        )
        page_names = [
            part.strip()
            for part in re.split(r"\s*,\s*|\s+and\s+", raw_list)
            if part.strip()
        ]
        return RawDecisionExtraction(
            decision="Pages",
            status="Confirmed",
            summary=f"{len(page_names)} named pages: {', '.join(page_names)}",
            exact_quote=quote,
        )

    suffix_match = _NAMED_PAGES_SUFFIX_RE.search(text)
    if suffix_match:
        quote = suffix_match.group(0).strip()
        return RawDecisionExtraction(
            decision="Pages",
            status="Confirmed",
            summary=quote,
            exact_quote=quote,
        )

    count_only = _PAGE_COUNT_ONLY_RE.search(text)
    if count_only:
        return RawDecisionExtraction(
            decision="Pages",
            status="Unclear",
            summary="Page count mentioned without naming the specific pages.",
            exact_quote=count_only.group(0).strip(),
            reason="Total page count is mentioned, but the exact page names are not listed.",
        )

    vague_pages = _PAGES_VAGUE_RE.search(text)
    if vague_pages:
        return RawDecisionExtraction(
            decision="Pages",
            status="Unclear",
            summary="Page count is vague.",
            exact_quote=vague_pages.group(0).strip(),
            reason="Exact list of pages was not specified.",
        )

    return None


def _extract_features(
    text: str,
    decisions: list[RawDecisionExtraction],
    deliverables: list[RawDeliverableExtraction],
) -> None:
    """Extract explicit feature matches, grouping contiguous sentence features."""
    matches = list(_FEATURES_RE.finditer(text))
    if not matches:
        return

    seen_titles: set[str] = set()
    for match in matches:
        title = match.group(0).strip()
        key = title.casefold()
        if key not in seen_titles:
            seen_titles.add(key)
            deliverables.append(
                RawDeliverableExtraction(
                    title=title,
                    status="Confirmed",
                    exact_quote=title,
                )
            )

    # Find the contiguous slice of features within the same sentence so exact_quote
    # remains verbatim in text while covering all co-located features.
    first_match = matches[0]
    same_sentence_matches = [first_match]
    for candidate in matches[1:]:
        between = text[same_sentence_matches[-1].end() : candidate.start()]
        if any(sep in between for sep in (".", "!", "?", "\n")):
            break
        same_sentence_matches.append(candidate)

    combined_quote = text[
        same_sentence_matches[0].start() : same_sentence_matches[-1].end()
    ].strip()
    feature_names = list(
        dict.fromkeys(m.group(0).strip() for m in same_sentence_matches)
    )
    decisions.append(
        RawDecisionExtraction(
            decision="Features",
            status="Confirmed",
            summary=", ".join(feature_names),
            exact_quote=combined_quote,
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

        pages_decision = _extract_pages_decision(text)
        if pages_decision is not None:
            decisions.append(pages_decision)

        _extract_features(text, decisions, deliverables)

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
            design_vague = _DESIGN_VAGUE_PHRASE_RE.search(text) or _DESIGN_VAGUE_WORD_RE.search(text)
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
            design_vague = _DESIGN_VAGUE_PHRASE_RE.search(text) or _DESIGN_VAGUE_WORD_RE.search(text)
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
