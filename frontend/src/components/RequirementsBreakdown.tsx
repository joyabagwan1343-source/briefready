import type { ValidatedDecision } from "../types/brief";

interface RequirementsBreakdownProps {
  confirmed: ValidatedDecision[];
  unclear: ValidatedDecision[];
  missing: ValidatedDecision[];
  priceBlockers: string[];
}

export function RequirementsBreakdown({
  confirmed,
  unclear,
  missing,
  priceBlockers,
}: RequirementsBreakdownProps) {
  // Defense-in-depth: never display a Confirmed item without a quote.
  const verifiedConfirmed = confirmed.filter(
    (item) => Boolean(item.exact_quote && item.exact_quote.trim())
  );
  const blockerSet = new Set(priceBlockers);

  return (
    <section className="breakdown-grid" aria-label="Requirements breakdown">
      <article className="card bucket-card bucket-confirmed">
        <div className="bucket-header">
          <div>
            <h3>Confirmed Requirements</h3>
            <p className="bucket-sub">Backed by exact client quotes</p>
          </div>
          <span className="bucket-count confirmed">
            {verifiedConfirmed.length}
          </span>
        </div>

        {verifiedConfirmed.length === 0 ? (
          <p className="empty-state">
            No confirmed requirements with verified quotes yet.
          </p>
        ) : (
          <ul className="bucket-list">
            {verifiedConfirmed.map((item) => (
              <li key={item.decision} className="bucket-item">
                <div className="item-title-row">
                  <strong>{item.decision}</strong>
                  <span className="mini-badge confirmed">Quote Verified</span>
                </div>
                {item.summary && <p className="item-summary">{item.summary}</p>}
                <blockquote className="item-quote">
                  &ldquo;{item.exact_quote}&rdquo;
                </blockquote>
              </li>
            ))}
          </ul>
        )}
      </article>

      <article className="card bucket-card bucket-unclear">
        <div className="bucket-header">
          <div>
            <h3>Unclear Requirements</h3>
            <p className="bucket-sub">Mentioned, but vague or conflicting</p>
          </div>
          <span className="bucket-count unclear">{unclear.length}</span>
        </div>

        {unclear.length === 0 ? (
          <p className="empty-state">No vague or contradictory items flagged.</p>
        ) : (
          <ul className="bucket-list">
            {unclear.map((item) => (
              <li key={item.decision} className="bucket-item">
                <div className="item-title-row">
                  <strong>{item.decision}</strong>
                  <span className="mini-badge unclear">
                    {item.reason?.toLowerCase().includes("contradict")
                      ? "Contradiction"
                      : "Needs Clarity"}
                  </span>
                </div>
                <p className="item-summary">
                  {item.reason ||
                    item.summary ||
                    "Mentioned without enough detail to confirm."}
                </p>
                {item.exact_quote && (
                  <blockquote className="item-quote unclear">
                    &ldquo;{item.exact_quote}&rdquo;
                  </blockquote>
                )}
              </li>
            ))}
          </ul>
        )}
      </article>

      <article className="card bucket-card bucket-missing">
        <div className="bucket-header">
          <div>
            <h3>Missing Requirements</h3>
            <p className="bucket-sub">Important gaps not mentioned</p>
          </div>
          <span className="bucket-count missing">{missing.length}</span>
        </div>

        {missing.length === 0 ? (
          <p className="empty-state">All checklist decisions are covered.</p>
        ) : (
          <ul className="bucket-list">
            {missing.map((item) => (
              <li key={item.decision} className="bucket-item">
                <div className="item-title-row">
                  <strong>{item.decision}</strong>
                  {blockerSet.has(item.decision) ? (
                    <span className="mini-badge blocker">Price Blocker</span>
                  ) : (
                    <span className="mini-badge missing">Not Mentioned</span>
                  )}
                </div>
                <p className="item-summary">
                  {item.reason || "Not confirmed in the original client request."}
                </p>
              </li>
            ))}
          </ul>
        )}
      </article>
    </section>
  );
}
