import type {
  AnalysisProvider,
  ReadinessSummary,
  ValidatedDecision,
  VerificationAudit,
} from "../types/brief";

interface ReadinessBannerProps {
  readiness: ReadinessSummary;
  decisions: ValidatedDecision[];
  audit: VerificationAudit;
  analysisProvider?: AnalysisProvider;
  providerNotice?: string | null;
}

function getStatusTone(status: ReadinessSummary["status"]): string {
  switch (status) {
    case "Ready to start":
      return "tone-success";
    case "Ready to give a price":
      return "tone-violet";
    default:
      return "tone-amber";
  }
}

export function ReadinessBanner({
  readiness,
  decisions,
  audit,
  analysisProvider,
  providerNotice,
}: ReadinessBannerProps) {
  const progressPct =
    readiness.total_decisions > 0
      ? Math.round((readiness.confirmed_count / readiness.total_decisions) * 100)
      : 0;

  const isWebsite = readiness.project_type === "website";
  const priceDecisions = isWebsite ? decisions.slice(0, 6) : decisions;
  const startOnlyDecisions = isWebsite ? decisions.slice(6) : [];

  return (
    <section className="card readiness-card" aria-labelledby="readiness-heading">
      {providerNotice && (
        <div
          className={`provider-banner ${
            analysisProvider === "rule_based_fallback"
              ? "provider-fallback"
              : "provider-alt"
          }`}
          role="status"
        >
          <strong>
            {analysisProvider === "rule_based_fallback"
              ? "Quote-Verified Rule-Based Mode (AI Unavailable):"
              : "Alternative AI Provider Active:"}
          </strong>{" "}
          {providerNotice}
        </div>
      )}
      <div className="readiness-top">
        <div>
          <span className="eyebrow">
            {isWebsite
              ? "Website Checklist (10 Decisions)"
              : "Non-Website Checklist (5 Decisions)"}
          </span>
          <h2 id="readiness-heading" className="readiness-title">
            Readiness Status:{" "}
            <span className={`status-badge ${getStatusTone(readiness.status)}`}>
              {readiness.status}
            </span>
          </h2>
          <p className="readiness-explanation">{readiness.explanation}</p>
        </div>

        <div className="gate-indicators">
          <div
            className={`gate-pill ${
              readiness.ready_to_give_price ? "gate-pass" : "gate-wait"
            }`}
          >
            <span className="gate-label">Ready to Give a Price</span>
            <strong>{readiness.ready_to_give_price ? "Yes" : "No"}</strong>
          </div>
          <div
            className={`gate-pill ${
              readiness.ready_to_start ? "gate-pass" : "gate-wait"
            }`}
          >
            <span className="gate-label">Ready to Start</span>
            <strong>{readiness.ready_to_start ? "Yes" : "No"}</strong>
          </div>
        </div>
      </div>

      <div className="progress-block">
        <div className="progress-meta">
          <span>
            <strong>{readiness.confirmed_count}</strong> of{" "}
            <strong>{readiness.total_decisions}</strong> confirmed ({progressPct}
            %)
          </span>
          <div className="count-chips">
            <span className="chip chip-confirmed">
              {readiness.confirmed_count} Confirmed
            </span>
            <span className="chip chip-unclear">
              {readiness.unclear_count} Unclear
            </span>
            <span className="chip chip-missing">
              {readiness.missing_count} Missing
            </span>
          </div>
        </div>
        <div
          className="progress-track"
          role="progressbar"
          aria-valuenow={progressPct}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div
            className="progress-fill"
            style={{ width: `${progressPct}%` }}
          />
        </div>
      </div>

      <div className="checklist-matrix">
        <div className="matrix-group">
          <h3 className="matrix-heading">
            {isWebsite
              ? "Decisions 1–6 (Required to Give a Price)"
              : "Core 5 Decisions (Required to Start)"}
          </h3>
          <div className="decision-pills">
            {priceDecisions.map((d, index) => (
              <span
                key={d.decision}
                className={`decision-pill status-${d.status.toLowerCase()}`}
              >
                <span className="pill-num">{index + 1}.</span> {d.decision}
                <span className="pill-state">{d.status}</span>
              </span>
            ))}
          </div>
        </div>

        {startOnlyDecisions.length > 0 && (
          <div className="matrix-group">
            <h3 className="matrix-heading">
              Decisions 7–10 (Required to Start Project)
            </h3>
            <div className="decision-pills">
              {startOnlyDecisions.map((d, index) => (
                <span
                  key={d.decision}
                  className={`decision-pill status-${d.status.toLowerCase()}`}
                >
                  <span className="pill-num">{index + 7}.</span> {d.decision}
                  <span className="pill-state">{d.status}</span>
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {(audit.unverified_claims_rejected > 0 ||
        audit.invalid_quotes_cleared > 0 ||
        audit.contradictions_detected > 0 ||
        audit.deliverables_downgraded > 0) && (
        <div className="audit-bar" role="status">
          <strong>Python Verification Guardrail Active:</strong>{" "}
          {audit.unverified_claims_rejected > 0 && (
            <span>
              {audit.unverified_claims_rejected} unverified claim(s) blocked
              &middot;{" "}
            </span>
          )}
          {audit.contradictions_detected > 0 && (
            <span>
              {audit.contradictions_detected} contradiction(s) flagged &middot;{" "}
            </span>
          )}
          {audit.deliverables_downgraded > 0 && (
            <span>
              {audit.deliverables_downgraded} deliverable(s) downgraded to
              Tentative &middot;{" "}
            </span>
          )}
          {audit.invalid_quotes_cleared > 0 && (
            <span>{audit.invalid_quotes_cleared} invalid quote(s) cleared</span>
          )}
        </div>
      )}
    </section>
  );
}
