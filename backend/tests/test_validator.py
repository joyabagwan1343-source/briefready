"""Comprehensive Milestone 2 tests for the BriefReady validation engine."""

import pytest

from app.constants import (
    MAX_CLIENT_MESSAGE_LENGTH,
    NON_WEBSITE_DECISIONS,
    WEBSITE_DECISIONS,
)
from app.exceptions import ClientRequestTooLongError, EmptyClientRequestError
from app.schemas import (
    RawAnalysisExtraction,
    RawDecisionExtraction,
    RawDeliverableExtraction,
)
from app.validator import validate_analysis


FULL_WEBSITE_MESSAGE = (
    "We need a marketing website for our bakery. "
    "It should have Home, Menu, About, and Contact pages. "
    "Features must include an online catering inquiry form and Google Maps embed. "
    "We will provide all photos and written copy. "
    "Launch deadline is June 30. "
    "Definition of done is when all 4 pages are live on our domain and tested on mobile. "
    "Our budget is $2,500. "
    "Use tartinebakery.com as our design reference. "
    "Include 2 rounds of revisions. "
    "We already own our domain and hosting on SiteGround."
)


def _full_website_decisions() -> list[RawDecisionExtraction]:
    return [
        RawDecisionExtraction(
            decision="What is being made",
            status="Confirmed",
            summary="Marketing website for a bakery",
            exact_quote="marketing website for our bakery",
        ),
        RawDecisionExtraction(
            decision="Pages",
            status="Confirmed",
            summary="Home, Menu, About, Contact",
            exact_quote="Home, Menu, About, and Contact pages",
        ),
        RawDecisionExtraction(
            decision="Features",
            status="Confirmed",
            summary="Online catering inquiry form and Google Maps embed",
            exact_quote="online catering inquiry form and Google Maps embed",
        ),
        RawDecisionExtraction(
            decision="Who provides content",
            status="Confirmed",
            summary="Client provides all photos and written copy",
            exact_quote="We will provide all photos and written copy",
        ),
        RawDecisionExtraction(
            decision="Deadline",
            status="Confirmed",
            summary="June 30",
            exact_quote="Launch deadline is June 30",
        ),
        RawDecisionExtraction(
            decision="Definition of done",
            status="Confirmed",
            summary="All 4 pages live on client domain and tested on mobile",
            exact_quote="all 4 pages are live on our domain and tested on mobile",
        ),
        RawDecisionExtraction(
            decision="Budget",
            status="Confirmed",
            summary="$2,500",
            exact_quote="budget is $2,500",
        ),
        RawDecisionExtraction(
            decision="Design references",
            status="Confirmed",
            summary="tartinebakery.com",
            exact_quote="Use tartinebakery.com as our design reference",
        ),
        RawDecisionExtraction(
            decision="Revisions",
            status="Confirmed",
            summary="2 rounds of revisions",
            exact_quote="2 rounds of revisions",
        ),
        RawDecisionExtraction(
            decision="Hosting/domain",
            status="Confirmed",
            summary="Client owns domain and SiteGround hosting",
            exact_quote="already own our domain and hosting on SiteGround",
        ),
    ]


def test_exact_valid_quotations_are_confirmed_with_offsets() -> None:
    """Valid verbatim quotes verify cleanly and record exact slice indices."""
    message = "Hi!\r\nWe need a marketing website for our bakery.\r\nBudget is $2,500."
    extraction = RawAnalysisExtraction(
        project_type="website",
        decisions=[
            RawDecisionExtraction(
                decision="What is being made",
                status="Confirmed",
                summary="Bakery marketing website",
                exact_quote="marketing website for our bakery",
            ),
            RawDecisionExtraction(
                decision="Budget",
                status="Confirmed",
                summary="$2,500",
                exact_quote="Budget is $2,500",
            ),
        ],
    )

    result = validate_analysis(message, extraction)
    confirmed_by_name = {d.decision: d for d in result.confirmed}

    assert set(confirmed_by_name.keys()) == {"What is being made", "Budget"}
    what = confirmed_by_name["What is being made"]
    assert what.exact_quote == "marketing website for our bakery"
    assert what.quote_start is not None and what.quote_end is not None
    normalized = message.replace("\r\n", "\n")
    assert normalized[what.quote_start : what.quote_end] == what.exact_quote
    assert 'Client quote: "marketing website for our bakery"' in result.project_brief
    assert result.audit.unverified_claims_rejected == 0


def test_fabricated_and_modified_quotations_are_rejected() -> None:
    """Fabricated or altered quotes must never pass as Confirmed."""
    message = "We need a 3-page website for our yoga studio."
    extraction = RawAnalysisExtraction(
        project_type="website",
        decisions=[
            RawDecisionExtraction(
                decision="What is being made",
                status="Confirmed",
                summary="Yoga studio website",
                exact_quote="3-page website for our yoga studio",
            ),
            # Fabricated quote completely absent from message
            RawDecisionExtraction(
                decision="Budget",
                status="Confirmed",
                summary="$4,000",
                exact_quote="Our budget is $4,000",
            ),
            # Modified quote (changed "3-page" to "5-page")
            RawDecisionExtraction(
                decision="Pages",
                status="Confirmed",
                summary="5 pages",
                exact_quote="5-page website",
            ),
        ],
    )

    result = validate_analysis(message, extraction)

    assert [d.decision for d in result.confirmed] == ["What is being made"]
    status_by_name = {d.decision: d.status for d in result.decisions}
    assert status_by_name["Budget"] == "Missing"
    assert status_by_name["Pages"] == "Missing"
    assert result.audit.unverified_claims_rejected == 2
    assert "$4,000" not in result.project_brief
    assert "5 pages" not in result.project_brief


@pytest.mark.parametrize(
    "bad_quote",
    [None, "", "   ", "the", "!!!"],
)
def test_missing_or_trivial_quotations_are_rejected(bad_quote: str | None) -> None:
    """Confirmed claims without meaningful quotes are rejected under NO QUOTE, NO CLAIM."""
    message = "We need the website by next month."
    extraction = RawAnalysisExtraction(
        project_type="website",
        decisions=[
            RawDecisionExtraction(
                decision="Deadline",
                status="Confirmed",
                summary="Next month",
                exact_quote=bad_quote,
            )
        ],
    )

    result = validate_analysis(message, extraction)

    assert result.confirmed == []
    assert result.audit.unverified_claims_rejected == 1
    deadline = next(d for d in result.decisions if d.decision == "Deadline")
    assert deadline.status == "Missing"
    assert deadline.exact_quote is None


@pytest.mark.parametrize("empty_text", ["", "   ", "\n\t\r\n"])
def test_empty_requests_raise_clear_error(empty_text: str) -> None:
    """Empty or whitespace-only client messages raise EmptyClientRequestError."""
    extraction = RawAnalysisExtraction(project_type="website")
    with pytest.raises(EmptyClientRequestError, match="empty"):
        validate_analysis(empty_text, extraction)


def test_overlong_request_raises_clear_error() -> None:
    """Oversized client messages raise ClientRequestTooLongError."""
    oversized = "a" * (MAX_CLIENT_MESSAGE_LENGTH + 1)
    extraction = RawAnalysisExtraction(project_type="website")
    with pytest.raises(ClientRequestTooLongError, match="exceeds"):
        validate_analysis(oversized, extraction)


def test_unclear_requirements_stay_unclear_and_strip_fake_quotes() -> None:
    """Unclear items remain Unclear and invalid quotes on them are stripped."""
    message = "Make it look modern and launch sometime soon."
    extraction = RawAnalysisExtraction(
        project_type="website",
        decisions=[
            RawDecisionExtraction(
                decision="Design references",
                status="Unclear",
                summary="Wants a modern look",
                exact_quote="Make it look modern",
                reason="Subjective style preference with no reference URLs.",
            ),
            RawDecisionExtraction(
                decision="Deadline",
                status="Unclear",
                summary="Soon",
                exact_quote="Launch by Friday",  # Fake quote on an Unclear item
                reason="Vague timing.",
            ),
        ],
    )

    result = validate_analysis(message, extraction)

    assert result.confirmed == []
    unclear_by_name = {d.decision: d for d in result.unclear}
    assert set(unclear_by_name.keys()) == {"Design references", "Deadline"}
    assert unclear_by_name["Design references"].exact_quote == "Make it look modern"
    assert unclear_by_name["Deadline"].exact_quote is None
    assert result.audit.invalid_quotes_cleared == 1
    assert "Unclear Points" in result.project_brief
    assert "Launch by Friday" not in result.project_brief


def test_missing_requirements_populate_exact_checklists() -> None:
    """Unmentioned decisions are filled automatically as Missing in canonical order."""
    message = "Need a website for my dental clinic."
    extraction = RawAnalysisExtraction(
        project_type="website",
        decisions=[
            RawDecisionExtraction(
                decision="What is being made",
                status="Confirmed",
                summary="Dental clinic website",
                exact_quote="website for my dental clinic",
            )
        ],
    )

    result = validate_analysis(message, extraction)

    assert tuple(d.decision for d in result.decisions) == WEBSITE_DECISIONS
    assert len(result.confirmed) == 1
    assert len(result.missing) == 9
    assert result.readiness.missing_count == 9
    assert any(q.related_decision == "Budget" for q in result.questions)


def test_contradictory_information_downgrades_to_unclear() -> None:
    """Conflicting statements for the same decision must never be Confirmed."""
    message = (
        "We need the site live by May 10. "
        "Actually our launch event moved so deadline might be June 20 instead."
    )
    extraction = RawAnalysisExtraction(
        project_type="website",
        decisions=[
            RawDecisionExtraction(
                decision="Deadline",
                status="Confirmed",
                summary="May 10",
                exact_quote="live by May 10",
            ),
            RawDecisionExtraction(
                decision="Deadline",
                status="Confirmed",
                summary="June 20",
                exact_quote="deadline might be June 20",
            ),
        ],
    )

    result = validate_analysis(message, extraction)

    assert result.confirmed == []
    deadline = next(d for d in result.decisions if d.decision == "Deadline")
    assert deadline.status == "Unclear"
    assert "Contradictory" in (deadline.reason or "")
    assert result.audit.contradictions_detected == 1
    deadline_question = next(
        q for q in result.questions if q.related_decision == "Deadline"
    )
    assert deadline_question.priority == "high"


def test_website_readiness_not_ready_when_decisions_1_to_6_incomplete() -> None:
    """Even if decisions 7-10 are Confirmed, missing/unclear in 1-6 blocks pricing."""
    # Omit decision #5 ("Deadline") while confirming 1-4, 6, and 7-10
    decisions = [d for d in _full_website_decisions() if d.decision != "Deadline"]
    extraction = RawAnalysisExtraction(project_type="website", decisions=decisions)

    result = validate_analysis(FULL_WEBSITE_MESSAGE, extraction)

    assert result.readiness.status == "Not ready to price"
    assert result.readiness.ready_to_give_price is False
    assert result.readiness.ready_to_start is False
    assert result.readiness.price_blockers == ["Deadline"]


def test_website_readiness_ready_to_give_price_when_decisions_1_to_6_confirmed() -> None:
    """Confirming website decisions 1-6 (with 7-10 open) gives Ready to give a price."""
    decisions = _full_website_decisions()[:6]
    extraction = RawAnalysisExtraction(project_type="website", decisions=decisions)

    result = validate_analysis(FULL_WEBSITE_MESSAGE, extraction)

    assert result.readiness.status == "Ready to give a price"
    assert result.readiness.ready_to_give_price is True
    assert result.readiness.ready_to_start is False
    assert result.readiness.confirmed_count == 6
    assert result.readiness.missing_count == 4
    assert result.readiness.price_blockers == []


def test_website_readiness_ready_to_start_when_all_10_confirmed() -> None:
    """Confirming all 10 verified website decisions gives Ready to start."""
    extraction = RawAnalysisExtraction(
        project_type="website",
        decisions=_full_website_decisions(),
    )

    result = validate_analysis(FULL_WEBSITE_MESSAGE, extraction)

    assert result.readiness.status == "Ready to start"
    assert result.readiness.ready_to_give_price is True
    assert result.readiness.ready_to_start is True
    assert result.readiness.confirmed_count == 10
    assert result.readiness.start_blockers == []


def test_website_fabricated_quote_in_1_to_6_blocks_ready_to_price() -> None:
    """A fabricated quote on one of decisions 1-6 must block Ready to give a price."""
    decisions = _full_website_decisions()[:6]
    decisions[2] = RawDecisionExtraction(
        decision="Features",
        status="Confirmed",
        summary="Full e-commerce checkout",
        exact_quote="Full e-commerce checkout with Stripe",  # Not in FULL_WEBSITE_MESSAGE
    )
    extraction = RawAnalysisExtraction(project_type="website", decisions=decisions)

    result = validate_analysis(FULL_WEBSITE_MESSAGE, extraction)

    assert result.readiness.status == "Not ready to price"
    assert result.readiness.ready_to_give_price is False
    assert "Features" in result.readiness.price_blockers
    assert result.audit.unverified_claims_rejected == 1


def test_non_website_readiness_incomplete_and_complete() -> None:
    """Non-website projects use the exact 5-decision checklist."""
    message = (
        "Design a 10-slide investor pitch deck. "
        "We need it by July 5. "
        "We will share all metrics and brand logo files. "
        "Budget is $1,200. "
        "Done means final editable Figma link plus PDF export."
    )
    partial_extraction = RawAnalysisExtraction(
        project_type="non_website",
        decisions=[
            RawDecisionExtraction(
                decision="What is being made",
                status="Confirmed",
                summary="10-slide investor pitch deck",
                exact_quote="10-slide investor pitch deck",
            ),
            # Website-only decision should be ignored for non-website checklist
            RawDecisionExtraction(
                decision="Pages",
                status="Confirmed",
                summary="10 slides",
                exact_quote="10-slide investor pitch deck",
            ),
        ],
    )

    partial_result = validate_analysis(message, partial_extraction)
    assert tuple(d.decision for d in partial_result.decisions) == NON_WEBSITE_DECISIONS
    assert partial_result.readiness.status == "Needs clarification"
    assert partial_result.readiness.ready_to_give_price is False
    assert partial_result.readiness.ready_to_start is False
    assert partial_result.readiness.missing_count == 4

    complete_extraction = RawAnalysisExtraction(
        project_type="non_website",
        decisions=[
            RawDecisionExtraction(
                decision="What is being made",
                status="Confirmed",
                summary="10-slide investor pitch deck",
                exact_quote="10-slide investor pitch deck",
            ),
            RawDecisionExtraction(
                decision="Deadline",
                status="Confirmed",
                summary="July 5",
                exact_quote="by July 5",
            ),
            RawDecisionExtraction(
                decision="Who provides materials",
                status="Confirmed",
                summary="Client shares all metrics and brand logo files",
                exact_quote="share all metrics and brand logo files",
            ),
            RawDecisionExtraction(
                decision="Budget",
                status="Confirmed",
                summary="$1,200",
                exact_quote="Budget is $1,200",
            ),
            RawDecisionExtraction(
                decision="Definition of done",
                status="Confirmed",
                summary="Editable Figma link plus PDF export",
                exact_quote="final editable Figma link plus PDF export",
            ),
        ],
    )

    complete_result = validate_analysis(message, complete_extraction)
    assert complete_result.readiness.status == "Ready to start"
    assert complete_result.readiness.ready_to_give_price is True
    assert complete_result.readiness.ready_to_start is True
    assert complete_result.readiness.confirmed_count == 5


def test_deliverables_require_exact_quote_or_downgrade_to_tentative() -> None:
    """Deliverables marked Confirmed without a valid quote downgrade to Tentative."""
    message = "Build a landing page with a contact form."
    extraction = RawAnalysisExtraction(
        project_type="website",
        deliverables=[
            RawDeliverableExtraction(
                title="Landing page with contact form",
                status="Confirmed",
                exact_quote="landing page with a contact form",
            ),
            RawDeliverableExtraction(
                title="SEO blog engine",
                status="Confirmed",
                exact_quote="Include full SEO blog engine",  # Fabricated
            ),
        ],
    )

    result = validate_analysis(message, extraction)

    assert len(result.deliverables) == 2
    assert result.deliverables[0].status == "Confirmed"
    assert result.deliverables[1].status == "Tentative"
    assert result.deliverables[1].exact_quote is None
    assert result.audit.deliverables_downgraded == 1
    assert "[Confirmed] Landing page with contact form" in result.project_brief
    assert "[Tentative - Needs Confirmation] SEO blog engine" in result.project_brief
