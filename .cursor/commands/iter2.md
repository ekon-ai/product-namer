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