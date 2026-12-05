export type ProjectType = "website" | "non_website";
export type DecisionStatus = "Confirmed" | "Unclear" | "Missing";
export type DeliverableStatus = "Confirmed" | "Tentative";
export type QuestionPriority = "high" | "medium" | "low";
export type ReadinessStatus =
  | "Not ready to price"
  | "Ready to give a price"
  | "Needs clarification"
  | "Ready to start";

export interface HealthResponse {
  status: string;
  service: string;
}

export type AnalysisProvider =
  | "gemini"
  | "alternative_ai"
  | "rule_based_fallback";

export interface AnalyzeRequest {
  client_message: string;
  project_type: ProjectType;
  allow_fallback?: boolean;
}

export interface ValidatedDecision {
  decision: string;
  status: DecisionStatus;
  summary: string | null;
  exact_quote: string | null;
  quote_start: number | null;
  quote_end: number | null;
  reason: string | null;
}

export interface ValidatedDeliverable {
  title: string;
  status: DeliverableStatus;
  exact_quote: string | null;
  quote_start: number | null;
  quote_end: number | null;
}

export interface ClientQuestion {
  priority: QuestionPriority;
  question: string;
  related_decision: string | null;
  reason: string;
}

export interface ReadinessSummary {
  project_type: ProjectType;
  status: ReadinessStatus;
  ready_to_give_price: boolean;
  ready_to_start: boolean;
  confirmed_count: number;
  unclear_count: number;
  missing_count: number;
  total_decisions: number;
  price_blockers: string[];
  start_blockers: string[];
  explanation: string;
}

export interface RejectedClaimRecord {
  target: string;
  attempted_status: string;
  attempted_quote: string | null;
  reason: string;
}

export interface VerificationAudit {
  unverified_claims_rejected: number;
  invalid_quotes_cleared: number;
  contradictions_detected: number;
  deliverables_downgraded: number;
  rejected_details: RejectedClaimRecord[];
}

export interface BriefAnalysisResult {
  project_type: ProjectType;
  readiness: ReadinessSummary;
  decisions: ValidatedDecision[];
  confirmed: ValidatedDecision[];
  unclear: ValidatedDecision[];
  missing: ValidatedDecision[];
  deliverables: ValidatedDeliverable[];
  questions: ClientQuestion[];
  project_brief: string;
  audit: VerificationAudit;
  analysis_provider?: AnalysisProvider;
  provider_notice?: string | null;
}
