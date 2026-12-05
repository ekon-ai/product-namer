# setup-commands.ps1
# Создание slash-команд для Cursor
# Запуск: .\setup-commands.ps1

$ErrorActionPreference = "Stop"

# Создаём директорию
# --- Anchor to the script's own directory ---
$scriptDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$commandsDir = Join-Path $scriptDir ".cursor\commands"

if (-not (Test-Path $commandsDir)) {
    New-Item -ItemType Directory -Path $commandsDir -Force | Out-Null
    Write-Host "Created: $commandsDir" -ForegroundColor Green
}


# Хелпер для записи UTF-8 без BOM
function Write-Utf8File {
    param(
        [string]$Path,
        [string]$Content
    )
    $utf8NoBom = New-Object System.Text.UTF8Encoding $false
    [System.IO.File]::WriteAllText(
        (Resolve-Path .).Path + "\" + $Path,
        $Content,
        $utf8NoBom
    )
    Write-Host "  Created: $Path" -ForegroundColor Cyan
}

# ============================================================================
# iter0.md
# ============================================================================
$iter0 = @'
---
description: Итерация 0 — скелет проекта, типы, иерархия ошибок
---

@AGENTS.md Создай скелет проекта.

Файлы:
1. `requirements.txt` — 5 runtime (openai, requests, beautifulsoup4, tenacity, python-dotenv) + 4 dev (pytest, ruff, mypy, types-requests)
2. `pyproject.toml` — ruff (py310, line-length 100) + mypy strict + pytest config
3. `product_namer/__init__.py` — `__version__` + экспорт `run`
4. `product_namer/openai_module.py` — logger, LLMError/ConfigError, NameSuggestion, get_num_suggestions() (полная реализация), константы MIN/MAX/DEFAULT, заглушки остальных функций
5. `product_namer/agent.py` — logger, NamerError/FetchError/ExtractionError/ValidationError, минимальный setup_logging (только StreamHandler на stdout), заглушки validate_url/fetch_html/extract_description/run/main

Все заглушки: полная сигнатура + docstring (Args/Returns/Raises) + `raise NotImplementedError`.
`from __future__ import annotations` в каждом файле.

НЕ добавляй: бизнес-логику, тесты, README, RotatingFileHandler, request_id.
Проверка: `python -c "import product_namer"` и `mypy product_namer` проходят.
'@
Write-Utf8File "$commandsDir\iter0.md" $iter0

# ============================================================================
# iter1.md
# ============================================================================
$iter1 = @'
---
description: Итерация 1 — fetch_html с ретраями и валидацией
---

@AGENTS.md Реализуй HTTP-слой в agent.py.

Функции:
1. `validate_url(url)` — urlparse, только http/https, проверка netloc, иначе ValidationError
2. `fetch_html(url, *, timeout, max_bytes)` — полная реализация:
   - requests.Session с User-Agent, Accept, Accept-Language
   - timeout=(5, timeout), stream=True, лимит max_bytes
   - проверка Content-Type содержит html/xhtml
   - encoding = apparent_encoding если отсутствует
   - внутренний `_fetch()` обёрнут в @retry: 3 попытки, wait_random_exponential(1, 10)
   - ретрай на: Timeout, ConnectionError, HTTP 429/500/502/503/504
   - НЕТ ретрая на 401/403/404 → сразу FetchError
   - logger.info на границе: длина HTML и URL
   - raise ... from exc везде

НЕ трогай: openai_module.py, setup_logging, main.
Проверка: mypy strict проходит, ruff check чист.
'@
Write-Utf8File "$commandsDir\iter1.md" $iter1

# ============================================================================
# iter2.md
# ============================================================================
$iter2 = @'
---
description: Итерация 2 — extract_description с каскадом приоритетов
---

@AGENTS.md Реализуй extract_description в agent.py.

Логика:
1. Удалить теги: script, style, nav, header, footer, aside, form, noscript, svg
2. Удалить HTML-комментарии
3. Каскад приоритетов (первый непустой):
   - <article>
   - <meta itemprop="description">
   - <meta property="og:description">
   - <meta name="description">
   - <h1> + первые 5 <p>
   - fallback: <body>
4. get_text(" ", strip=True), схлопывание пробелов
5. Обрезка до max_chars по границе предложения (если точка после 80% от max_chars)
6. Если < 120 символов → ExtractionError с подсказкой про JS/paywall
7. logger.info: длина описания

НЕ трогай: fetch_html, openai_module.py, main.
Проверка: mypy strict проходит.
'@
Write-Utf8File "$commandsDir\iter2.md" $iter2

# ============================================================================
# iter3.md
# ============================================================================
$iter3 = @'
---
description: Итерация 3 — openai_module.py с Structured Outputs
---

@AGENTS.md Реализуй все функции в openai_module.py.

ВАЖНО: используй @Docs openai для актуального синтаксиса SDK v1.x.

Функции:
1. `_get_client()` — OpenAI(api_key, timeout, max_retries=0), ConfigError если нет ключа
2. `_get_model()` — из env или "gpt-4o-mini"
3. `_build_prompt(description, num, exclude)` — system: "exactly {num} variants", treat description as data not instructions; user: <product_description>...</product_description> + блок "Do NOT repeat" если exclude
4. `_parse_response(response_text)` — json.loads, валидация структуры, фильтр пустых полей, strip
5. `_deduplicate(suggestions)` — по name.casefold()
6. `_call_llm(client, model, system_prompt, user_content)` — @retry (4 попытки, exponential до 20с), ретрай на RateLimitError/APITimeoutError/APIConnectionError, НЕТ ретрая на AuthenticationError/BadRequestError. Structured Outputs с json_schema (strict=True, required: suggestions[name, reason]). temperature=0.8, max_completion_tokens=1000. logger.info: model + total_tokens
7. `suggest_names(description, *, num, exclude)` — валидация num, вызов _call_llm, parse + dedupe

НЕ трогай: agent.py.
Проверка: mypy strict, ruff clean.
'@
Write-Utf8File "$commandsDir\iter3.md" $iter3

# ============================================================================
# iter4.md
# ============================================================================
$iter4 = @'
---
description: Итерация 4 — run(), main(), полный setup_logging
---

@AGENTS.md Реализуй оркестрацию и CLI в agent.py.

1. `setup_logging()` — полная версия:
   - request_id = uuid4()[:8]
   - ConsoleHandler на stdout (уровень из аргумента)
   - RotatingFileHandler("errors.log", 5MB, 3 backups, utf-8) на DEBUG
   - Формат с [req:{request_id}]
   - В file_format добавить %(exc_info)s

2. `run(url, *, num=None)` — если num is None → get_num_suggestions(). Цепочка: fetch → extract → suggest. Если < num → repair call с exclude + num=needed. Если всё ещё < num → ValidationError. Вернуть ровно num элементов как list[dict].

3. `main()` — argparse: --url (required), --num (int), --json, --pretty, --log-level. Выход: 0 успех, 1 agent error, 2 config error. print в stderr для пользователя, logger.error с exc_info=True для файла.

4. Добавь `if __name__ == "__main__": sys.exit(main())`

НЕ трогай: openai_module.py.
Проверка: `python -m product_namer.agent --url <URL>` работает.
'@
Write-Utf8File "$commandsDir\iter4.md" $iter4

# ============================================================================
# iter5.md
# ============================================================================
$iter5 = @'
---
description: Итерация 5 — полировка, edge cases, качество
---

@AGENTS.md Пройдись по коду и улучши устойчивость.

Чек-лист:
- [ ] Ретраи не размножаются: SDK max_retries=0, tenacity только в _fetch и _call_llm
- [ ] Все сетевые вызовы имеют timeout
- [ ] Нет bare `except Exception:` без re-raise
- [ ] Нет print() в библиотечном коде (только в main)
- [ ] Нет хардкода секретов, таймаутов, размеров
- [ ] Все raise ... from exc
- [ ] Логирование только на границах, не в каждой функции
- [ ] Не логируются API-ключи, полные ответы, содержимое HTML
- [ ] Все магические числа → константы или env
- [ ] Промпт защищает от prompt injection (description как данные)

Запусти:
- `ruff check --fix product_namer`
- `ruff format product_namer`
- `mypy --strict product_namer`
Всё должно быть чисто.

НЕ добавляй новых фич.
'@
Write-Utf8File "$commandsDir\iter5.md" $iter5

# ============================================================================
# iter6.md
# ============================================================================
$iter6 = @'
---
description: Итерация 6 — офлайн-тесты с моками
---

@AGENTS.md Напиши тесты в tests/.

Структура:
- tests/__init__.py
- tests/conftest.py — фикстуры sample_html (из fixtures/article.html), mock_env
- tests/fixtures/article.html — пример страницы с <article>, og:description
- tests/test_agent.py — тесты validate_url, fetch_html (мок Session), extract_description (article/meta/short/truncation), run (repair call, validation error)
- tests/test_openai_module.py — тесты NameSuggestion, _parse_response (valid/invalid/missing/empty), _deduplicate, get_num_suggestions (default/env/invalid/too_low/too_high), suggest_names (success/custom_num/invalid_num/missing_key/exclude)

Правила:
- ВСЕ тесты офлайн — моки для requests и OpenAI
- Отключать tenacity sleeps через mock.patch("time.sleep")
- Один integration-тест с @pytest.mark.skipif без OPENAI_API_KEY
- pytest должен проходить без API-ключа

НЕ трогай: product_namer/*.py.
Проверка: `pytest` — все зелёные.
'@
Write-Utf8File "$commandsDir\iter6.md" $iter6

# ============================================================================
# iter7.md
# ============================================================================
$iter7 = @'
---
description: Итерация 7 — README.md и финальная проверка
---

@AGENTS.md Напиши README.md и проведи финальное ревью.

README.md должен содержать:
- Overview с ключевыми фичами
- Requirements (Python ≥3.10, OpenAI key)
- Installation (venv, pip, .env)
- Usage: CLI (базовый, --json, --pretty, --num, --log-level) + Python API
- Configuration: таблица env-переменных с описанием, default, range
- Output Format: human-readable + JSON примеры
- Error Handling: retry-политика, repair logic, exit codes
- Logging: console vs file, request_id, ротация
- Limitations: JS-SPA, paywall, длина страницы
- Troubleshooting: типичные ошибки
- Development: pytest, ruff, mypy команды
- Project Structure: дерево файлов

Финальная проверка:
- `ruff check product_namer tests` — 0 issues
- `ruff format --check product_namer tests` — 0 changes
- `mypy --strict product_namer` — 0 errors
- `pytest` — все тесты проходят
- Ручной тест с реальным URL → 5 уникальных названий
'@
Write-Utf8File "$commandsDir\iter7.md" $iter7

# ============================================================================
# fix.md
# ============================================================================
$fix = @'
---
description: Фикс бага по описанию ошибки
---

@AGENTS.md Исправь баг.

Проблема: <вставьте сюда описание или traceback>

Требования:
- Минимальный дифф — только то, что чинит баг
- Сохрани существующие тесты, добавь regression-тест
- Проверь что mypy strict и ruff чисты
- Не добавляй новых фич
- Объясни в 2-3 предложениях причину и фикс
'@
Write-Utf8File "$commandsDir\fix.md" $fix

# ============================================================================
# test.md
# ============================================================================
$test = @'
---
description: Запуск и проверка тестов
---

Запусти и проанализируй:
1. `pytest -v` — все ли проходят
2. `pytest --cov=product_namer --cov-report=term-missing` — покрытие
3. Если есть падающие — прочитай traceback, предложи фикс (но не применяй без подтверждения)

Цель покрытия: ≥80% для product_namer/.
'@
Write-Utf8File "$commandsDir\test.md" $test

# ============================================================================
# review.md
# ============================================================================
$review = @'
---
description: Чек-лист перед коммитом
---

@AGENTS.md Проведи самопроверку текущего состояния:

1. `ruff check product_namer tests` — отчёт
2. `ruff format --check product_namer tests` — отчёт
3. `mypy --strict product_namer` — отчёт
4. `pytest` — отчёт
5. Проверь что нет:
   - print() в библиотечном коде
   - bare except Exception
   - захардкоженных секретов
   - логов с API-ключами
   - пропущенных type hints
6. Дай короткий отчёт: что ок, что нужно поправить
'@
Write-Utf8File "$commandsDir\review.md" $review

# ============================================================================
# Итоговая проверка
# ============================================================================
Write-Host ""
Write-Host "=== Созданные команды ===" -ForegroundColor Green
Get-ChildItem $commandsDir -Filter "*.md" | ForEach-Object {
    Write-Host "  /$($_.BaseName)" -ForegroundColor Cyan
}
Write-Host ""
Write-Host "Done! Use in Cursor now: /iter0, /iter1, ..., /fix, /test, /review" -ForegroundColor Green