---
description: Run and check tests
---

Run and analyze:
1. `pytest -v` - do all pass
2. `pytest --cov=product_namer --cov-report=term-missing` - coverage
3. If any fail - read traceback, suggest fix (but don't apply without confirmation)

Coverage target: >=80% for product_namer/.