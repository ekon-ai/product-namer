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