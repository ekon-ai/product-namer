"""Main agent orchestration, HTTP fetching, HTML extraction, and CLI.

This module provides:
- HTTP fetching with retries and validation
- HTML description extraction with priority cascade
- Orchestration of the full naming workflow with repair logic
- CLI interface with JSON and human-readable output
- Structured logging with request correlation
"""

from __future__ import annotations

import argparse
import json
import logging
import logging.handlers
import sys
import uuid
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Comment
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_random_exponential,
)

from product_namer.openai_module import (
    ConfigError,
    LLMError,
    NameSuggestion,
    get_num_suggestions,
    suggest_names,
)

logger = logging.getLogger(__name__)

# ============================================================================
# Configuration constants
# ============================================================================

DEFAULT_HTTP_TIMEOUT: float = 15.0
DEFAULT_CONNECT_TIMEOUT: float = 5.0
DEFAULT_MAX_BYTES: int = 3 * 1024 * 1024  # 3 MB
DEFAULT_MAX_DESCRIPTION_CHARS: int = 6000
MIN_DESCRIPTION_CHARS: int = 120
HTTP_MAX_ATTEMPTS: int = 3
LOG_FILE_MAX_BYTES: int = 5 * 1024 * 1024  # 5 MB
LOG_FILE_BACKUP_COUNT: int = 3
LOG_FILE_NAME: str = "errors.log"

USER_AGENT: str = "ProductNamer/1.0 (compatible; bot)"
ACCEPT_HEADER: str = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
ACCEPT_LANGUAGE: str = "en-US,en;q=0.9,ru;q=0.8"

NON_CONTENT_TAGS: list[str] = [
    "script", "style", "nav", "header", "footer",
    "aside", "form", "noscript", "svg", "iframe",
]

RETRYABLE_HTTP_STATUSES: tuple[int, ...] = (429, 500, 502, 503, 504)
NON_RETRYABLE_HTTP_STATUSES: tuple[int, ...] = (401, 403, 404)

# ============================================================================
# Exception hierarchy
# ============================================================================


class NamerError(Exception):
    """Base exception for agent errors."""


class FetchError(NamerError):
    """Error fetching HTML from a URL."""


class ExtractionError(NamerError):
    """Error extracting description from HTML."""


class ValidationError(NamerError):
    """Validation error (invalid URL, insufficient results, etc.)."""


# ============================================================================
# Logging setup
# ============================================================================


def setup_logging(log_level: str = "INFO") -> None:
    """Configure logging with console and rotating file handlers.

    Args:
        log_level: Logging level for console output (DEBUG/INFO/WARNING/ERROR).
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)

    # Clear any existing handlers to avoid duplicate logs on repeated calls
    root_logger.handlers.clear()

    request_id = str(uuid.uuid4())[:8]

    # Console handler: user-facing, configurable level
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    console_format = logging.Formatter(
        fmt=f"%(asctime)s [%(levelname)s] [req:{request_id}] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console_handler.setFormatter(console_format)
    root_logger.addHandler(console_handler)

    # File handler: developer-facing, always DEBUG, with tracebacks
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_FILE_NAME,
        maxBytes=LOG_FILE_MAX_BYTES,
        backupCount=LOG_FILE_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_format = logging.Formatter(
        fmt=(
            f"%(asctime)s [%(levelname)s] [req:{request_id}] "
            f"%(name)s: %(message)s\n%(exc_info)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(file_format)
    root_logger.addHandler(file_handler)

    logger.debug("Logging initialized: request_id=%s, level=%s", request_id, log_level)


# ============================================================================
# URL validation
# ============================================================================


def validate_url(url: str) -> str:
    """Validate and normalize URL.

    Args:
        url: URL to validate.

    Returns:
        The validated URL (unchanged).

    Raises:
        ValidationError: If URL scheme is not http/https or netloc is missing.
    """
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        raise ValidationError(
            f"Invalid URL scheme: {parsed.scheme!r}. Only http/https allowed."
        )

    if not parsed.netloc:
        raise ValidationError(f"Invalid URL: missing domain. Got: {url!r}")

    return url


# ============================================================================
# HTTP fetching
# ============================================================================


def _build_session() -> requests.Session:
    """Create a requests Session with standard headers."""
    session = requests.Session()
    session.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": ACCEPT_HEADER,
        "Accept-Language": ACCEPT_LANGUAGE,
    })
    return session


def fetch_html(
    url: str,
    *,
    timeout: float = DEFAULT_HTTP_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> str:
    """Fetch HTML content from URL with retries on transient errors.

    Args:
        url: Target URL (must be http or https).
        timeout: Read timeout in seconds.
        max_bytes: Maximum allowed response size.

    Returns:
        HTML content as string.

    Raises:
        FetchError: If the fetch fails (after retries for transient errors).
        ValidationError: If the URL is invalid.
    """
    url = validate_url(url)
    session = _build_session()

    @retry(
        retry=retry_if_exception_type(
            (requests.Timeout, requests.ConnectionError)
        ),
        wait=wait_random_exponential(multiplier=1, max=10),
        stop=stop_after_attempt(HTTP_MAX_ATTEMPTS),
        reraise=True,
    )
    def _fetch() -> requests.Response:
        try:
            response = session.get(
                url,
                timeout=(DEFAULT_CONNECT_TIMEOUT, timeout),
                stream=True,
            )

            if response.status_code in NON_RETRYABLE_HTTP_STATUSES:
                raise FetchError(
                    f"HTTP {response.status_code}: {response.reason}"
                )

            response.raise_for_status()

            content_type = response.headers.get("Content-Type", "")
            if "html" not in content_type.lower() and "xhtml" not in content_type.lower():
                raise FetchError(
                    f"Invalid Content-Type: {content_type!r}. Expected HTML."
                )

            content = response.content
            if len(content) > max_bytes:
                raise FetchError(
                    f"Response too large: {len(content)} bytes (max {max_bytes})"
                )

            if not response.encoding:
                response.encoding = response.apparent_encoding

            return response

        except requests.HTTPError as e:
            if (
                e.response is not None
                and e.response.status_code in RETRYABLE_HTTP_STATUSES
            ):
                logger.warning(
                    "Retryable HTTP %s, will retry", e.response.status_code
                )
                raise
            raise FetchError(f"HTTP error: {e}") from e
        except (requests.Timeout, requests.ConnectionError):
            raise
        except requests.RequestException as e:
            raise FetchError(f"Request failed: {e}") from e

    try:
        response = _fetch()
        html = response.text
        logger.info("Fetched HTML: %d bytes from %s", len(html), url)
        return html
    except FetchError:
        raise
    except Exception as e:
        raise FetchError(f"Unexpected fetch error: {e}") from e


# ============================================================================
# HTML extraction
# ============================================================================


def _clean_soup(soup: BeautifulSoup) -> None:
    """Remove non-content tags and comments from soup in-place."""
    for tag in soup.find_all(NON_CONTENT_TAGS):
        tag.decompose()

    for comment in soup.find_all(string=lambda t: isinstance(t, Comment)):
        comment.extract()


def _try_extract_from_article(soup: BeautifulSoup) -> str:
    """Try to extract text from <article> tag."""
    article = soup.find("article")
    if article:
        return article.get_text(" ", strip=True)
    return ""


def _try_extract_from_meta(soup: BeautifulSoup) -> str:
    """Try to extract text from meta description tags (in priority order)."""
    selectors: list[tuple[str, dict[str, Any]]] = [
        ("meta", {"itemprop": "description"}),
        ("meta", {"property": "og:description"}),
        ("meta", {"name": "description"}),
        ("meta", {"property": "twitter:description"}),
    ]

    for tag_name, attrs in selectors:
        tag = soup.find(tag_name, attrs=attrs)
        if tag is not None:
            content = tag.get("content")
            if isinstance(content, str) and content.strip():
                return content.strip()
    return ""


def _try_extract_from_headings_and_paragraphs(soup: BeautifulSoup) -> str:
    """Try to extract text from h1 + first 5 paragraphs."""
    h1 = soup.find("h1")
    paragraphs = soup.find_all("p")

    if h1 or paragraphs:
        parts: list[str] = []
        if h1 is not None:
            h1_text = h1.get_text(strip=True)
            if h1_text:
                parts.append(h1_text)
        for p in paragraphs[:5]:
            p_text = p.get_text(strip=True)
            if p_text:
                parts.append(p_text)
        return " ".join(parts)
    return ""


def _try_extract_from_body(soup: BeautifulSoup) -> str:
    """Fallback: extract text from <body>."""
    body = soup.find("body")
    if body:
        return body.get_text(" ", strip=True)
    return ""


def extract_description(
    html: str,
    *,
    max_chars: int = DEFAULT_MAX_DESCRIPTION_CHARS,
) -> str:
    """Extract product description from HTML using priority cascade.

    Priority order:
    1. <article> tag
    2. Meta description tags (itemprop, og, name, twitter)
    3. <h1> + first 5 <p> tags
    4. <body> fallback

    Args:
        html: HTML content.
        max_chars: Maximum description length.

    Returns:
        Extracted description text, truncated at sentence boundary.

    Raises:
        ExtractionError: If extracted description is too short (< MIN_DESCRIPTION_CHARS).
    """
    soup = BeautifulSoup(html, "html.parser")
    _clean_soup(soup)

    description = (
        _try_extract_from_article(soup)
        or _try_extract_from_meta(soup)
        or _try_extract_from_headings_and_paragraphs(soup)
        or _try_extract_from_body(soup)
    )

    # Collapse whitespace
    description = " ".join(description.split())

    # Truncate at sentence boundary
    if len(description) > max_chars:
        truncated = description[:max_chars]
        last_period = truncated.rfind(".")
        if last_period > int(max_chars * 0.8):
            description = truncated[: last_period + 1]
        else:
            description = truncated

    if len(description) < MIN_DESCRIPTION_CHARS:
        raise ExtractionError(
            f"Extracted description too short ({len(description)} chars, "
            f"min {MIN_DESCRIPTION_CHARS}). "
            "Page may require JavaScript rendering or be behind a paywall."
        )

    logger.info("Extracted description: %d characters", len(description))
    return description


# ============================================================================
# Orchestration
# ============================================================================


def _deduplicate_all(suggestions: list[NameSuggestion]) -> list[NameSuggestion]:
    """Remove all duplicates from list (case-insensitive)."""
    seen: set[str] = set()
    unique: list[NameSuggestion] = []

    for s in suggestions:
        key = s.name.casefold()
        if key not in seen:
            seen.add(key)
            unique.append(s)

    return unique


def run(url: str, *, num: int | None = None) -> list[dict[str, str]]:
    """Main agent workflow: fetch, extract, generate names.

    Args:
        url: Product page URL.
        num: Number of suggestions to generate. If None, reads from
            NUM_SUGGESTIONS environment variable.

    Returns:
        List of exactly `num` name suggestions as dictionaries
        with 'name' and 'reason' keys.

    Raises:
        NamerError: If workflow fails (FetchError, ExtractionError, etc.).
        ConfigError: If num is invalid.
        ValidationError: If fewer than `num` unique suggestions can be generated.
    """
    if num is None:
        num = get_num_suggestions()

    logger.info(
        "Starting agent workflow: url=%s, target=%d suggestions",
        url,
        num,
    )

    html = fetch_html(url)
    description = extract_description(html)

    suggestions = suggest_names(description, num=num)

    # Repair call if insufficient unique suggestions
    if len(suggestions) < num:
        logger.warning(
            "Got %d suggestions, need %d. Attempting repair call",
            len(suggestions),
            num,
        )
        exclude = [s.name for s in suggestions]
        needed = num - len(suggestions)
        additional = suggest_names(description, num=needed, exclude=exclude)
        suggestions.extend(additional)
        suggestions = _deduplicate_all(suggestions)

    if len(suggestions) < num:
        raise ValidationError(
            f"Could not generate {num} unique suggestions. "
            f"Got {len(suggestions)}."
        )

    suggestions = suggestions[:num]

    result = [s.to_dict() for s in suggestions]
    logger.info("Workflow completed: %d suggestions generated", len(result))

    return result


# ============================================================================
# CLI
# ============================================================================


def _build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="product-namer",
        description="Generate product name suggestions from a URL",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  product-namer --url https://example.com/product\n"
            "  product-namer --url https://example.com/product --num 3 --json --pretty\n"
        ),
    )
    parser.add_argument(
        "--url",
        required=True,
        help="Product page URL (http or https)",
    )
    parser.add_argument(
        "--num",
        type=int,
        default=None,
        help="Number of suggestions (overrides NUM_SUGGESTIONS env var)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output (implies --json)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Console logging level (default: INFO)",
    )
    return parser


def _print_human_readable(result: list[dict[str, str]]) -> None:
    """Print results in human-readable format."""
    sys.stdout.write(f"\nProduct Name Suggestions ({len(result)} total):\n\n")
    for i, item in enumerate(result, 1):
        sys.stdout.write(f"{i}. {item['name']}\n")
        sys.stdout.write(f"   {item['reason']}\n\n")


def _print_json(result: list[dict[str, str]], pretty: bool) -> None:
    """Print results as JSON."""
    indent = 2 if pretty else None
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=indent))
    sys.stdout.write("\n")


def main(argv: list[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Command-line arguments (defaults to sys.argv[1:]).

    Returns:
        Exit code: 0 for success, 1 for agent errors, 2 for config errors.
    """
    parser = _build_parser()
    args = parser.parse_args(argv)

    setup_logging(args.log_level)

    # --pretty implies --json
    output_json = args.json or args.pretty

    try:
        result = run(args.url, num=args.num)

        if output_json:
            _print_json(result, args.pretty)
        else:
            _print_human_readable(result)

        return 0

    except ConfigError as e:
        logger.error("Configuration error: %s", e)
        sys.stderr.write(f"Configuration error: {e}\n")
        return 2

    except (FetchError, ExtractionError, LLMError, ValidationError) as e:
        logger.error("Agent error: %s", e, exc_info=True)
        sys.stderr.write(f"Error: {e}\n")
        return 1

    except Exception as e:
        logger.exception("Unexpected error")
        sys.stderr.write(f"Unexpected error: {e}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())