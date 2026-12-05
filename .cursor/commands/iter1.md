---
description: Iteration 1 - fetch_html with retries and validation
---

@AGENTS.md Implement HTTP layer in agent.py.

Functions:
1. `validate_url(url)` - urlparse, only http/https, check netloc, else ValidationError
2. `fetch_html(url, *, timeout, max_bytes)` - full implementation:
   - requests.Session with User-Agent, Accept, Accept-Language
   - timeout=(5, timeout), stream=True, max_bytes limit
   - check Content-Type contains html/xhtml
   - encoding = apparent_encoding if missing
   - inner `_fetch()` wrapped in @retry: 3 attempts, wait_random_exponential(1, 10)
   - retry on: Timeout, ConnectionError, HTTP 429/500/502/503/504
   - NO retry on 401/403/404 - raise FetchError immediately
   - logger.info at boundary: HTML length and URL
   - raise ... from exc everywhere

DO NOT touch: openai_module.py, setup_logging, main.
Verify: mypy strict passes, ruff check clean.