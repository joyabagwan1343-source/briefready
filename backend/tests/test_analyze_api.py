"""Milestone 3 integration tests for POST /api/analyze using mocked Gemini responses."""

import json
import logging
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
import pytest

from app.config import Settings, get_settings
from app.constants import MAX_CLIENT_MESSAGE_LENGTH
from app.gemini_client import GEMINI_EXTRACTION_SCHEMA, GeminiAnalyzer
from app.main import app, get_gemini_analyzer
from app.rate_limit import InMemoryRateLimiter


class FakeModelsAPI:
    """Fake google-genai models namespace returning controlled responses."""

    def __init__(self, response_text: str | None = None, error: Exception | None = None) -> None:
        self._response_text = response_text
        self._error = error
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self._error is not None:
            raise self._error
        return SimpleNamespace(text=self._response_text)


class FakeGenAIClient:
    """Fake google-genai Client holding a FakeModelsAPI."""

    def __init__(self, response_text: str | None = None, error: Exception | None = None) -> None:
        self.models = FakeModelsAPI(response_text=response_text, error=error)


@pytest.fixture(autouse=True)
def reset_overrides_and_rate_limiter() -> Any:
    """Ensure clean FastAPI dependency overrides and rate-limiter state per test."""
    app.state.rate_limiter = InMemoryRateLimiter(max_requests=15, window_seconds=60)
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()
    app.state.rate_limiter = InMemoryRateLimiter(max_requests=15, window_seconds=60)


def _override_analyzer(fake_client: FakeGenAIClient, api_key: str = "dummy-test-key") -> None:
    app.dependency_overrides[get_gemini_analyzer] = lambda: GeminiAnalyzer(
        api_key=api_key,
        model="gemini-3.6-flash",
        timeout_seconds=30,
        client=fake_client,
    )


def test_analyze_website_success_with_mocked_gemini() -> None:
    """POST /api/analyze parses Gemini JSON, verifies quotes, and returns Ready to give a price."""
    client_message = (
        "We need a company website for our law firm. "
        "Pages required: Home, Team, Practice Areas, Contact. "
        "Features needed: contact form and newsletter signup. "
        "We will supply all text and headshots. "
        "Target launch is August 15. "
        "Done means all 4 pages work on desktop and mobile."
    )
    mock_payload = {
        "project_type": "website",
        "decisions": [
            {
                "decision": "What is being made",
                "status": "Confirmed",
                "summary": "Company website for a law firm",
                "exact_quote": "company website for our law firm",
            },
            {
                "decision": "Pages",
                "status": "Confirmed",
                "summary": "Home, Team, Practice Areas, Contact",
                "exact_quote": "Home, Team, Practice Areas, Contact",
            },
            {
                "decision": "Features",
                "status": "Confirmed",
                "summary": "Contact form and newsletter signup",
                "exact_quote": "contact form and newsletter signup",
            },
            {
                "decision": "Who provides content",
                "status": "Confirmed",
                "summary": "Client supplies text and headshots",
                "exact_quote": "We will supply all text and headshots",
            },
            {
                "decision": "Deadline",
                "status": "Confirmed",
                "summary": "August 15",
                "exact_quote": "Target launch is August 15",
            },
            {
                "decision": "Definition of done",
                "status": "Confirmed",
                "summary": "All 4 pages work on desktop and mobile",
                "exact_quote": "all 4 pages work on desktop and mobile",
            },
        ],
        "deliverables": [
            {
                "title": "4-page law firm website",
                "status": "Confirmed",
                "exact_quote": "company website for our law firm",
            }
        ],
        "questions": [],
    }
    fake_client = FakeGenAIClient(response_text=json.dumps(mock_payload))
    _override_analyzer(fake_client)

    with TestClient(app) as http_client:
        response = http_client.post(
            "/api/analyze",
            json={"client_message": client_message, "project_type": "website"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["project_type"] == "website"
    assert body["readiness"]["status"] == "Ready to give a price"
    assert body["readiness"]["ready_to_give_price"] is True
    assert body["readiness"]["ready_to_start"] is False
    assert len(body["decisions"]) == 10
    assert len(body["confirmed"]) == 6
    assert len(body["missing"]) == 4
    assert body["audit"]["unverified_claims_rejected"] == 0
    assert "Client quote: \"Target launch is August 15\"" in body["project_brief"]
    assert len(fake_client.models.calls) == 1


def test_analyze_enforces_requested_non_website_project_type() -> None:
    """Even if Gemini echoes 'website', Python enforces the requested non_website checklist."""
    client_message = "Design a 6-page brand style guide PDF by September 1."
    mock_payload = {
        "project_type": "website",
        "decisions": [
            {
                "decision": "What is being made",
                "status": "Confirmed",
                "summary": "6-page brand style guide PDF",
                "exact_quote": "6-page brand style guide PDF",
            },
            {
                "decision": "Deadline",
                "status": "Confirmed",
                "summary": "September 1",
                "exact_quote": "by September 1",
            },
        ],
        "deliverables": [],
        "questions": [],
    }
    _override_analyzer(FakeGenAIClient(response_text=json.dumps(mock_payload)))

    with TestClient(app) as http_client:
        response = http_client.post(
            "/api/analyze",
            json={"client_message": client_message, "project_type": "non_website"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["project_type"] == "non_website"
    assert len(body["decisions"]) == 5
    assert body["readiness"]["status"] == "Needs clarification"


def test_analyze_rejects_fabricated_quotes_from_gemini() -> None:
    """Python must reject any Confirmed claim whose quote is missing from the client text."""
    client_message = "We need a simple portfolio website for an architect."
    mock_payload = {
        "project_type": "website",
        "decisions": [
            {
                "decision": "What is being made",
                "status": "Confirmed",
                "summary": "Portfolio website for an architect",
                "exact_quote": "portfolio website for an architect",
            },
            {
                "decision": "Budget",
                "status": "Confirmed",
                "summary": "$5,000",
                "exact_quote": "Our budget is $5,000",  # Fabricated by AI
            },
        ],
        "deliverables": [],
        "questions": [],
    }
    _override_analyzer(FakeGenAIClient(response_text=json.dumps(mock_payload)))

    with TestClient(app) as http_client:
        response = http_client.post(
            "/api/analyze",
            json={"client_message": client_message, "project_type": "website"},
        )

    assert response.status_code == 200
    body = response.json()
    assert [d["decision"] for d in body["confirmed"]] == ["What is being made"]
    assert body["audit"]["unverified_claims_rejected"] == 1
    assert "$5,000" not in body["project_brief"]


@pytest.mark.parametrize(
    "bad_response_text",
    [
        "not valid json {{{",
        '{"unexpected": "schema"}',
        "",
        None,
    ],
)
def test_analyze_rejects_invalid_json_and_malformed_model_responses(
    bad_response_text: str | None,
) -> None:
    """Malformed JSON, schema mismatches, or empty Gemini responses return HTTP 502."""
    _override_analyzer(FakeGenAIClient(response_text=bad_response_text))

    with TestClient(app) as http_client:
        response = http_client.post(
            "/api/analyze",
            json={
                "client_message": "Build a website for our cafe.",
                "project_type": "website",
            },
        )

    assert response.status_code == 502
    assert "detail" in response.json()


def test_analyze_missing_api_key_returns_503() -> None:
    """Missing GEMINI_API_KEY fails safely with HTTP 503 without calling Gemini."""
    app.dependency_overrides[get_settings] = lambda: Settings(
        gemini_api_key="",
        _env_file=None,
    )

    with TestClient(app) as http_client:
        response = http_client.post(
            "/api/analyze",
            json={
                "client_message": "Build a website for our cafe.",
                "project_type": "website",
            },
        )

    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]


def test_analyze_handles_gemini_api_error_and_timeout() -> None:
    """Upstream Gemini APIError or TimeoutError returns HTTP 502 without leaking secrets."""
    api_error = genai_errors.APIError(
        code=503,
        response_json={"error": {"message": "Model overloaded"}},
    )
    _override_analyzer(FakeGenAIClient(error=api_error))

    with TestClient(app) as http_client:
        res_api_err = http_client.post(
            "/api/analyze",
            json={
                "client_message": "Build a website for our cafe.",
                "project_type": "website",
            },
        )

    assert res_api_err.status_code == 502
    assert "AI analysis service" in res_api_err.json()["detail"]

    _override_analyzer(FakeGenAIClient(error=TimeoutError("Timed out")))
    with TestClient(app) as http_client:
        res_timeout = http_client.post(
            "/api/analyze",
            json={
                "client_message": "Build a website for our cafe.",
                "project_type": "website",
            },
        )

    assert res_timeout.status_code == 502
    assert "timed out" in res_timeout.json()["detail"].lower()


@pytest.mark.parametrize("empty_message", ["", "   \n\t  "])
def test_analyze_empty_input_returns_400_without_calling_gemini(
    empty_message: str,
) -> None:
    """Empty or whitespace-only client_message returns 400 before Gemini is called."""
    fake_client = FakeGenAIClient(response_text="{}")
    _override_analyzer(fake_client)

    with TestClient(app) as http_client:
        response = http_client.post(
            "/api/analyze",
            json={"client_message": empty_message, "project_type": "website"},
        )

    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()
    assert fake_client.models.calls == []


def test_analyze_oversized_input_and_rate_limit() -> None:
    """Oversized inputs return 413 and exceeding rate limit returns 429."""
    fake_client = FakeGenAIClient(
        response_text=json.dumps(
            {
                "project_type": "website",
                "decisions": [],
                "deliverables": [],
                "questions": [],
            }
        )
    )
    _override_analyzer(fake_client)

    with TestClient(app) as http_client:
        oversized_res = http_client.post(
            "/api/analyze",
            json={
                "client_message": "x" * (MAX_CLIENT_MESSAGE_LENGTH + 1),
                "project_type": "website",
            },
        )
        assert oversized_res.status_code == 413

        app.state.rate_limiter = InMemoryRateLimiter(max_requests=2, window_seconds=60)
        for _ in range(2):
            ok_res = http_client.post(
                "/api/analyze",
                json={
                    "client_message": "Need a simple website.",
                    "project_type": "website",
                },
            )
            assert ok_res.status_code == 200

        limited_res = http_client.post(
            "/api/analyze",
            json={
                "client_message": "Need a simple website.",
                "project_type": "website",
            },
        )
        assert limited_res.status_code == 429


def test_analyze_does_not_log_api_key_or_sensitive_client_message(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify neither API keys nor raw client messages appear in backend logs."""
    secret_key = "SUPER_SECRET_TEST_KEY_VALUE"
    sensitive_text = "Confidential launch for Project Apollo at 99 Secret Street."
    mock_payload = {
        "project_type": "website",
        "decisions": [
            {
                "decision": "What is being made",
                "status": "Confirmed",
                "summary": "Project Apollo launch site",
                "exact_quote": "Confidential launch for Project Apollo",
            }
        ],
        "deliverables": [],
        "questions": [],
    }
    _override_analyzer(
        FakeGenAIClient(response_text=json.dumps(mock_payload)),
        api_key=secret_key,
    )

    with caplog.at_level(logging.INFO):
        with TestClient(app) as http_client:
            response = http_client.post(
                "/api/analyze",
                json={"client_message": sensitive_text, "project_type": "website"},
            )

    assert response.status_code == 200
    all_logs = "\n".join(record.getMessage() for record in caplog.records)
    assert secret_key not in all_logs
    assert "99 Secret Street" not in all_logs
    assert "Project Apollo" not in all_logs


def test_gemini_extraction_schema_avoids_unsupported_constructs() -> None:
    """Ensure GEMINI_EXTRACTION_SCHEMA uses flat OpenAPI-subset nodes without defaults/minLength."""
    dumped = GEMINI_EXTRACTION_SCHEMA.model_dump(exclude_none=True)

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            assert "default" not in node
            assert "min_length" not in node
            assert "minLength" not in node
            assert "any_of" not in node
            assert "anyOf" not in node
            assert "$defs" not in node
            assert "$ref" not in node
            for value in node.values():
                _walk(value)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(dumped)
    props = dumped["properties"]
    assert set(props.keys()) == {"project_type", "decisions", "deliverables", "questions"}


def test_analyze_passes_simplified_schema_and_normalizes_quoted_api_key() -> None:
    """Analyzer strips surrounding quotes from GEMINI_API_KEY and sends GEMINI_EXTRACTION_SCHEMA."""
    analyzer = GeminiAnalyzer(
        api_key=' "AQ.FakeQuotedKey123456" ',
        model="gemini-3.6-flash",
        client=FakeGenAIClient(
            response_text=json.dumps(
                {
                    "project_type": "website",
                    "decisions": [],
                    "deliverables": [],
                    "questions": [],
                }
            )
        ),
    )
    assert analyzer.api_key == "AQ.FakeQuotedKey123456"

    fake_client = analyzer._get_client()
    analyzer.extract_analysis("Need a website.", "website")
    config_sent = fake_client.models.calls[0]["config"]
    assert config_sent.response_schema == GEMINI_EXTRACTION_SCHEMA


def test_analyze_handles_gemini_400_and_redacts_tokens_in_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """HTTP 400 from Gemini maps to HTTP 502 with safe detail and sanitized logging."""
    error_400 = genai_errors.APIError(
        code=400,
        response_json={
            "error": {
                "code": 400,
                "status": "INVALID_ARGUMENT",
                "message": "Invalid API key AQ.ShouldNeverAppearInLogs12345 passed.",
            }
        },
    )
    _override_analyzer(FakeGenAIClient(error=error_400))

    with caplog.at_level(logging.WARNING):
        with TestClient(app) as http_client:
            response = http_client.post(
                "/api/analyze",
                json={
                    "client_message": "Build a website for our dental clinic.",
                    "project_type": "website",
                },
            )

    assert response.status_code == 502
    assert "GEMINI_API_KEY" in response.json()["detail"]
    all_logs = "\n".join(record.getMessage() for record in caplog.records)
    assert "code=400" in all_logs
    assert "AQ.ShouldNeverAppearInLogs12345" not in all_logs
    assert "[REDACTED]" in all_logs

    schema_400 = genai_errors.APIError(
        code=400,
        response_json={
            "error": {
                "code": 400,
                "status": "INVALID_ARGUMENT",
                "message": "Invalid JSON payload received.",
            }
        },
    )
    _override_analyzer(FakeGenAIClient(error=schema_400))

    with TestClient(app) as http_client:
        res_schema = http_client.post(
            "/api/analyze",
            json={
                "client_message": "Build a website for our dental clinic.",
                "project_type": "website",
            },
        )

    assert res_schema.status_code == 502
    assert "HTTP 400" in res_schema.json()["detail"]
