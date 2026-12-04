import { useCallback, useEffect, useState } from "react";

interface HealthResponse {
  status: string;
  service: string;
}

type ConnectionState = "checking" | "connected" | "error";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.trim() || "http://localhost:8000";

export default function App() {
  const [state, setState] = useState<ConnectionState>("checking");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string>("");

  const checkHealth = useCallback(async () => {
    setState("checking");
    setErrorMessage("");
    try {
      const response = await fetch(`${API_BASE_URL}/api/health`);
      if (!response.ok) {
        throw new Error(`HTTP ${response.status} ${response.statusText}`);
      }
      const data = (await response.json()) as HealthResponse;
      setHealth(data);
      setState("connected");
    } catch (err) {
      setHealth(null);
      setState("error");
      setErrorMessage(
        err instanceof Error ? err.message : "Unable to reach backend."
      );
    }
  }, []);

  useEffect(() => {
    void checkHealth();
  }, [checkHealth]);

  return (
    <main className="container">
      <header className="header">
        <h1>BriefReady</h1>
        <p className="subtitle">
          Convert vague client requests into verified, quote-backed project briefs.
        </p>
      </header>

      <section className="card" aria-live="polite">
        <h2>Milestone 1: System Health Check</h2>
        <p className="endpoint">
          Backend target: <code>{API_BASE_URL}/api/health</code>
        </p>

        {state === "checking" && (
          <p className="status checking">Checking backend connection...</p>
        )}

        {state === "connected" && health && (
          <div className="status connected">
            <strong>Backend connected</strong>
            <p>
              Status: <code>{health.status}</code> | Service:{" "}
              <code>{health.service}</code>
            </p>
          </div>
        )}

        {state === "error" && (
          <div className="status error">
            <strong>Backend unreachable</strong>
            <p>{errorMessage}</p>
          </div>
        )}

        <button type="button" onClick={() => void checkHealth()} className="btn">
          Re-check Connection
        </button>
      </section>
    </main>
  );
}
