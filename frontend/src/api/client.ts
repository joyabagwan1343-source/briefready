import type {
  AnalyzeRequest,
  BriefAnalysisResult,
  HealthResponse,
} from "../types/brief";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.trim() || "http://localhost:8000";

export class ApiClientError extends Error {
  status: number;
  errorCode?: string;
  fallbackAvailable: boolean;

  constructor(
    message: string,
    status = 0,
    errorCode?: string,
    fallbackAvailable = false
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.errorCode = errorCode;
    this.fallbackAvailable = fallbackAvailable;
  }
}

interface ParsedErrorInfo {
  detail: string;
  errorCode?: string;
  fallbackAvailable: boolean;
}

async function parseErrorInfo(response: Response): Promise<ParsedErrorInfo> {
  try {
    const data = (await response.json()) as {
      detail?: unknown;
      error_code?: unknown;
      fallback_available?: unknown;
    };
    const detail =
      typeof data.detail === "string" && data.detail.trim()
        ? data.detail
        : `Request failed (${response.status} ${response.statusText}).`;
    return {
      detail,
      errorCode:
        typeof data.error_code === "string" ? data.error_code : undefined,
      fallbackAvailable: data.fallback_available === true,
    };
  } catch {
    return {
      detail: `Request failed (${response.status} ${response.statusText}).`,
      fallbackAvailable: false,
    };
  }
}

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/api/health`);
  if (!response.ok) {
    const info = await parseErrorInfo(response);
    throw new ApiClientError(
      info.detail,
      response.status,
      info.errorCode,
      info.fallbackAvailable
    );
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
      const info = await parseErrorInfo(response);
      throw new ApiClientError(
        info.detail,
        response.status,
        info.errorCode,
        info.fallbackAvailable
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
