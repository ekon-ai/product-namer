"""Pytest configuration and shared fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def sample_html() -> str:
    """Load sample HTML from fixtures directory."""
    fixture_path = Path(__file__).parent / "fixtures" / "article.html"
    return fixture_path.read_text(encoding="utf-8")


@pytest.fixture
def mock_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set up mock environment variables for testing."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-for-testing")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("NUM_SUGGESTIONS", "5")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("HTTP_TIMEOUT", "15")
    monkeypatch.setenv("LLM_TIMEOUT", "60")


@pytest.fixture
def mock_openai_response() -> str:
    """Mock OpenAI API response in JSON format."""
    import json

    return json.dumps(
        {
            "suggestions": [
                {"name": "AquaFlow", "reason": "Combines water with smooth movement"},
                {"name": "HydroTrack", "reason": "Emphasizes hydration monitoring"},
                {"name": "SmartSip", "reason": "Highlights intelligent drinking habits"},
                {"name": "PurePulse", "reason": "Evokes purity and health monitoring"},
                {"name": "VitalDrop", "reason": "Suggests essential hydration"},
            ]
        }
    )
