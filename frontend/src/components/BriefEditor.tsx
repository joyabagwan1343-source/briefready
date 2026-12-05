import { useEffect, useState } from "react";
import { copyTextToClipboard } from "../utils/clipboard";

interface BriefEditorProps {
  verifiedBrief: string;
}

export function BriefEditor({ verifiedBrief }: BriefEditorProps) {
  const [draftText, setDraftText] = useState(verifiedBrief);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setDraftText(verifiedBrief);
    setCopied(false);
  }, [verifiedBrief]);

  const isEdited = draftText !== verifiedBrief;

  const handleCopyBrief = async () => {
    const ok = await copyTextToClipboard(draftText);
    if (ok) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    }
  };

  return (
    <section className="card brief-card" aria-labelledby="brief-heading">
      <div className="card-header-row">
        <div>
          <div className="brief-title-row">
            <h2 id="brief-heading" className="card-title">
              Editable Project Brief
            </h2>
            <span
              className={`mini-badge ${isEdited ? "unclear" : "confirmed"}`}
            >
              {isEdited ? "Edited by You" : "Python-Verified Draft"}
            </span>
          </div>
          <p className="card-description">
            Assembled strictly in Python from verified quotes and open gaps.
            Edit freely before sharing.
          </p>
        </div>

        <div className="brief-actions">
          {isEdited && (
            <button
              type="button"
              className="btn-ghost btn-sm"
              onClick={() => setDraftText(verifiedBrief)}
            >
              Restore Verified Draft
            </button>
          )}
          <button
            type="button"
            className="btn-primary btn-sm"
            onClick={() => void handleCopyBrief()}
          >
            {copied ? "Copied Brief!" : "Copy Brief"}
          </button>
        </div>
      </div>

      <label htmlFor="project-brief-editor" className="sr-only">
        Editable project brief text
      </label>
      <textarea
        id="project-brief-editor"
        className="brief-textarea"
        rows={18}
        value={draftText}
        onChange={(e) => setDraftText(e.target.value)}
      />
    </section>
  );
}
