import { useCallback, useEffect, useState } from "react";
import {
  ApiClientError,
  analyzeClientRequest,
  fetchHealth,
} from "./api/client";
import { BriefEditor } from "./components/BriefEditor";
import { DeliverablesChecklist } from "./components/DeliverablesChecklist";
import { EvidenceHighlighter } from "./components/EvidenceHighlighter";
import { HeroSection } from "./components/HeroSection";
import { Navbar } from "./components/Navbar";
import { QuestionsPanel } from "./components/QuestionsPanel";
import { ReadinessBanner } from "./components/ReadinessBanner";
import { RequestWorkspaceForm } from "./components/RequestWorkspaceForm";
import { RequirementsBreakdown } from "./components/RequirementsBreakdown";
import type {
  BriefAnalysisResult,
  HealthResponse,
  ProjectType,
} from "./types/brief";

export default function App() {
  const [healthStatus, setHealthStatus] = useState<
    "checking" | "connected" | "error"
  >("checking");
  const [health, setHealth] = useState<HealthResponse | null>(null);

  const [clientMessage, setClientMessage] = useState<string>("");
  const [projectType, setProjectType] = useState<ProjectType>("website");
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [fallbackAvailable, setFallbackAvailable] = useState<boolean>(false);

  const [analysisResult, setAnalysisResult] =
    useState<BriefAnalysisResult | null>(null);
  const [analyzedSourceMessage, setAnalyzedSourceMessage] =
    useState<string>("");

  const checkHealth = useCallback(async () => {
    setHealthStatus("checking");
    try {
      const data = await fetchHealth();
      setHealth(data);
      setHealthStatus("connected");
    } catch {
      setHealth(null);
      setHealthStatus("error");
    }
  }, []);

  useEffect(() => {
    void checkHealth();
  }, [checkHealth]);

  const handleAnalyze = async (allowFallback = false) => {
    if (!clientMessage.trim()) {
      setErrorMessage(
        "Please paste a client request message before analyzing."
      );
      setFallbackAvailable(false);
      return;
    }

    setIsLoading(true);
    setErrorMessage(null);
    setFallbackAvailable(false);
    const snapshotMessage = clientMessage;

    try {
      const result = await analyzeClientRequest({
        client_message: snapshotMessage,
        project_type: projectType,
        allow_fallback: allowFallback,
      });
      setAnalysisResult(result);
      setAnalyzedSourceMessage(snapshotMessage);
    } catch (error) {
      if (error instanceof ApiClientError) {
        setErrorMessage(error.message);
        setFallbackAvailable(error.fallbackAvailable);
      } else {
        setErrorMessage(
          "An unexpected error occurred while analyzing the request."
        );
        setFallbackAvailable(false);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleReset = () => {
    setClientMessage("");
    setErrorMessage(null);
    setFallbackAvailable(false);
    setAnalysisResult(null);
    setAnalyzedSourceMessage("");
  };

  return (
    <div className="app-shell">
      <Navbar
        healthStatus={healthStatus}
        health={health}
        onRecheckHealth={() => void checkHealth()}
      />

      <main>
        <HeroSection />

        <section
          className="workspace-section"
          id="workspace"
          aria-label="BriefReady Workspace"
        >
          <div className="container workspace-stack">
            <RequestWorkspaceForm
              clientMessage={clientMessage}
              projectType={projectType}
              isLoading={isLoading}
              errorMessage={errorMessage}
              fallbackAvailable={fallbackAvailable}
              hasResults={analysisResult !== null}
              onMessageChange={(val) => {
                setClientMessage(val);
                if (errorMessage) {
                  setErrorMessage(null);
                  setFallbackAvailable(false);
                }
              }}
              onProjectTypeChange={setProjectType}
              onAnalyze={() => void handleAnalyze(false)}
              onAnalyzeWithFallback={() => void handleAnalyze(true)}
              onReset={handleReset}
            />

            {isLoading && (
              <section
                className="card loading-panel"
                aria-live="polite"
                aria-busy="true"
              >
                <div className="loading-spinner-lg" aria-hidden="true" />
                <div>
                  <h3>Extracting claims &amp; verifying exact quotes...</h3>
                  <p>
                    Gemini extracts structured items while Python enforces NO
                    QUOTE, NO CLAIM before building your brief.
                  </p>
                </div>
              </section>
            )}

            {!isLoading && analysisResult && (
              <div className="results-stack" aria-live="polite">
                <ReadinessBanner
                  readiness={analysisResult.readiness}
                  decisions={analysisResult.decisions}
                  audit={analysisResult.audit}
                  analysisProvider={analysisResult.analysis_provider}
                  providerNotice={analysisResult.provider_notice}
                />

                <EvidenceHighlighter
                  originalMessage={analyzedSourceMessage}
                  decisions={analysisResult.decisions}
                />

                <RequirementsBreakdown
                  confirmed={analysisResult.confirmed}
                  unclear={analysisResult.unclear}
                  missing={analysisResult.missing}
                  priceBlockers={analysisResult.readiness.price_blockers}
                />

                <div className="two-col-grid">
                  <DeliverablesChecklist
                    deliverables={analysisResult.deliverables}
                  />
                  <QuestionsPanel questions={analysisResult.questions} />
                </div>

                <BriefEditor verifiedBrief={analysisResult.project_brief} />
              </div>
            )}
          </div>
        </section>
      </main>

      <footer className="footer">
        <div className="container footer-inner">
          <span>
            <strong>BriefReady</strong> &mdash; Deterministic{" "}
            <code>NO QUOTE, NO CLAIM</code> verification.
          </span>
          <span>
            Requests are processed in memory and never stored in a database.
          </span>
        </div>
      </footer>
    </div>
  );
}
