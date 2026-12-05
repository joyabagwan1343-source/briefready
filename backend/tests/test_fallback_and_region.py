"""Tests for Gemini regional error handling, alternative AI fallback, and rule-based mode."""

import json
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
import httpx
import pytest

from app.alternative_ai_client import AlternativeAIAnalyzer
from app.gemini_client import GeminiAnalyzer
from app.main import app, get_alternative_analyzer, get_gemini_analyzer
from app.rate_limit import InMemoryRateLimiter


class _ErrorModelsAPI:
    def __init__(self, error: Exception) -> None:
        self._error = error

    def generate_content(self, **kwargs: Any) -> Any:
        raise self._error


class _ErrorGenAIClient:
    def __init__(self, error: Exception) -> None:
        self.models = _ErrorModelsAPI(error)


@pytest.fixture(autouse=True)
def _reset_app_state() -> Any:
    app.state.rate_limiter = InMemoryRateLimiter(max_requests=25, window_seconds=60)
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()
    app.state.rate_limiter = InMemoryRateLimiter(max_requests=25, window_seconds=60)


def _region_blocked_error() -> genai_errors.APIError:
    return genai_errors.APIError(
        code=400,
        response_json={
            "error": {
                "code": 400,
                "status": "FAILED_PRECONDITION",
                "message": "User location is not supported for the API use.",
            }
        },
    )


def test_region_unsupported_returns_clear_503_with_fallback_flag() -> None:
    """400 FAILED_PRECONDITION returns a clear 503 error state and offers fallback."""
    app.dependency_overrides[get_gemini_analyzer] = lambda: GeminiAnalyzer(
        api_key="dummy-key",
        model="gemini-3.6-flash",
        client=_ErrorGenAIClient(_region_blocked_error()),
    )
    app.dependency_overrides[get_alternative_analyzer] = lambda: AlternativeAIAnalyzer(
        api_key=""
    )

    with TestClient(app) as http_client:
        response = http_client.post(
            "/api/analyze",
            json={
                "client_message": "We need a 4-page website for our dental clinic.",
                "project_type": "website",
            },
        )

    assert response.status_code == 503
    body = response.json()
    assert body["error_code"] == "GEMINI_REGION_UNSUPPORTED"
    assert body["fallback_available"] is True
    assert "FAILED_PRECONDITION" in body["detail"]
    assert "dummy-key" not in body["detail"]


def test_rule_based_fallback_works_for_website_and_verifies_quotes() -> None:
    """When allow_fallback=True, rule-based analyzer works without inventing claims."""
    app.dependency_overrides[get_gemini_analyzer] = lambda: GeminiAnalyzer(
        api_key="dummy-key",
        model="gemini-3.6-flash",
        client=_ErrorGenAIClient(_region_blocked_error()),
    )
    app.dependency_overrides[get_alternative_analyzer] = lambda: AlternativeAIAnalyzer(
        api_key=""
    )

    message = (
        "Hi! We need a 4-page website for our dental clinic with Home, Services, "
        "Team, and Contact pages. It must include an appointment booking request form "
        "and a Google Maps location embed. We will provide all clinic photos and copy. "
        "Target launch is July 15, and we want it looking super modern and clean."
    )

    with TestClient(app) as http_client:
        response = http_client.post(
            "/api/analyze",
            json={
                "client_message": message,
                "project_type": "website",
                "allow_fallback": True,
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["analysis_provider"] == "rule_based_fallback"
    assert body["provider_notice"]
    assert len(body["decisions"]) == 10
    assert body["readiness"]["status"] == "Not ready to price"
    confirmed_names = {d["decision"] for d in body["confirmed"]}
    assert {
        "What is being made",
        "Pages",
        "Features",
        "Who provides content",
        "Deadline",
    }.issubset(confirmed_names)
    for item in body["confirmed"]:
        assert item["exact_quote"] in message
    assert any(d["decision"] == "Design references" for d in body["unclear"])
    assert len(body["deliverables"]) >= 1
    assert len(body["questions"]) >= 1
    assert "# Project Brief (Draft)" in body["project_brief"]


def test_rule_based_fallback_never_invents_confirmed_requirements_on_vague_text() -> None:
    """Vague client text must yield zero Confirmed items in fallback mode."""
    app.dependency_overrides[get_gemini_analyzer] = lambda: GeminiAnalyzer(
        api_key="dummy-key",
        model="gemini-3.6-flash",
        client=_ErrorGenAIClient(_region_blocked_error()),
    )
    app.dependency_overrides[get_alternative_analyzer] = lambda: AlternativeAIAnalyzer(
        api_key=""
    )

    with TestClient(app) as http_client:
        response = http_client.post(
            "/api/analyze",
            json={
                "client_message": "Hey, need something cool and affordable soon. Let's talk!",
                "project_type": "non_website",
                "allow_fallback": True,
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["analysis_provider"] == "rule_based_fallback"
    assert body["confirmed"] == []
    assert body["readiness"]["status"] == "Needs clarification"
    assert len(body["decisions"]) == 5


def test_rule_based_fallback_flags_contradictory_dates_and_budgets() -> None:
    """Conflicting dates or budgets in fallback mode must downgrade to Unclear."""
    app.dependency_overrides[get_gemini_analyzer] = lambda: GeminiAnalyzer(
        api_key="dummy-key",
        model="gemini-3.6-flash",
        client=_ErrorGenAIClient(_region_blocked_error()),
    )
    app.dependency_overrides[get_alternative_analyzer] = lambda: AlternativeAIAnalyzer(
        api_key=""
    )

    message = (
        "Design a 10-slide investor pitch deck. Budget is $1,500 or maybe $3,000. "
        "We need it by June 10, actually make it July 20."
    )
    with TestClient(app) as http_client:
        response = http_client.post(
            "/api/analyze",
            json={
                "client_message": message,
                "project_type": "non_website",
                "allow_fallback": True,
            },
        )

    assert response.status_code == 200
    body = response.json()
    by_name = {d["decision"]: d for d in body["decisions"]}
    assert by_name["Budget"]["status"] == "Unclear"
    assert by_name["Deadline"]["status"] == "Unclear"
    assert body["audit"]["contradictions_detected"] == 2


def test_alternative_ai_provider_runs_when_gemini_region_blocked_and_enforces_no_quote_no_claim() -> None:
    """Alternative AI fallback works cleanly and still goes through Python quote verification."""
    client_message = "Build a 12-slide investor pitch deck. Budget is $2,000."
    alt_payload = {
        "project_type": "non_website",
        "decisions": [
            {
                "decision": "What is being made",
                "status": "Confirmed",
                "summary": "12-slide investor pitch deck",
                "exact_quote": "12-slide investor pitch deck",
            },
            {
                "decision": "Budget",
                "status": "Confirmed",
                "summary": "$2,000",
                "exact_quote": "Budget is $2,000",
            },
            {
                "decision": "Deadline",
                "status": "Confirmed",
                "summary": "August 1",
                "exact_quote": "Due August 1",  # Fabricated by alt AI -> must be rejected!
            },
        ],
        "deliverables": [],
        "questions": [],
    }

    def _mock_transport(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            json={
                "choices": [
                    {"message": {"content": json.dumps(alt_payload)}}
                ]
            },
        )

    mock_http_client = httpx.Client(transport=httpx.MockTransport(_mock_transport))

    app.dependency_overrides[get_gemini_analyzer] = lambda: GeminiAnalyzer(
        api_key="dummy-key",
        model="gemini-3.6-flash",
        client=_ErrorGenAIClient(_region_blocked_error()),
    )
    app.dependency_overrides[get_alternative_analyzer] = lambda: AlternativeAIAnalyzer(
        api_key="alt-dummy-key",
        base_url="https://api.example.com/v1",
        model="alt-model",
        http_client=mock_http_client,
    )

    with TestClient(app) as http_client:
        response = http_client.post(
            "/api/analyze",
            json={
                "client_message": client_message,
                "project_type": "non_website",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["analysis_provider"] == "alternative_ai"
    assert body["provider_notice"]
    assert {d["decision"] for d in body["confirmed"]} == {"What is being made", "Budget"}
    assert body["audit"]["unverified_claims_rejected"] == 1
    assert "August 1" not in body["project_brief"]
