"""FastAPI entrypoint for BriefReady."""

import logging

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.alternative_ai_client import AlternativeAIAnalyzer
from app.config import Settings, get_settings, settings
from app.exceptions import (
    ClientRequestTooLongError,
    EmptyClientRequestError,
    GeminiRegionUnsupportedError,
    GeminiUpstreamError,
    InvalidExtractionError,
    MalformedModelResponseError,
    MissingApiKeyError,
)
from app.fallback_extractor import extract_with_rule_based_fallback
from app.gemini_client import GeminiAnalyzer
from app.rate_limit import InMemoryRateLimiter
from app.schemas import AnalysisProvider, AnalyzeRequest, BriefAnalysisResult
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


def get_alternative_analyzer(
    app_settings: Settings = Depends(get_settings),
) -> AlternativeAIAnalyzer:
    """Create an optional OpenAI-compatible analyzer from server-side settings."""
    return AlternativeAIAnalyzer(
        api_key=app_settings.alt_ai_api_key,
        base_url=app_settings.alt_ai_base_url,
        model=app_settings.alt_ai_model,
        timeout_seconds=app_settings.alt_ai_timeout_seconds,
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
    alt_analyzer: AlternativeAIAnalyzer = Depends(get_alternative_analyzer),
) -> BriefAnalysisResult | JSONResponse:
    """Extract structured claims via AI (or safe fallback) and verify in Python."""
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

    provider_used: AnalysisProvider = "gemini"
    provider_notice: str | None = None
    raw_extraction = None

    try:
        raw_extraction = analyzer.extract_analysis(
            client_message=validated_message,
            project_type=payload.project_type,
        )
    except (
        MissingApiKeyError,
        GeminiRegionUnsupportedError,
        MalformedModelResponseError,
        GeminiUpstreamError,
    ) as primary_exc:
        if alt_analyzer.is_configured:
            try:
                raw_extraction = alt_analyzer.extract_analysis(
                    client_message=validated_message,
                    project_type=payload.project_type,
                )
                provider_used = "alternative_ai"
                provider_notice = (
                    "Primary Gemini AI was unavailable; analysis completed using the "
                    "configured alternative AI provider with full Python quote verification."
                )
            except (MalformedModelResponseError, GeminiUpstreamError, MissingApiKeyError) as alt_exc:
                if not payload.allow_fallback:
                    return JSONResponse(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        content={
                            "detail": str(alt_exc),
                            "error_code": "AI_UNAVAILABLE",
                            "fallback_available": True,
                        },
                    )
                raw_extraction = extract_with_rule_based_fallback(
                    client_message=validated_message,
                    project_type=payload.project_type,
                )
                provider_used = "rule_based_fallback"
                provider_notice = (
                    "AI services are unavailable. Analyzed using BriefReady's deterministic "
                    "quote-only fallback—no requirements were invented."
                )
        elif payload.allow_fallback:
            raw_extraction = extract_with_rule_based_fallback(
                client_message=validated_message,
                project_type=payload.project_type,
            )
            provider_used = "rule_based_fallback"
            provider_notice = (
                "Gemini AI is unavailable; analyzed using BriefReady's deterministic "
                "quote-only fallback. No requirements were invented."
            )
        else:
            if isinstance(primary_exc, MissingApiKeyError):
                return JSONResponse(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    content={
                        "detail": str(primary_exc),
                        "error_code": "MISSING_API_KEY",
                        "fallback_available": True,
                    },
                )
            if isinstance(primary_exc, GeminiRegionUnsupportedError):
                return JSONResponse(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    content={
                        "detail": str(primary_exc),
                        "error_code": "GEMINI_REGION_UNSUPPORTED",
                        "fallback_available": True,
                    },
                )
            return JSONResponse(
                status_code=status.HTTP_502_BAD_GATEWAY,
                content={
                    "detail": str(primary_exc),
                    "error_code": "AI_UNAVAILABLE",
                    "fallback_available": True,
                },
            )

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

    result.analysis_provider = provider_used
    result.provider_notice = provider_notice

    logger.info(
        "Analyzed request: provider=%s project_type=%s chars=%d readiness=%s rejected_claims=%d",
        provider_used,
        result.project_type,
        len(validated_message),
        result.readiness.status,
        result.audit.unverified_claims_rejected,
    )
    return result
