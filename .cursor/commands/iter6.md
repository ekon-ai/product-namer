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