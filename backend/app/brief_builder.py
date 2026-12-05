"""Deterministic brief and prioritized client question builders."""

from app.constants import WEBSITE_PRICE_DECISIONS
from app.schemas import (
    ClientQuestion,
    ProjectType,
    QuestionPriority,
    RawQuestionExtraction,
    ReadinessSummary,
    ValidatedDecision,
    ValidatedDeliverable,
)

DEFAULT_QUESTIONS_BY_DECISION: dict[str, str] = {
    "What is being made": "Could you clarify the exact product or outcome you want built?",
    "Pages": "Which specific pages does the website need (for example: Home, About, Services, Contact)?",
    "Features": "Which specific features or interactive functionality should be included?",
    "Who provides content": "Who will provide the written copy, images, and brand assets?",
    "Deadline": "What is your target delivery or launch date, and is that date fixed?",
    "Definition of done": "How will we know the project is complete and ready for final sign-off?",
    "Budget": "What budget range have you set aside for this project?",
    "Design references": "Do you have any reference sites or brand guidelines whose style you want to match?",
    "Revisions": "How many rounds of revisions do you expect to be included?",
    "Hosting/domain": "Do you already have a domain and hosting account, or do you need help setting them up?",
    "Who provides materials": "Which source materials, files, or copy will you provide before work starts?",
}

PRIORITY_ORDER: dict[QuestionPriority, int] = {"high": 0, "medium": 1, "low": 2}


def _priority_for_decision(
    project_type: ProjectType, decision: ValidatedDecision
) -> QuestionPriority:
    """Assign deterministic question priority based on readiness impact."""
    if decision.reason and "contradict" in decision.reason.casefold():
        return "high"
    if project_type == "website":
        return "high" if decision.decision in WEBSITE_PRICE_DECISIONS else "medium"
    return "high"


def build_client_questions(
    project_type: ProjectType,
    decisions: list[ValidatedDecision],
    raw_questions: list[RawQuestionExtraction],
) -> list[ClientQuestion]:
    """Build a deduplicated, prioritized list of client clarification questions."""
    questions: list[ClientQuestion] = []
    covered_decisions: set[str] = set()

    for decision in decisions:
        if decision.status == "Confirmed":
            continue

        priority = _priority_for_decision(project_type, decision)
        if decision.reason and "contradict" in decision.reason.casefold():
            question_text = (
                f"There are conflicting statements about {decision.decision.lower()}. "
                f"{DEFAULT_QUESTIONS_BY_DECISION.get(decision.decision, 'Which option should we follow?')}"
            )
            reason = decision.reason
        elif decision.status == "Unclear":
            question_text = DEFAULT_QUESTIONS_BY_DECISION.get(
                decision.decision,
                f"Could you clarify the details for {decision.decision}?",
            )
            reason = decision.reason or f"{decision.decision} was mentioned but is not specific enough."
        else:
            question_text = DEFAULT_QUESTIONS_BY_DECISION.get(
                decision.decision,
                f"Could you share your requirements for {decision.decision}?",
            )
            reason = f"{decision.decision} was not confirmed in the original request."

        questions.append(
            ClientQuestion(
                priority=priority,
                question=question_text,
                related_decision=decision.decision,
                reason=reason,
            )
        )
        covered_decisions.add(decision.decision.casefold())

    for raw_q in raw_questions:
        related = raw_q.related_decision.strip() if raw_q.related_decision else None
        if related and related.casefold() in covered_decisions:
            continue
        cleaned_question = raw_q.question.strip()
        if not cleaned_question:
            continue
        questions.append(
            ClientQuestion(
                priority=raw_q.priority,
                question=cleaned_question,
                related_decision=related,
                reason=(raw_q.reason or "Additional clarification identified from request.").strip(),
            )
        )

    questions.sort(key=lambda item: PRIORITY_ORDER[item.priority])
    return questions


def build_project_brief(
    project_type: ProjectType,
    readiness: ReadinessSummary,
    confirmed: list[ValidatedDecision],
    unclear: list[ValidatedDecision],
    missing: list[ValidatedDecision],
    deliverables: list[ValidatedDeliverable],
    questions: list[ClientQuestion],
) -> str:
    """Assemble the initial editable project brief strictly from verified data."""
    type_label = "Website" if project_type == "website" else "Non-Website"
    lines: list[str] = [
        "# Project Brief (Draft)",
        f"Project Type: {type_label}",
        f"Readiness Status: {readiness.status}",
        f"Summary: {readiness.explanation}",
        "",
        "## Confirmed Facts (Quote-Verified)",
    ]

    if confirmed:
        for item in confirmed:
            summary_text = item.summary or item.exact_quote or "Confirmed"
            lines.append(f"- **{item.decision}**: {summary_text}")
            if item.exact_quote:
                lines.append(f'  - Client quote: "{item.exact_quote}"')
    else:
        lines.append("- No confirmed facts verified from the original request yet.")

    lines.extend(["", "## Deliverables"])
    if deliverables:
        for deliv in deliverables:
            if deliv.status == "Confirmed" and deliv.exact_quote:
                lines.append(
                    f'- [Confirmed] {deliv.title} (Quote: "{deliv.exact_quote}")'
                )
            else:
                lines.append(f"- [Tentative - Needs Confirmation] {deliv.title}")
    else:
        lines.append("- No explicit deliverables verified yet.")

    lines.extend(["", "## Unclear Points (Needs Client Confirmation)"])
    if unclear:
        for item in unclear:
            detail = item.reason or "Mentioned, but not specific enough."
            quote_note = f' (Quote: "{item.exact_quote}")' if item.exact_quote else ""
            lines.append(f"- **{item.decision}**: {detail}{quote_note}")
    else:
        lines.append("- None.")

    lines.extend(["", "## Missing Information"])
    if missing:
        for item in missing:
            lines.append(f"- **{item.decision}**: Not confirmed in original request.")
    else:
        lines.append("- None.")

    lines.extend(["", "## Next Questions for Client"])
    if questions:
        for idx, q in enumerate(questions, start=1):
            lines.append(f"{idx}. [{q.priority.upper()}] {q.question}")
    else:
        lines.append("- No open questions remaining.")

    return "\n".join(lines)
