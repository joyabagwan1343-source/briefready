"""Typed Pydantic data models for AI extractions and verified brief outputs."""

from typing import Literal

from pydantic import BaseModel, Field

ProjectType = Literal["website", "non_website"]
DecisionStatus = Literal["Confirmed", "Unclear", "Missing"]
DeliverableStatus = Literal["Confirmed", "Tentative"]
QuestionPriority = Literal["high", "medium", "low"]
ReadinessStatus = Literal[
    "Not ready to price",
    "Ready to give a price",
    "Needs clarification",
    "Ready to start",
]


class AnalyzeRequest(BaseModel):
    """Incoming API request payload for POST /api/analyze."""

    client_message: str = Field(
        ...,
        description="Original raw project message pasted by the user.",
    )
    project_type: ProjectType = Field(
        ...,
        description="Checklist type to evaluate: 'website' or 'non_website'.",
    )
    allow_fallback: bool = Field(
        default=False,
        description="When True, run deterministic quote-only extraction if AI is unavailable.",
    )


class RawDecisionExtraction(BaseModel):
    """Unverified decision item proposed by an upstream extractor (e.g., Gemini)."""

    decision: str = Field(
        ...,
        min_length=1,
        description="Exact checklist decision name (e.g., 'Budget', 'Deadline').",
    )
    status: DecisionStatus = Field(
        ...,
        description="One of 'Confirmed', 'Unclear', or 'Missing'.",
    )
    summary: str | None = Field(
        default=None,
        description="Short factual summary if Confirmed or Unclear; never invent details.",
    )
    exact_quote: str | None = Field(
        default=None,
        description="Exact verbatim substring copied from the client message.",
    )
    reason: str | None = Field(
        default=None,
        description="Why this decision is Unclear, Missing, or contradictory.",
    )
    is_contradictory: bool = Field(
        default=False,
        description="True if the client message contains conflicting statements for this decision.",
    )


class RawDeliverableExtraction(BaseModel):
    """Unverified deliverable item proposed by an upstream extractor."""

    title: str = Field(
        ...,
        min_length=1,
        description="Short name of a requested deliverable.",
    )
    status: DeliverableStatus = Field(
        default="Tentative",
        description="'Confirmed' only when backed by an exact quote; otherwise 'Tentative'.",
    )
    exact_quote: str | None = Field(
        default=None,
        description="Exact verbatim substring from the client message supporting this deliverable.",
    )


class RawQuestionExtraction(BaseModel):
    """Unverified follow-up question proposed by an upstream extractor."""

    question: str = Field(
        ...,
        min_length=1,
        description="Clear, polite clarification question to ask the client.",
    )
    priority: QuestionPriority = Field(
        default="medium",
        description="Priority level: 'high', 'medium', or 'low'.",
    )
    related_decision: str | None = Field(
        default=None,
        description="Checklist decision this question helps clarify, if any.",
    )
    reason: str | None = Field(
        default=None,
        description="Brief explanation of why this question matters.",
    )


class RawAnalysisExtraction(BaseModel):
    """Raw structured payload produced before Python verification runs."""

    project_type: ProjectType = Field(
        ...,
        description="Must match the requested project_type ('website' or 'non_website').",
    )
    decisions: list[RawDecisionExtraction] = Field(
        default_factory=list,
        description="Evaluated entries for every decision in the active checklist.",
    )
    deliverables: list[RawDeliverableExtraction] = Field(
        default_factory=list,
        description="Deliverables explicitly requested or implied in the client message.",
    )
    questions: list[RawQuestionExtraction] = Field(
        default_factory=list,
        description="Suggested clarification questions for unclear or missing details.",
    )


class ValidatedDecision(BaseModel):
    """Verified decision item guaranteed to obey NO QUOTE, NO CLAIM."""

    decision: str
    status: DecisionStatus
    summary: str | None = None
    exact_quote: str | None = None
    quote_start: int | None = None
    quote_end: int | None = None
    reason: str | None = None


class ValidatedDeliverable(BaseModel):
    """Verified deliverable item (Confirmed only with a valid verbatim quote)."""

    title: str
    status: DeliverableStatus
    exact_quote: str | None = None
    quote_start: int | None = None
    quote_end: int | None = None


class ClientQuestion(BaseModel):
    """Prioritized clarification question for the freelancer to send manually."""

    priority: QuestionPriority
    question: str
    related_decision: str | None = None
    reason: str


class ReadinessSummary(BaseModel):
    """Deterministic project readiness computed from verified checklist decisions."""

    project_type: ProjectType
    status: ReadinessStatus
    ready_to_give_price: bool
    ready_to_start: bool
    confirmed_count: int
    unclear_count: int
    missing_count: int
    total_decisions: int
    price_blockers: list[str] = Field(default_factory=list)
    start_blockers: list[str] = Field(default_factory=list)
    explanation: str


class RejectedClaimRecord(BaseModel):
    """Audit record describing a claim or quote rejected by Python rules."""

    target: str
    attempted_status: str
    attempted_quote: str | None = None
    reason: str


class VerificationAudit(BaseModel):
    """Summary of verification actions taken by Python against raw AI output."""

    unverified_claims_rejected: int = 0
    invalid_quotes_cleared: int = 0
    contradictions_detected: int = 0
    deliverables_downgraded: int = 0
    rejected_details: list[RejectedClaimRecord] = Field(default_factory=list)


AnalysisProvider = Literal["gemini", "alternative_ai", "rule_based_fallback"]


class BriefAnalysisResult(BaseModel):
    """Complete verified output returned by the BriefReady validation engine."""

    project_type: ProjectType
    readiness: ReadinessSummary
    decisions: list[ValidatedDecision]
    confirmed: list[ValidatedDecision]
    unclear: list[ValidatedDecision]
    missing: list[ValidatedDecision]
    deliverables: list[ValidatedDeliverable]
    questions: list[ClientQuestion]
    project_brief: str
    audit: VerificationAudit
    analysis_provider: AnalysisProvider = "gemini"
    provider_notice: str | None = None
