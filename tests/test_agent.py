"""Tests for agent module."""

from __future__ import annotations

import json
from unittest.mock import Mock, patch

import pytest
import requests

from product_namer.agent import (
    ExtractionError,
    FetchError,
    ValidationError,
    _build_parser,
    _clean_soup,
    _deduplicate_all,
    extract_description,
    fetch_html,
    main,
    run,
    setup_logging,
    validate_url,
)
from product_namer.openai_module import NameSuggestion


# ============================================================================
# URL validation tests
# ============================================================================


class TestValidateUrl:
    """Tests for validate_url function."""

    def test_valid_http_url(self) -> None:
        """Test valid HTTP URL."""
        url = "http://example.com"
        assert validate_url(url) == url

    def test_valid_https_url(self) -> None:
        """Test valid HTTPS URL."""
        url = "https://example.com/path?query=value"
        assert validate_url(url) == url

    def test_invalid_ftp_scheme(self) -> None:
        """Test FTP scheme is rejected."""
        with pytest.raises(ValidationError, match="Invalid URL scheme.*ftp"):
            validate_url("ftp://example.com")

    def test_invalid_file_scheme(self) -> None:
        """Test file scheme is rejected."""
        with pytest.raises(ValidationError, match="Invalid URL scheme.*file"):
            validate_url("file:///path/to/file")

    def test_missing_netloc(self) -> None:
        """Test URL without domain is rejected."""
        with pytest.raises(ValidationError, match="missing domain"):
            validate_url("https://")

    def test_empty_string(self) -> None:
        """Test empty string is rejected."""
        with pytest.raises(ValidationError, match="Invalid URL scheme"):
            validate_url("")


# ============================================================================
# HTTP fetch tests
# ============================================================================


class TestFetchHtml:
    """Tests for fetch_html function."""

    @patch("product_namer.agent._build_session")
    def test_successful_fetch(self, mock_build_session: Mock) -> None:
        """Test successful HTML fetch."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {"Content-Type": "text/html; charset=utf-8"}
        mock_response.content = b"<html><body>Test</body></html>"
        mock_response.text = "<html><body>Test</body></html>"
        mock_response.encoding = "utf-8"
        mock_response.raise_for_status = Mock()

        mock_session = Mock()
        mock_session.get.return_value = mock_response
        mock_build_session.return_value = mock_session

        html = fetch_html("https://example.com")
        assert html == "<html><body>Test</body></html>"
        mock_session.get.assert_called_once()

    @patch("product_namer.agent._build_session")
    def test_404_no_retry(self, mock_build_session: Mock) -> None:
        """Test 404 error raises FetchError without retries."""
        mock_response = Mock()
        mock_response.status_code = 404
        mock_response.reason = "Not Found"

        mock_session = Mock()
        mock_session.get.return_value = mock_response
        mock_build_session.return_value = mock_session

        with pytest.raises(FetchError, match="HTTP 404"):
            fetch_html("https://example.com/missing")

        # Should only be called once (no retries)
        assert mock_session.get.call_count == 1

    @patch("product_namer.agent._build_session")
    def test_invalid_content_type(self, mock_build_session: Mock) -> None:
        """Test non-HTML content type raises FetchError."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {"Content-Type": "application/pdf"}
        mock_response.content = b"PDF content"
        mock_response.raise_for_status = Mock()

        mock_session = Mock()
        mock_session.get.return_value = mock_response
        mock_build_session.return_value = mock_session

        with pytest.raises(FetchError, match="Invalid Content-Type"):
            fetch_html("https://example.com/document.pdf")

    @patch("product_namer.agent._build_session")
    def test_response_too_large(self, mock_build_session: Mock) -> None:
        """Test oversized response raises FetchError."""
        large_content = b"x" * (4 * 1024 * 1024)  # 4 MB
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {"Content-Type": "text/html"}
        mock_response.content = large_content
        mock_response.raise_for_status = Mock()

        mock_session = Mock()
        mock_session.get.return_value = mock_response
        mock_build_session.return_value = mock_session

        with pytest.raises(FetchError, match="Response too large"):
            fetch_html("https://example.com", max_bytes=3 * 1024 * 1024)

    @patch("product_namer.agent._build_session")
    @patch("time.sleep")  # Disable tenacity sleep
    def test_retry_on_timeout(self, mock_sleep: Mock, mock_build_session: Mock) -> None:
        """Test retry on timeout then success."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {"Content-Type": "text/html"}
        mock_response.content = b"<html>Success</html>"
        mock_response.text = "<html>Success</html>"
        mock_response.encoding = "utf-8"
        mock_response.raise_for_status = Mock()

        mock_session = Mock()
        # First call raises timeout, second succeeds
        mock_session.get.side_effect = [
            requests.Timeout(),
            mock_response,
        ]
        mock_build_session.return_value = mock_session

        html = fetch_html("https://example.com")
        assert html == "<html>Success</html>"
        assert mock_session.get.call_count == 2

    def test_invalid_url_scheme(self) -> None:
        """Test invalid URL scheme raises ValidationError."""
        with pytest.raises(ValidationError):
            fetch_html("ftp://example.com")


# ============================================================================
# HTML extraction tests
# ============================================================================


class TestExtractDescription:
    """Tests for extract_description function."""

    def test_extract_from_article(self, sample_html: str) -> None:
        """Test extraction from <article> tag."""
        description = extract_description(sample_html)
        assert len(description) >= 120
        assert "smart water bottle" in description.lower()

    def test_extract_from_meta_og(self) -> None:
        """Test extraction from og:description meta tag."""
        html = """
        <html>
        <head>
            <meta property="og:description" content="Amazing product description that is long enough to pass validation">
        </head>
        <body></body>
        </html>
        """
        description = extract_description(html)
        assert "Amazing product" in description

    def test_extract_from_meta_name(self) -> None:
        """Test extraction from name description meta tag."""
        html = """
        <html>
        <head>
            <meta name="description" content="Product description from meta name tag that meets minimum length requirements">
        </head>
        <body></body>
        </html>
        """
        description = extract_description(html)
        assert "meta name tag" in description

    def test_extract_from_h1_and_paragraphs(self) -> None:
        """Test extraction from h1 + paragraphs."""
        html = """
        <html>
        <body>
            <h1>Product Title</h1>
            <p>First paragraph with description.</p>
            <p>Second paragraph with more details.</p>
        </body>
        </html>
        """
        description = extract_description(html)
        assert "Product Title" in description
        assert "First paragraph" in description

    def test_clean_soup_removes_script(self) -> None:
        """Test that script tags are removed."""
        html = """
        <html>
        <body>
            <script>var x = 1;</script>
            <article>Product description without scripts that is long enough for validation</article>
        </body>
        </html>
        """
        description = extract_description(html)
        assert "var x = 1" not in description
        assert "Product description" in description

    def test_clean_soup_removes_style(self) -> None:
        """Test that style tags are removed."""
        html = """
        <html>
        <body>
            <style>.class { color: red; }</style>
            <article>Clean product description that meets the minimum character requirement</article>
        </body>
        </html>
        """
        description = extract_description(html)
        assert ".class" not in description

    def test_short_description_raises_error(self) -> None:
        """Test that short description raises ExtractionError."""
        html = "<html><body><p>Short</p></body></html>"
        with pytest.raises(ExtractionError, match="too short"):
            extract_description(html)

    def test_truncation_at_sentence_boundary(self) -> None:
        """Test truncation at sentence boundary."""
        long_text = "Sentence one. " * 500
        html = f"<html><body><article>{long_text}</article></body></html>"
        description = extract_description(html, max_chars=500)
        assert len(description) <= 500
        assert description.endswith(".")

    def test_whitespace_collapse(self) -> None:
        """Test that whitespace is collapsed."""
        html = """
        <html>
        <body>
            <article>
                Text    with     multiple    spaces
                and newlines
            </article>
        </body>
        </html>
        """
        description = extract_description(html)
        assert "  " not in description
        assert "\n" not in description


# ============================================================================
# Orchestration tests
# ============================================================================


class TestRun:
    """Tests for run function."""

    @patch("product_namer.agent.suggest_names")
    @patch("product_namer.agent.extract_description")
    @patch("product_namer.agent.fetch_html")
    def test_successful_run(
        self,
        mock_fetch: Mock,
        mock_extract: Mock,
        mock_suggest: Mock,
        mock_env: None,
    ) -> None:
        """Test successful full workflow."""
        mock_fetch.return_value = "<html><body>Test</body></html>"
        mock_extract.return_value = "A" * 200
        mock_suggest.return_value = [NameSuggestion(f"Name{i}", f"Reason{i}") for i in range(1, 6)]

        result = run("https://example.com")
        assert len(result) == 5
        assert all("name" in item and "reason" in item for item in result)

    @patch("product_namer.agent.suggest_names")
    @patch("product_namer.agent.extract_description")
    @patch("product_namer.agent.fetch_html")
    def test_repair_call(
        self,
        mock_fetch: Mock,
        mock_extract: Mock,
        mock_suggest: Mock,
        mock_env: None,
    ) -> None:
        """Test repair call when initial suggestions are insufficient."""
        mock_fetch.return_value = "<html><body>Test</body></html>"
        mock_extract.return_value = "A" * 200

        # First call returns 3, second returns 2 more
        mock_suggest.side_effect = [
            [NameSuggestion(f"Name{i}", f"Reason{i}") for i in range(1, 4)],
            [NameSuggestion(f"Name{i}", f"Reason{i}") for i in range(4, 6)],
        ]

        result = run("https://example.com", num=5)
        assert len(result) == 5
        assert mock_suggest.call_count == 2

    @patch("product_namer.agent.suggest_names")
    @patch("product_namer.agent.extract_description")
    @patch("product_namer.agent.fetch_html")
    def test_validation_error_on_insufficient(
        self,
        mock_fetch: Mock,
        mock_extract: Mock,
        mock_suggest: Mock,
        mock_env: None,
    ) -> None:
        """Test ValidationError when not enough suggestions generated."""
        mock_fetch.return_value = "<html><body>Test</body></html>"
        mock_extract.return_value = "A" * 200

        # Both calls return only 3 total
        mock_suggest.side_effect = [
            [NameSuggestion(f"Name{i}", f"Reason{i}") for i in range(1, 3)],
            [NameSuggestion("Name3", "Reason3")],
        ]

        with pytest.raises(ValidationError, match="Could not generate 5"):
            run("https://example.com", num=5)

    @patch("product_namer.agent.suggest_names")
    @patch("product_namer.agent.extract_description")
    @patch("product_namer.agent.fetch_html")
    def test_custom_num(
        self,
        mock_fetch: Mock,
        mock_extract: Mock,
        mock_suggest: Mock,
        mock_env: None,
    ) -> None:
        """Test run with custom num parameter."""
        mock_fetch.return_value = "<html><body>Test</body></html>"
        mock_extract.return_value = "A" * 200
        mock_suggest.return_value = [NameSuggestion(f"Name{i}", f"Reason{i}") for i in range(1, 4)]

        result = run("https://example.com", num=3)
        assert len(result) == 3


# ============================================================================
# Utility function tests
# ============================================================================


class TestUtilityFunctions:
    """Tests for utility functions."""

    def test_deduplicate_all(self) -> None:
        """Test deduplication of suggestions."""
        suggestions = [
            NameSuggestion("Name1", "Reason1"),
            NameSuggestion("name1", "Reason2"),  # duplicate (case-insensitive)
            NameSuggestion("NAME1", "Reason3"),  # duplicate
            NameSuggestion("Name2", "Reason4"),
        ]
        unique = _deduplicate_all(suggestions)
        assert len(unique) == 2
        assert unique[0].name == "Name1"
        assert unique[1].name == "Name2"

    def test_clean_soup(self) -> None:
        """Test soup cleaning removes non-content tags."""
        from bs4 import BeautifulSoup

        html = """
        <html>
        <body>
            <script>alert('x');</script>
            <style>.x{}</style>
            <nav>Nav</nav>
            <article>Content</article>
        </body>
        </html>
        """
        soup = BeautifulSoup(html, "html.parser")
        _clean_soup(soup)

        assert soup.find("script") is None
        assert soup.find("style") is None
        assert soup.find("nav") is None
        assert soup.find("article") is not None


# ============================================================================
# CLI tests
# ============================================================================


class TestCLI:
    """Tests for CLI interface."""

    def test_build_parser(self) -> None:
        """Test argument parser is built correctly."""
        parser = _build_parser()
        args = parser.parse_args(["--url", "https://example.com"])
        assert args.url == "https://example.com"
        assert args.num is None
        assert args.json is False
        assert args.pretty is False

    def test_build_parser_with_all_args(self) -> None:
        """Test parser with all arguments."""
        parser = _build_parser()
        args = parser.parse_args(
            ["--url", "https://example.com", "--num", "3", "--json", "--pretty"]
        )
        assert args.url == "https://example.com"
        assert args.num == 3
        assert args.json is True
        assert args.pretty is True

    @patch("product_namer.agent.run")
    @patch("product_namer.agent.setup_logging")
    def test_main_success(
        self, mock_logging: Mock, mock_run: Mock, capsys: pytest.CaptureFixture
    ) -> None:
        """Test main returns 0 on success."""
        mock_run.return_value = [
            {"name": "Name1", "reason": "Reason1"},
            {"name": "Name2", "reason": "Reason2"},
        ]

        exit_code = main(["--url", "https://example.com"])
        assert exit_code == 0

        captured = capsys.readouterr()
        assert "Name1" in captured.out
        assert "Name2" in captured.out

    @patch("product_namer.agent.run")
    @patch("product_namer.agent.setup_logging")
    def test_main_json_output(
        self, mock_logging: Mock, mock_run: Mock, capsys: pytest.CaptureFixture
    ) -> None:
        """Test main outputs JSON when --json flag is used."""
        mock_run.return_value = [{"name": "Name1", "reason": "Reason1"}]

        exit_code = main(["--url", "https://example.com", "--json"])
        assert exit_code == 0

        captured = capsys.readouterr()
        # Should be valid JSON
        data = json.loads(captured.out)
        assert len(data) == 1
        assert data[0]["name"] == "Name1"

    @patch("product_namer.agent.run")
    @patch("product_namer.agent.setup_logging")
    def test_main_config_error(self, mock_logging: Mock, mock_run: Mock) -> None:
        """Test main returns 2 on ConfigError."""
        from product_namer.openai_module import ConfigError

        mock_run.side_effect = ConfigError("Missing API key")

        exit_code = main(["--url", "https://example.com"])
        assert exit_code == 2

    @patch("product_namer.agent.run")
    @patch("product_namer.agent.setup_logging")
    def test_main_agent_error(self, mock_logging: Mock, mock_run: Mock) -> None:
        """Test main returns 1 on agent errors."""
        mock_run.side_effect = FetchError("HTTP 404")

        exit_code = main(["--url", "https://example.com"])
        assert exit_code == 1


# ============================================================================
# Logging tests
# ============================================================================


class TestLogging:
    """Tests for logging setup."""

    def test_setup_logging_creates_handlers(self) -> None:
        """Test that setup_logging creates console and file handlers."""
        import logging

        # Clear existing handlers
        root = logging.getLogger()
        root.handlers.clear()

        setup_logging("INFO")

        # Should have at least 2 handlers (console + file)
        assert len(root.handlers) >= 2

        # Clean up
        root.handlers.clear()
