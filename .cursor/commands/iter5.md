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