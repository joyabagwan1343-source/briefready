"""Deterministic Python validation engine enforcing NO QUOTE, NO CLAIM."""

from collections import defaultdict

from app.brief_builder import build_client_questions, build_project_brief
from app.constants import (
    CHECKLISTS_BY_PROJECT_TYPE,
    MAX_CLIENT_MESSAGE_LENGTH,
    WEBSITE_PRICE_DECISIONS,
)
from app.exceptions import (
    ClientRequestTooLongError,
    EmptyClientRequestError,
    InvalidExtractionError,
)
from app.quote_verifier import QuoteCheckResult, verify_exact_quote
from app.schemas import (
    BriefAnalysisResult,
    ProjectType,
    RawAnalysisExtraction,
    RawDecisionExtraction,
    RawDeliverableExtraction,
    ReadinessSummary,
    RejectedClaimRecord,
    ValidatedDecision,
    ValidatedDeliverable,
    VerificationAudit,
)


def validate_client_request(client_message: str) -> str:
    """Validate that the incoming client message is non-empty and within bounds."""
    if not isinstance(client_message, str) or not client_message.strip():
        raise EmptyClientRequestError(
            "Client request is empty. Please paste a client message to analyze."
        )
    if len(client_message) > MAX_CLIENT_MESSAGE_LENGTH:
        raise ClientRequestTooLongError(
            f"Client request exceeds {MAX_CLIENT_MESSAGE_LENGTH} characters."
        )
    return client_message


def _resolve_single_decision(
    decision_name: str,
    entries: list[RawDecisionExtraction],
    client_message: str,
    audit: VerificationAudit,
) -> ValidatedDecision:
    """Verify quotes, detect contradictions, and resolve one checklist decision."""
    if not entries:
        return ValidatedDecision(
            decision=decision_name,
            status="Missing",
            reason="Not mentioned in the original client request.",
        )

    valid_confirmed: list[tuple[RawDecisionExtraction, QuoteCheckResult]] = []
    unclear_entries: list[tuple[RawDecisionExtraction, QuoteCheckResult | None]] = []
    has_missing_entry = False
    explicit_contradiction = any(entry.is_contradictory for entry in entries)

    for entry in entries:
        if entry.status == "Confirmed":
            quote_check = verify_exact_quote(client_message, entry.exact_quote)
            if not quote_check.is_valid:
                audit.unverified_claims_rejected += 1
                audit.rejected_details.append(
                    RejectedClaimRecord(
                        target=decision_name,
                        attempted_status="Confirmed",
                        attempted_quote=entry.exact_quote,
                        reason=quote_check.reason or "Quote verification failed.",
                    )
                )
                continue
            if entry.is_contradictory:
                unclear_entries.append((entry, quote_check))
            else:
                valid_confirmed.append((entry, quote_check))
        elif entry.status == "Unclear":
            quote_check = None
            if entry.exact_quote is not None and entry.exact_quote.strip():
                checked = verify_exact_quote(client_message, entry.exact_quote)
                if checked.is_valid:
                    quote_check = checked
                else:
                    audit.invalid_quotes_cleared += 1
                    audit.rejected_details.append(
                        RejectedClaimRecord(
                            target=decision_name,
                            attempted_status="Unclear",
                            attempted_quote=entry.exact_quote,
                            reason=checked.reason
                            or "Invalid quote removed from unclear decision.",
                        )
                    )
            unclear_entries.append((entry, quote_check))
        else:
            has_missing_entry = True

    # Detect conflicting confirmed statements or mixed Confirmed + Unclear/Missing entries.
    distinct_confirmed_keys = {
        (
            (entry.summary or "").strip().casefold(),
            (check.quote or "").strip(),
        )
        for entry, check in valid_confirmed
    }
    has_conflict = (
        explicit_contradiction
        or len(distinct_confirmed_keys) > 1
        or (bool(valid_confirmed) and (bool(unclear_entries) or has_missing_entry))
    )

    if has_conflict and (valid_confirmed or unclear_entries):
        audit.contradictions_detected += 1
        first_quote: QuoteCheckResult | None = (
            valid_confirmed[0][1]
            if valid_confirmed
            else next((qc for _, qc in unclear_entries if qc is not None), None)
        )
        return ValidatedDecision(
            decision=decision_name,
            status="Unclear",
            summary=None,
            exact_quote=first_quote.quote if first_quote else None,
            quote_start=first_quote.start_index if first_quote else None,
            quote_end=first_quote.end_index if first_quote else None,
            reason=(
                f"Contradictory statements found for '{decision_name}'. "
                "Cannot confirm until the client clarifies."
            ),
        )

    if valid_confirmed:
        chosen_entry, chosen_quote = valid_confirmed[0]
        summary_text = (
            chosen_entry.summary.strip()
            if chosen_entry.summary and chosen_entry.summary.strip()
            else chosen_quote.quote
        )
        return ValidatedDecision(
            decision=decision_name,
            status="Confirmed",
            summary=summary_text,
            exact_quote=chosen_quote.quote,
            quote_start=chosen_quote.start_index,
            quote_end=chosen_quote.end_index,
        )

    if unclear_entries:
        chosen_entry, chosen_quote = unclear_entries[0]
        return ValidatedDecision(
            decision=decision_name,
            status="Unclear",
            summary=chosen_entry.summary.strip() if chosen_entry.summary else None,
            exact_quote=chosen_quote.quote if chosen_quote else None,
            quote_start=chosen_quote.start_index if chosen_quote else None,
            quote_end=chosen_quote.end_index if chosen_quote else None,
            reason=(
                chosen_entry.reason.strip()
                if chosen_entry.reason and chosen_entry.reason.strip()
                else f"'{decision_name}' was mentioned, but needs clearer details."
            ),
        )

    return ValidatedDecision(
        decision=decision_name,
        status="Missing",
        reason="No verified quote found in the original client request.",
    )


def _validate_deliverables(
    raw_deliverables: list[RawDeliverableExtraction],
    client_message: str,
    audit: VerificationAudit,
) -> list[ValidatedDeliverable]:
    """Enforce NO QUOTE, NO CLAIM on deliverables (downgrade unverified items)."""
    validated: list[ValidatedDeliverable] = []

    for item in raw_deliverables:
        title = item.title.strip()
        if not title:
            continue

        if item.status == "Confirmed":
            quote_check = verify_exact_quote(client_message, item.exact_quote)
            if quote_check.is_valid:
                validated.append(
                    ValidatedDeliverable(
                        title=title,
                        status="Confirmed",
                        exact_quote=quote_check.quote,
                        quote_start=quote_check.start_index,
                        quote_end=quote_check.end_index,
                    )
                )
            else:
                audit.unverified_claims_rejected += 1
                audit.deliverables_downgraded += 1
                audit.rejected_details.append(
                    RejectedClaimRecord(
                        target=f"Deliverable: {title}",
                        attempted_status="Confirmed",
                        attempted_quote=item.exact_quote,
                        reason=quote_check.reason
                        or "Deliverable lacked a valid verbatim quote.",
                    )
                )
                validated.append(
                    ValidatedDeliverable(
                        title=title,
                        status="Tentative",
                        exact_quote=None,
                    )
                )
        else:
            quote_check = None
            if item.exact_quote is not None and item.exact_quote.strip():
                checked = verify_exact_quote(client_message, item.exact_quote)
                if checked.is_valid:
                    quote_check = checked
                else:
                    audit.invalid_quotes_cleared += 1
                    audit.rejected_details.append(
                        RejectedClaimRecord(
                            target=f"Deliverable: {title}",
                            attempted_status="Tentative",
                            attempted_quote=item.exact_quote,
                            reason=checked.reason
                            or "Invalid quote removed from tentative deliverable.",
                        )
                    )
            validated.append(
                ValidatedDeliverable(
                    title=title,
                    status="Tentative",
                    exact_quote=quote_check.quote if quote_check else None,
                    quote_start=quote_check.start_index if quote_check else None,
                    quote_end=quote_check.end_index if quote_check else None,
                )
            )

    return validated


def evaluate_readiness(
    project_type: ProjectType,
    decisions: list[ValidatedDecision],
) -> ReadinessSummary:
    """Compute deterministic readiness using exact Round 1 checklist rules."""
    confirmed_count = sum(1 for d in decisions if d.status == "Confirmed")
    unclear_count = sum(1 for d in decisions if d.status == "Unclear")
    missing_count = sum(1 for d in decisions if d.status == "Missing")
    status_by_name = {d.decision: d.status for d in decisions}

    if project_type == "website":
        price_blockers = [
            name
            for name in WEBSITE_PRICE_DECISIONS
            if status_by_name.get(name) != "Confirmed"
        ]
        start_blockers = [
            d.decision for d in decisions if d.status != "Confirmed"
        ]

        if not start_blockers:
            return ReadinessSummary(
                project_type=project_type,
                status="Ready to start",
                ready_to_give_price=True,
                ready_to_start=True,
                confirmed_count=confirmed_count,
                unclear_count=unclear_count,
                missing_count=missing_count,
                total_decisions=len(decisions),
                price_blockers=[],
                start_blockers=[],
                explanation="All 10 website decisions are confirmed with verified quotes.",
            )

        if not price_blockers:
            return ReadinessSummary(
                project_type=project_type,
                status="Ready to give a price",
                ready_to_give_price=True,
                ready_to_start=False,
                confirmed_count=confirmed_count,
                unclear_count=unclear_count,
                missing_count=missing_count,
                total_decisions=len(decisions),
                price_blockers=[],
                start_blockers=start_blockers,
                explanation=(
                    "Website decisions 1-6 are confirmed, so the project is ready to give a price. "
                    f"{len(start_blockers)} decision(s) from 7-10 still need confirmation before starting."
                ),
            )

        return ReadinessSummary(
            project_type=project_type,
            status="Not ready to price",
            ready_to_give_price=False,
            ready_to_start=False,
            confirmed_count=confirmed_count,
            unclear_count=unclear_count,
            missing_count=missing_count,
            total_decisions=len(decisions),
            price_blockers=price_blockers,
            start_blockers=start_blockers,
            explanation=(
                f"{len(price_blockers)} decision(s) from 1-6 are unclear or missing, "
                "so the project is not ready to price yet."
            ),
        )

    start_blockers = [d.decision for d in decisions if d.status != "Confirmed"]
    if not start_blockers:
        return ReadinessSummary(
            project_type=project_type,
            status="Ready to start",
            ready_to_give_price=True,
            ready_to_start=True,
            confirmed_count=confirmed_count,
            unclear_count=unclear_count,
            missing_count=missing_count,
            total_decisions=len(decisions),
            price_blockers=[],
            start_blockers=[],
            explanation="All 5 non-website checklist decisions are confirmed with verified quotes.",
        )

    return ReadinessSummary(
        project_type=project_type,
        status="Needs clarification",
        ready_to_give_price=False,
        ready_to_start=False,
        confirmed_count=confirmed_count,
        unclear_count=unclear_count,
        missing_count=missing_count,
        total_decisions=len(decisions),
        price_blockers=list(start_blockers),
        start_blockers=start_blockers,
        explanation=(
            f"{len(start_blockers)} of 5 required non-website checklist decision(s) "
            "are still unclear or missing."
        ),
    )


def validate_analysis(
    client_message: str,
    raw_extraction: RawAnalysisExtraction,
) -> BriefAnalysisResult:
    """Validate an extraction against client_message and assemble the verified brief."""
    validated_message = validate_client_request(client_message)

    checklist = CHECKLISTS_BY_PROJECT_TYPE.get(raw_extraction.project_type)
    if checklist is None:
        raise InvalidExtractionError(
            f"Unsupported project_type: {raw_extraction.project_type}"
        )

    canonical_lookup = {name.casefold(): name for name in checklist}
    grouped_entries: dict[str, list[RawDecisionExtraction]] = defaultdict(list)
    audit = VerificationAudit()

    for entry in raw_extraction.decisions:
        canonical_name = canonical_lookup.get(entry.decision.strip().casefold())
        if canonical_name is None:
            audit.rejected_details.append(
                RejectedClaimRecord(
                    target=entry.decision,
                    attempted_status=entry.status,
                    attempted_quote=entry.exact_quote,
                    reason=(
                        f"Decision '{entry.decision}' is not part of the "
                        f"{raw_extraction.project_type} checklist and was ignored."
                    ),
                )
            )
            continue
        grouped_entries[canonical_name].append(entry)

    validated_decisions = [
        _resolve_single_decision(
            decision_name=name,
            entries=grouped_entries.get(name, []),
            client_message=validated_message,
            audit=audit,
        )
        for name in checklist
    ]

    confirmed = [d for d in validated_decisions if d.status == "Confirmed"]
    unclear = [d for d in validated_decisions if d.status == "Unclear"]
    missing = [d for d in validated_decisions if d.status == "Missing"]

    deliverables = _validate_deliverables(
        raw_deliverables=raw_extraction.deliverables,
        client_message=validated_message,
        audit=audit,
    )
    readiness = evaluate_readiness(
        project_type=raw_extraction.project_type,
        decisions=validated_decisions,
    )
    questions = build_client_questions(
        project_type=raw_extraction.project_type,
        decisions=validated_decisions,
        raw_questions=raw_extraction.questions,
    )
    project_brief = build_project_brief(
        project_type=raw_extraction.project_type,
        readiness=readiness,
        confirmed=confirmed,
        unclear=unclear,
        missing=missing,
        deliverables=deliverables,
        questions=questions,
    )

    return BriefAnalysisResult(
        project_type=raw_extraction.project_type,
        readiness=readiness,
        decisions=validated_decisions,
        confirmed=confirmed,
        unclear=unclear,
        missing=missing,
        deliverables=deliverables,
        questions=questions,
        project_brief=project_brief,
        audit=audit,
    )
