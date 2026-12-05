import { useEffect, useState } from "react";
import type { ValidatedDeliverable } from "../types/brief";

interface DeliverablesChecklistProps {
  deliverables: ValidatedDeliverable[];
}

export function DeliverablesChecklist({
  deliverables,
}: DeliverablesChecklistProps) {
  const [checkedItems, setCheckedItems] = useState<Record<number, boolean>>(
    {}
  );

  useEffect(() => {
    const initial: Record<number, boolean> = {};
    deliverables.forEach((item, index) => {
      initial[index] = item.status === "Confirmed";
    });
    setCheckedItems(initial);
  }, [deliverables]);

  const toggleItem = (index: number) => {
    setCheckedItems((prev) => ({
      ...prev,
      [index]: !prev[index],
    }));
  };

  const completedCount = deliverables.filter(
    (_, idx) => Boolean(checkedItems[idx])
  ).length;

  return (
    <section
      className="card deliverables-card"
      aria-labelledby="deliverables-heading"
    >
      <div className="card-header-row">
        <div>
          <h2 id="deliverables-heading" className="card-title">
            Deliverables Checklist
          </h2>
          <p className="card-description">
            Check off items as you scope them. Unquoted deliverables remain
            marked Tentative.
          </p>
        </div>
        {deliverables.length > 0 && (
          <span className="counter-pill">
            {completedCount} / {deliverables.length} selected
          </span>
        )}
      </div>

      {deliverables.length === 0 ? (
        <p className="empty-state">
          No explicit deliverables were extracted from this message.
        </p>
      ) : (
        <ul className="checklist-items">
          {deliverables.map((item, index) => {
            const isVerifiedConfirmed =
              item.status === "Confirmed" &&
              Boolean(item.exact_quote && item.exact_quote.trim());
            const isChecked = Boolean(checkedItems[index]);

            return (
              <li
                key={`${item.title}-${index}`}
                className={`checklist-row ${isChecked ? "checked" : ""}`}
              >
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={isChecked}
                    onChange={() => toggleItem(index)}
                  />
                  <span className="checkbox-content">
                    <span className="deliverable-title-row">
                      <span className="deliverable-title">{item.title}</span>
                      <span
                        className={`mini-badge ${
                          isVerifiedConfirmed ? "confirmed" : "unclear"
                        }`}
                      >
                        {isVerifiedConfirmed
                          ? "Confirmed"
                          : "Tentative (Needs Confirmation)"}
                      </span>
                    </span>
                    {item.exact_quote && (
                      <span className="deliverable-quote">
                        Quote: &ldquo;{item.exact_quote}&rdquo;
                      </span>
                    )}
                  </span>
                </label>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
