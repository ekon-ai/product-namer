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