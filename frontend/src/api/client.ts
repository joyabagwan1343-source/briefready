import type {
  AnalyzeRequest,
  BriefAnalysisResult,
  HealthResponse,
} from "../types/brief";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.trim() || "http://localhost:8000";

export class ApiClientError extends Error {
  status: number;

  constructor(message: string, status = 0) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
  }
}

async function parseErrorDetail(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
  } catch {
    // Fallback to HTTP status text if body is not JSON.
  }
  return `Request failed (${response.status} ${response.statusText}).`;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/api/health`);
  if (!response.ok) {
    throw new ApiClientError(await parseErrorDetail(response), response.status);
  }
  return (await response.json()) as HealthResponse;
}

export async function analyzeClientRequest(
  payload: AnalyzeRequest,
  timeoutMs = 45_000
): Promise<BriefAnalysisResult> {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`${API_BASE_URL}/api/analyze`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new ApiClientError(
        await parseErrorDetail(response),
        response.status
      );
    }

    return (await response.json()) as BriefAnalysisResult;
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiClientError(
        "The analysis request timed out. Please check your connection and try again.",
        408
      );
    }
    throw new ApiClientError(
      "Could not reach the BriefReady backend server. Confirm it is running and try again.",
      0
    );
  } finally {
    window.clearTimeout(timeoutId);
  }
}
