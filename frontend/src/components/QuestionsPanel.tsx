import { useState } from "react";
import type { ClientQuestion } from "../types/brief";
import { copyTextToClipboard } from "../utils/clipboard";

interface QuestionsPanelProps {
  questions: ClientQuestion[];
}

export function QuestionsPanel({ questions }: QuestionsPanelProps) {
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);
  const [copiedAll, setCopiedAll] = useState(false);

  const handleCopySingle = async (question: string, index: number) => {
    const ok = await copyTextToClipboard(question);
    if (ok) {
      setCopiedIndex(index);
      window.setTimeout(() => {
        setCopiedIndex((current) => (current === index ? null : current));
      }, 1800);
    }
  };

  const handleCopyAll = async () => {
    const formatted = questions
      .map((q, idx) => `${idx + 1}. ${q.question}`)
      .join("\n");
    const ok = await copyTextToClipboard(formatted);
    if (ok) {
      setCopiedAll(true);
      window.setTimeout(() => setCopiedAll(false), 1800);
    }
  };

  return (
    <section
      className="card questions-card"
      aria-labelledby="questions-heading"
    >
      <div className="card-header-row">
        <div>
          <h2 id="questions-heading" className="card-title">
            Prioritized Client Questions
          </h2>
          <p className="card-description">
            Copy individual questions or the full list to send manually to your
            client.
          </p>
        </div>

        {questions.length > 0 && (
          <button
            type="button"
            className="btn-secondary btn-sm"
            onClick={() => void handleCopyAll()}
          >
            {copiedAll ? "Copied All!" : "Copy All Questions"}
          </button>
        )}
      </div>

      {questions.length === 0 ? (
        <p className="empty-state">
          No open questions remain—every required decision is confirmed.
        </p>
      ) : (
        <ol className="questions-list">
          {questions.map((item, index) => (
            <li key={`${item.question}-${index}`} className="question-row">
              <div className="question-body">
                <div className="question-meta">
                  <span className={`priority-badge priority-${item.priority}`}>
                    {item.priority.toUpperCase()}
                  </span>
                  {item.related_decision && (
                    <span className="decision-tag">
                      {item.related_decision}
                    </span>
                  )}
                </div>
                <p className="question-text">{item.question}</p>
                <p className="question-reason">{item.reason}</p>
              </div>

              <button
                type="button"
                className="btn-ghost btn-sm copy-question-btn"
                aria-label={`Copy question ${index + 1}`}
                onClick={() => void handleCopySingle(item.question, index)}
              >
                {copiedIndex === index ? "Copied!" : "Copy"}
              </button>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
