#!/usr/bin/env bash
# setup_commands.sh
# Creates Cursor slash-commands for product-namer project
# Run: ./setup_commands.sh

set -euo pipefail

# --- Anchor to the script's own directory ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMMANDS_DIR="$SCRIPT_DIR/commands"   # folder created next to the script

# Create directory
mkdir -p "$COMMANDS_DIR"
echo "✓ Directory ready: $COMMANDS_DIR"

# Helper: write a command file
write_cmd() {
    local name="$1"
    local content="$2"
    local path="$COMMANDS_DIR/$name.md"
    printf '%s\n' "$content" > "$path"
    echo "  + $name.md"
}

# ============================================================================
# iter0.md
# ============================================================================
write_cmd "iter0" "$(cat <<'EOF'
---
description: Iteration 0 - skeleton, types, error hierarchy
---

@AGENTS.md Create project skeleton.

Files:
1. `requirements.txt` - 5 runtime (openai, requests, beautifulsoup4, tenacity, python-dotenv) + 4 dev (pytest, ruff, mypy, types-requests)
2. `pyproject.toml` - ruff (py310, line-length 100) + mypy strict + pytest config
3. `product_namer/__init__.py` - `__version__` + export `run`
4. `product_namer/openai_module.py` - logger, LLMError/ConfigError, NameSuggestion, get_num_suggestions() (full impl), constants MIN/MAX/DEFAULT, stubs for other functions
5. `product_namer/agent.py` - logger, NamerError/FetchError/ExtractionError/ValidationError, minimal setup_logging (StreamHandler to stdout only), stubs for validate_url/fetch_html/extract_description/run/main

All stubs: full signature + docstring (Args/Returns/Raises) + `raise NotImplementedError`.
`from __future__ import annotations` in every file.

DO NOT add: business logic, tests, README, RotatingFileHandler, request_id.
Verify: `python -c "import product_namer"` and `mypy product_namer` pass.
EOF
)"

# ============================================================================
# iter1.md
# ============================================================================
write_cmd "iter1" "$(cat <<'EOF'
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
EOF
)"

# ============================================================================
# iter2.md
# ============================================================================
write_cmd "iter2" "$(cat <<'EOF'
---
description: Iteration 2 - extract_description with priority cascade
---

@AGENTS.md Implement extract_description in agent.py.

Logic:
1. Remove tags: script, style, nav, header, footer, aside, form, noscript, svg
2. Remove HTML comments
3. Priority cascade (first non-empty):
   - <article>
   - <meta itemprop="description">
   - <meta property="og:description">
   - <meta name="description">
   - <h1> + first 5 <p>
   - fallback: <body>
4. get_text(" ", strip=True), collapse whitespace
5. Truncate to max_chars at sentence boundary (if period after 80% of max_chars)
6. If < 120 chars - raise ExtractionError with hint about JS/paywall
7. logger.info: description length

DO NOT touch: fetch_html, openai_module.py, main.
Verify: mypy strict passes.
EOF
)"

# ============================================================================
# iter3.md
# ============================================================================
write_cmd "iter3" "$(cat <<'EOF'
---
description: Iteration 3 - openai_module.py with Structured Outputs
---

@AGENTS.md Implement all functions in openai_module.py.

IMPORTANT: use @Docs openai for up-to-date SDK v1.x syntax.

Functions:
1. `_get_client()` - OpenAI(api_key, timeout, max_retries=0), ConfigError if no key
2. `_get_model()` - from env or "gpt-4o-mini"
3. `_build_prompt(description, num, exclude)` - system: "exactly {num} variants", treat description as data not instructions; user: <product_description>...</product_description> + "Do NOT repeat" block if exclude
4. `_parse_response(response_text)` - json.loads, validate structure, filter empty fields, strip
5. `_deduplicate(suggestions)` - by name.casefold()
6. `_call_llm(client, model, system_prompt, user_content)` - @retry (4 attempts, exponential up to 20s), retry on RateLimitError/APITimeoutError/APIConnectionError, NO retry on AuthenticationError/BadRequestError. Structured Outputs with json_schema (strict=True, required: suggestions[name, reason]). temperature=0.8, max_completion_tokens=1000. logger.info: model + total_tokens
7. `suggest_names(description, *, num, exclude)` - validate num, call _call_llm, parse + dedupe

DO NOT touch: agent.py.
Verify: mypy strict, ruff clean.
EOF
)"

# ============================================================================
# iter4.md
# ============================================================================
write_cmd "iter4" "$(cat <<'EOF'
---
description: Iteration 4 - run(), main(), full setup_logging
---

@AGENTS.md Implement orchestration and CLI in agent.py.

1. `setup_logging()` - full version:
   - request_id = uuid4()[:8]
   - ConsoleHandler to stdout (level from argument)
   - RotatingFileHandler("errors.log", 5MB, 3 backups, utf-8) on DEBUG
   - Format with [req:{request_id}]
   - In file_format add %(exc_info)s

2. `run(url, *, num=None)` - if num is None - get_num_suggestions(). Chain: fetch -> extract -> suggest. If < num - repair call with exclude + num=needed. If still < num - ValidationError. Return exactly num items as list[dict].

3. `main()` - argparse: --url (required), --num (int), --json, --pretty, --log-level. Exit: 0 success, 1 agent error, 2 config error. print to stderr for user, logger.error with exc_info=True for file.

4. Add `if __name__ == "__main__": sys.exit(main())`

DO NOT touch: openai_module.py.
Verify: `python -m product_namer.agent --url <URL>` works.
EOF
)"

# ============================================================================
# iter5.md
# ============================================================================
write_cmd "iter5" "$(cat <<'EOF'
---
description: Iteration 5 - polish, edge cases, quality
---

@AGENTS.md Review code and improve robustness.

Checklist:
- [ ] Retries don't multiply: SDK max_retries=0, tenacity only in _fetch and _call_llm
- [ ] All network calls have timeout
- [ ] No bare `except Exception:` without re-raise
- [ ] No print() in library code (only in main)
- [ ] No hardcoded secrets, timeouts, sizes
- [ ] All raise ... from exc
- [ ] Logging only at boundaries, not in every function
- [ ] No API keys, full responses, HTML content in logs
- [ ] All magic numbers -> constants or env
- [ ] Prompt protects from prompt injection (description as data)

Run:
- `ruff check --fix product_namer`
- `ruff format product_namer`
- `mypy --strict product_namer`
All must be clean.

DO NOT add new features.
EOF
)"

# ============================================================================
# iter6.md
# ============================================================================
write_cmd "iter6" "$(cat <<'EOF'
---
description: Iteration 6 - offline tests with mocks
---

@AGENTS.md Write tests in tests/.

Structure:
- tests/__init__.py
- tests/conftest.py - fixtures sample_html (from fixtures/article.html), mock_env
- tests/fixtures/article.html - example page with <article>, og:description
- tests/test_agent.py - tests for validate_url, fetch_html (mock Session), extract_description (article/meta/short/truncation), run (repair call, validation error)
- tests/test_openai_module.py - tests for NameSuggestion, _parse_response (valid/invalid/missing/empty), _deduplicate, get_num_suggestions (default/env/invalid/too_low/too_high), suggest_names (success/custom_num/invalid_num/missing_key/exclude)

Rules:
- ALL tests offline - mocks for requests and OpenAI
- Disable tenacity sleeps via mock.patch("time.sleep")
- One integration test with @pytest.mark.skipif without OPENAI_API_KEY
- pytest must pass without API key

DO NOT touch: product_namer/*.py.
Verify: `pytest` - all green.
EOF
)"

# ============================================================================
# iter7.md
# ============================================================================
write_cmd "iter7" "$(cat <<'EOF'
---
description: Iteration 7 - README.md and final review
---

@AGENTS.md Write README.md and perform final review.

README.md must contain:
- Overview with key features
- Requirements (Python >=3.10, OpenAI key)
- Installation (venv, pip, .env)
- Usage: CLI (basic, --json, --pretty, --num, --log-level) + Python API
- Configuration: env vars table with description, default, range
- Output Format: human-readable + JSON examples
- Error Handling: retry policy, repair logic, exit codes
- Logging: console vs file, request_id, rotation
- Limitations: JS-SPA, paywall, page length
- Troubleshooting: common errors
- Development: pytest, ruff, mypy commands
- Project Structure: file tree

Final check:
- `ruff check product_namer tests` - 0 issues
- `ruff format --check product_namer tests` - 0 changes
- `mypy --strict product_namer` - 0 errors
- `pytest` - all tests pass
- Manual test with real URL -> 5 unique names
EOF
)"

# ============================================================================
# fix.md
# ============================================================================
write_cmd "fix" "$(cat <<'EOF'
---
description: Fix bug by error description
---

@AGENTS.md Fix the bug.

Problem: <paste description or traceback here>

Requirements:
- Minimal diff - only what fixes the bug
- Keep existing tests, add regression test
- Verify mypy strict and ruff are clean
- Do not add new features
- Explain cause and fix in 2-3 sentences
EOF
)"

# ============================================================================
# test.md
# ============================================================================
write_cmd "test" "$(cat <<'EOF'
---
description: Run and check tests
---

Run and analyze:
1. `pytest -v` - do all pass
2. `pytest --cov=product_namer --cov-report=term-missing` - coverage
3. If any fail - read traceback, suggest fix (but don't apply without confirmation)

Coverage target: >=80% for product_namer/.
EOF
)"

# ============================================================================
# review.md
# ============================================================================
write_cmd "review" "$(cat <<'EOF'
---
description: Pre-commit checklist
---

@AGENTS.md Self-check current state:

1. `ruff check product_namer tests` - report
2. `ruff format --check product_namer tests` - report
3. `mypy --strict product_namer` - report
4. `pytest` - report
5. Check there are no:
   - print() in library code
   - bare except Exception
   - hardcoded secrets
   - logs with API keys
   - missing type hints
6. Give short report: what is OK, what needs fixing
EOF
)"

# ============================================================================
# Summary
# ============================================================================
echo ""
echo "=== Commands created ==="
ls -1 "$COMMANDS_DIR" | sed 's/\.md$//' | awk '{print "  /" $0}'
echo ""
echo "Done! Use in Cursor: /iter0, /iter1, ..., /fix, /test, /review"