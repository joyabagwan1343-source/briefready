import type { HealthResponse } from "../types/brief";

interface NavbarProps {
  healthStatus: "checking" | "connected" | "error";
  health: HealthResponse | null;
  onRecheckHealth: () => void;
}

export function Navbar({
  healthStatus,
  health,
  onRecheckHealth,
}: NavbarProps) {
  return (
    <header className="navbar">
      <div className="container navbar-inner">
        <a href="#top" className="brand" aria-label="BriefReady Home">
          <span className="brand-mark" aria-hidden="true">
            B
          </span>
          <span className="brand-name">BriefReady</span>
          <span className="brand-tag">NO QUOTE, NO CLAIM</span>
        </a>

        <nav className="nav-actions" aria-label="Primary navigation">
          <button
            type="button"
            className={`health-pill ${healthStatus}`}
            onClick={onRecheckHealth}
            title={
              health
                ? `Connected to ${health.service}`
                : "Click to re-check backend connection"
            }
          >
            <span className="health-dot" aria-hidden="true" />
            {healthStatus === "checking" && "Checking API..."}
            {healthStatus === "connected" && "API Ready"}
            {healthStatus === "error" && "API Offline (Retry)"}
          </button>

          <a href="#workspace" className="nav-cta">
            Analyze Request
          </a>
        </nav>
      </div>
    </header>
  );
}
