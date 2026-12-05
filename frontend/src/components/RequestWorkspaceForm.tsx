import { SAMPLE_REQUESTS } from "../data/samples";
import type { ProjectType } from "../types/brief";

const MAX_MESSAGE_CHARS = 15_000;

interface RequestWorkspaceFormProps {
  clientMessage: string;
  projectType: ProjectType;
  isLoading: boolean;
  errorMessage: string | null;
  fallbackAvailable: boolean;
  hasResults: boolean;
  onMessageChange: (value: string) => void;
  onProjectTypeChange: (value: ProjectType) => void;
  onAnalyze: () => void;
  onAnalyzeWithFallback: () => void;
  onReset: () => void;
}

export function RequestWorkspaceForm({
  clientMessage,
  projectType,
  isLoading,
  errorMessage,
  fallbackAvailable,
  hasResults,
  onMessageChange,
  onProjectTypeChange,
  onAnalyze,
  onAnalyzeWithFallback,
  onReset,
}: RequestWorkspaceFormProps) {
  const charCount = clientMessage.length;
  const isOverLimit = charCount > MAX_MESSAGE_CHARS;

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onAnalyze();
  };

  return (
    <section className="card input-card" aria-labelledby="workspace-heading">
      <div className="card-header-row">
        <div>
          <h2 id="workspace-heading" className="card-title">
            Client Request Input
          </h2>
          <p className="card-description">
            Paste the client&apos;s exact message below. Original wording is
            preserved verbatim for quote verification.
          </p>
        </div>

        <div className="sample-buttons" aria-label="Sample requests">
          {SAMPLE_REQUESTS.map((sample) => (
            <button
              key={sample.projectType}
              type="button"
              className="btn-ghost btn-sm"
              disabled={isLoading}
              onClick={() => {
                onProjectTypeChange(sample.projectType);
                onMessageChange(sample.message);
              }}
            >
              {sample.label}
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="workspace-form">
        <div className="field-group">
          <span id="project-type-label" className="field-label">
            Project Type Checklist
          </span>
          <div
            className="segmented-control"
            role="radiogroup"
            aria-labelledby="project-type-label"
          >
            <button
              type="button"
              role="radio"
              aria-checked={projectType === "website"}
              className={`segment-btn ${
                projectType === "website" ? "active" : ""
              }`}
              disabled={isLoading}
              onClick={() => onProjectTypeChange("website")}
            >
              <span className="segment-title">Website Project</span>
              <span className="segment-meta">10-decision checklist</span>
            </button>

            <button
              type="button"
              role="radio"
              aria-checked={projectType === "non_website"}
              className={`segment-btn ${
                projectType === "non_website" ? "active" : ""
              }`}
              disabled={isLoading}
              onClick={() => onProjectTypeChange("non_website")}
            >
              <span className="segment-title">Non-Website Project</span>
              <span className="segment-meta">5-decision checklist</span>
            </button>
          </div>
        </div>

        <div className="field-group">
          <div className="label-row">
            <label htmlFor="client-message-input" className="field-label">
              Original Client Message
            </label>
            <span
              className={`char-counter ${isOverLimit ? "over-limit" : ""}`}
              aria-live="polite"
            >
              {charCount.toLocaleString()} /{" "}
              {MAX_MESSAGE_CHARS.toLocaleString()} chars
            </span>
          </div>

          <textarea
            id="client-message-input"
            className="message-textarea"
            rows={7}
            value={clientMessage}
            disabled={isLoading}
            onChange={(e) => onMessageChange(e.target.value)}
            placeholder="Paste an email, Slack message, or WhatsApp inquiry from your client..."
          />
          <p className="privacy-hint">
            Tip: Avoid pasting passwords, private keys, or sensitive personal
            identifiers.
          </p>
        </div>

        {errorMessage && (
          <div className="alert-error" role="alert">
            <div className="alert-error-body">
              <strong>AI analysis is currently unavailable</strong>
              <p>{errorMessage}</p>
            </div>
            <div className="alert-error-actions">
              {fallbackAvailable && (
                <button
                  type="button"
                  className="btn-secondary btn-sm"
                  onClick={onAnalyzeWithFallback}
                  disabled={isLoading}
                >
                  Analyze Without AI (Quote-Verified Fallback)
                </button>
              )}
              <button
                type="button"
                className="btn-ghost btn-sm"
                onClick={onAnalyze}
                disabled={isLoading}
              >
                Retry AI
              </button>
            </div>
          </div>
        )}

        <div className="form-actions">
          <button
            type="submit"
            className="btn-primary"
            disabled={isLoading || !clientMessage.trim() || isOverLimit}
          >
            {isLoading ? (
              <>
                <span className="spinner" aria-hidden="true" />
                Analyzing &amp; Verifying Quotes...
              </>
            ) : (
              "Analyze Request"
            )}
          </button>

          {(clientMessage.length > 0 || hasResults || errorMessage) && (
            <button
              type="button"
              className="btn-secondary"
              disabled={isLoading}
              onClick={onReset}
            >
              Reset Analysis
            </button>
          )}
        </div>
      </form>
    </section>
  );
}
