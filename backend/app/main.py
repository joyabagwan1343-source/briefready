"""FastAPI entrypoint for BriefReady."""

import logging

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings, settings
from app.exceptions import (
    ClientRequestTooLongError,
    EmptyClientRequestError,
    GeminiUpstreamError,
    InvalidExtractionError,
    MalformedModelResponseError,
    MissingApiKeyError,
)
from app.gemini_client import GeminiAnalyzer
from app.rate_limit import InMemoryRateLimiter
from app.schemas import AnalyzeRequest, BriefAnalysisResult
from app.validator import validate_analysis, validate_client_request

logger = logging.getLogger("briefready.api")

MAX_RAW_BODY_BYTES = 64_000

app = FastAPI(
    title="BriefReady API",
    version="0.1.0",
    description="Convert vague client project requests into verified project briefs.",
)

app.state.rate_limiter = InMemoryRateLimiter(
    max_requests=settings.rate_limit_requests,
    window_seconds=settings.rate_limit_window_seconds,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_allowed_origins_list(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def get_gemini_analyzer(
    app_settings: Settings = Depends(get_settings),
) -> GeminiAnalyzer:
    """Create a GeminiAnalyzer configured from server-side settings."""
    return GeminiAnalyzer(
        api_key=app_settings.gemini_api_key,
        model=app_settings.gemini_model,
        timeout_seconds=app_settings.gemini_timeout_seconds,
    )


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Return service health status for local and deployment checks."""
    return {"status": "ok", "service": "briefready-backend"}


@app.post("/api/analyze", response_model=BriefAnalysisResult)
def analyze_client_request(
    payload: AnalyzeRequest,
    request: Request,
    analyzer: GeminiAnalyzer = Depends(get_gemini_analyzer),
) -> BriefAnalysisResult:
    """Extract structured claims via Gemini and verify every quote in Python."""
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > MAX_RAW_BODY_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Request payload is too large.",
        )

    client_ip = request.client.host if request.client else "unknown"
    if not app.state.rate_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a minute before trying again.",
        )

    try:
        validated_message = validate_client_request(payload.client_message)
    except EmptyClientRequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except ClientRequestTooLongError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc

    try:
        raw_extraction = analyzer.extract_analysis(
            client_message=validated_message,
            project_type=payload.project_type,
        )
    except MissingApiKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except (MalformedModelResponseError, GeminiUpstreamError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    try:
        result = validate_analysis(
            client_message=validated_message,
            raw_extraction=raw_extraction,
        )
    except InvalidExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    logger.info(
        "Analyzed request: project_type=%s chars=%d readiness=%s rejected_claims=%d",
        result.project_type,
        len(validated_message),
        result.readiness.status,
        result.audit.unverified_claims_rejected,
    )
    return result
