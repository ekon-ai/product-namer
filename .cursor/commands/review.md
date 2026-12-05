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