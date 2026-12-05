import type { ValidatedDecision } from "../types/brief";

interface EvidenceHighlighterProps {
  originalMessage: string;
  decisions: ValidatedDecision[];
}

interface TextSegment {
  text: string;
  tone: "plain" | "confirmed" | "unclear";
  label?: string;
}

function buildHighlightedSegments(
  originalMessage: string,
  decisions: ValidatedDecision[]
): TextSegment[] {
  const normalized = originalMessage.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  const spans = decisions
    .filter(
      (d): d is ValidatedDecision & { quote_start: number; quote_end: number } =>
        (d.status === "Confirmed" || d.status === "Unclear") &&
        typeof d.quote_start === "number" &&
        typeof d.quote_end === "number" &&
        d.quote_start >= 0 &&
        d.quote_end <= normalized.length &&
        d.quote_end > d.quote_start
    )
    .sort((a, b) => {
      if (a.quote_start !== b.quote_start) {
        return a.quote_start - b.quote_start;
      }
      // Prefer Confirmed over Unclear if starting at same offset
      if (a.status !== b.status) {
        return a.status === "Confirmed" ? -1 : 1;
      }
      return b.quote_end - a.quote_end;
    });

  const segments: TextSegment[] = [];
  let cursor = 0;

  for (const span of spans) {
    if (span.quote_start < cursor) {
      // Skip overlapping range to keep original message 100% intact.
      continue;
    }
    if (span.quote_start > cursor) {
      segments.push({
        text: normalized.slice(cursor, span.quote_start),
        tone: "plain",
      });
    }
    segments.push({
      text: normalized.slice(span.quote_start, span.quote_end),
      tone: span.status === "Confirmed" ? "confirmed" : "unclear",
      label: `${span.decision} (${span.status})`,
    });
    cursor = span.quote_end;
  }

  if (cursor < normalized.length) {
    segments.push({
      text: normalized.slice(cursor),
      tone: "plain",
    });
  }

  return segments;
}

export function EvidenceHighlighter({
  originalMessage,
  decisions,
}: EvidenceHighlighterProps) {
  const segments = buildHighlightedSegments(originalMessage, decisions);

  return (
    <section className="card evidence-card" aria-labelledby="evidence-heading">
      <div className="card-header-row">
        <div>
          <h2 id="evidence-heading" className="card-title">
            Original Request &amp; Exact Evidence Quotations
          </h2>
          <p className="card-description">
            Client wording is preserved untouched. Highlighted passages show the
            exact text verified by Python.
          </p>
        </div>

        <div className="legend">
          <span className="legend-item">
            <mark className="quote-mark confirmed">Confirmed quote</mark>
          </span>
          <span className="legend-item">
            <mark className="quote-mark unclear">Unclear quote</mark>
          </span>
        </div>
      </div>

      <div className="original-message-box">
        {segments.map((segment, index) => {
          if (segment.tone === "plain") {
            return <span key={index}>{segment.text}</span>;
          }
          return (
            <mark
              key={index}
              className={`quote-mark ${segment.tone}`}
              title={segment.label}
            >
              {segment.text}
            </mark>
          );
        })}
      </div>
    </section>
  );
}
