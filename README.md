# Product Namer

AI-powered agent that generates creative product name suggestions from web page descriptions using OpenAI.

## Overview

Product Namer analyzes product pages and generates unique, memorable name suggestions with explanations. It extracts descriptions from URLs, sends them to OpenAI with structured prompts, and returns validated, deduplicated results.

**Key Features:**
- Fetches and parses HTML from any URL
- Extracts product descriptions using intelligent priority cascade
- Generates N unique name suggestions (configurable 1-20)
- Provides explanations for each name
- Robust error handling with automatic retries
- Structured logging with error tracking
- CLI interface with JSON output support
- Python API for integration

## Requirements

- **Python ≥ 3.10**
- **OpenAI API key** (get one at https://platform.openai.com/api-keys)
- Internet connection for HTTP requests and API calls

## Installation

### 1. Clone or Download

```bash
git clone <repository-url>
cd product_namer
```

### 2. Create Virtual Environment

```bash
# Linux/macOS
python -m venv .venv
source .venv/bin/activate

# Windows
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
# Copy example config
cp .env.example .env

# Edit .env and add your OpenAI API key
nano .env  # or use your preferred editor
```

**Required configuration:**
```env
OPENAI_API_KEY=sk-your-actual-key-here
```

**Optional configuration:**
```env
OPENAI_MODEL=gpt-4o-mini
NUM_SUGGESTIONS=5
LOG_LEVEL=INFO
HTTP_TIMEOUT=15
HTTP_MAX_BYTES=3145728
LLM_MAX_ATTEMPTS=4
LLM_TIMEOUT=60
```

## Usage

### Command Line Interface

**Basic usage:**
```bash
python -m product_namer.agent --url https://example.com/product
```

**Output:**
```
Product Name Suggestions (5 total):

1. HydroTrack Pro
   Emphasizes smart tracking capabilities with professional appeal

2. AquaSense
   Combines water (aqua) with intelligent sensing technology

3. SmartFlow
   Highlights the intelligent flow monitoring feature

4. HydrateIQ
   Suggests smart hydration management with IQ implying intelligence

5. PurePulse
   Evokes purity and the pulse of health monitoring
```

**JSON output:**
```bash
python -m product_namer.agent --url https://example.com/product --json
```

**Pretty JSON:**
```bash
python -m product_namer.agent --url https://example.com/product --json --pretty
```

**Custom number of suggestions:**
```bash
python -m product_namer.agent --url https://example.com/product --num 3
```

**Debug logging:**
```bash
python -m product_namer.agent --url https://example.com/product --log-level DEBUG
```

### CLI Options

| Option | Description |
|--------|-------------|
| `--url` | Product page URL (required) |
| `--num` | Number of suggestions (overrides NUM_SUGGESTIONS env var) |
| `--json` | Output as JSON |
| `--pretty` | Pretty-print JSON output |
| `--log-level` | Logging level: DEBUG, INFO, WARNING, ERROR (default: INFO) |

### Python API

```python
from product_namer import run

# Generate 5 suggestions (default)
result = run("https://example.com/product")

# Generate custom number
result = run("https://example.com/product", num=3)

# Result format
for item in result:
    print(f"{item['name']}: {item['reason']}")
```

**Example output:**
```python
[
    {
        "name": "HydroTrack Pro",
        "reason": "Emphasizes smart tracking capabilities with professional appeal"
    },
    {
        "name": "AquaSense",
        "reason": "Combines water (aqua) with intelligent sensing technology"
    }
]
```

## Configuration

### Environment Variables

All configuration is managed through `.env` file:OPENAI_BASE_URL=base-url

| Variable | Description | Default | Range |
|----------|-------------|---------|-------|
| `OPENAI_API_KEY` | OpenAI API key | **Required** | - |
| `OPENAI_BASE_URL` | OpenAI BASE URL | **Required** | - |
| `OPENAI_MODEL` | OpenAI model to use | `gpt-4o-mini` | - |
| `NUM_SUGGESTIONS` | Number of name suggestions | `5` | 1-20 |
| `LOG_LEVEL` | Console logging level | `INFO` | DEBUG/INFO/WARNING/ERROR |
| `HTTP_TIMEOUT` | HTTP request timeout (seconds) | `15` | - |
| `HTTP_MAX_BYTES` | Maximum HTML size (bytes) | `3145728` (3MB) | - |
| `LLM_MAX_ATTEMPTS` | Max LLM retry attempts | `4` | - |
| `LLM_TIMEOUT` | LLM request timeout (seconds) | `60` | - |

### Configuration Priority

1. CLI `--num` flag (highest priority)
2. `NUM_SUGGESTIONS` in `.env`
3. Default value (5)

## Output Format

### Human-Readable (Default)

```
Product Name Suggestions (5 total):

1. Name One
   Explanation of the name and its benefits

2. Name Two
   Explanation of the name and its benefits

...
```

### JSON Format

```json
[
  {
    "name": "HydroTrack Pro",
    "reason": "Emphasizes smart tracking capabilities with professional appeal"
  },
  {
    "name": "AquaSense",
    "reason": "Combines water (aqua) with intelligent sensing technology"
  }
]
```

## Error Handling

The agent implements comprehensive error handling with automatic retries:

### HTTP Retries
- **Retries on:** Timeouts, connection errors, HTTP 429/500/502/503/504
- **No retry on:** HTTP 401/403/404 (fails immediately)
- **Strategy:** Exponential backoff with jitter (max 3 attempts)

### LLM Retries
- **Retries on:** Rate limits, API timeouts, connection errors
- **No retry on:** Authentication errors, bad requests, permission denied
- **Strategy:** Exponential backoff with jitter (max 4 attempts)

### Repair Logic
If the LLM returns fewer than N unique suggestions:
1. Agent makes a repair call with `exclude` list of existing names
2. Requests only the missing count
3. Merges and deduplicates results
4. Raises `ValidationError` if still insufficient after repair

### Exit Codes
- `0` - Success
- `1` - Agent error (fetch, extraction, LLM, validation)
- `2` - Configuration error (missing API key, invalid settings)

## Logging

### Console Output
- Level: Configurable via `LOG_LEVEL` (default: INFO)
- Format: `timestamp [level] [req:request_id] module: message`
- Each run has a unique `request_id` for correlation

### Error Log File
- File: `errors.log` (created automatically)
- Level: DEBUG (always captures full details)
- Rotation: 5MB max, 3 backups
- Includes: Full tracebacks, all log levels

**Example log entry:**
```
2024-01-15 10:30:45 [ERROR] [req:a1b2c3d4] product_namer.agent: HTTP 404: Not Found
Traceback (most recent call last):
  File "agent.py", line 123, in fetch_html
    ...
```

## Limitations

### What Works Well
- Static HTML pages (articles, product pages, blog posts)
- Pages with proper meta tags (og:description, meta description)
- Pages with semantic HTML (article tags)
- Most e-commerce product pages
- News articles about products

### Known Limitations
- **JavaScript-rendered pages:** SPA frameworks (React, Vue, Angular) may not extract properly
- **Paywalled content:** Restricted pages will fail with appropriate error
- **Very long pages:** Truncated to 6000 characters (configurable)
- **Non-HTML content:** PDFs, images, etc. are rejected
- **Rate limiting:** OpenAI API rate limits may cause delays

### Troubleshooting

**"Extracted description too short"**
- Page likely requires JavaScript rendering
- Try a different URL with static content
- Check if page is paywalled

**"OPENAI_API_KEY not found"**
- Ensure `.env` file exists in project root
- Verify `OPENAI_API_KEY=sk-...` is set correctly
- Check file permissions

**"HTTP 403: Forbidden"**
- Site may be blocking automated requests
- Try a different URL
- Check robots.txt restrictions

**"Could not generate N unique suggestions"**
- LLM may be struggling with the description
- Try a different product page
- Reduce `NUM_SUGGESTIONS` temporarily

## Development

### Setup Development Environment

```bash
# Install with dev dependencies
pip install -r requirements.txt

# Verify installation
python -c "import product_namer; print(product_namer.__version__)"
```

### Running Tests

```bash
# Run all tests (offline, no API key needed)
pytest

# Verbose output
pytest -v -s

# Run specific test file
pytest tests/test_agent.py

# Run specific test
pytest tests/test_agent.py::test_run_repair_call

# Run integration test (requires OPENAI_API_KEY)
pytest -m integration
```

### Code Quality

```bash
# Linting
ruff check product_namer tests

# Auto-fix linting issues
ruff check --fix product_namer tests

# Formatting
ruff format product_namer tests

# Type checking
mypy --strict product_namer
```

### Project Structure

```
product_namer/
├── __init__.py              # Package init, exports run()
├── agent.py                 # HTTP, extraction, orchestration, CLI
├── openai_module.py         # LLM integration
├── requirements.txt         # Dependencies
├── .env.example            # Environment template
├── .gitignore              # Git ignore rules
├── pyproject.toml          # Tool configuration (ruff, mypy, pytest)
├── tests/
│   ├── __init__.py
│   ├── conftest.py         # Test fixtures
│   ├── test_agent.py       # Agent tests
│   ├── test_openai_module.py  # LLM tests
│   └── fixtures/
│       └── article.html    # Test HTML
└── README.md               # This file
```

### Adding New Features

**Important:** This project follows strict constraints:
- Only 2 source files: `agent.py` and `openai_module.py`
- Only 5 runtime dependencies allowed
- No async/await
- Full type hints required
- All tests must run offline

See `AGENTS.md` for detailed implementation guidelines.

## Architecture

### Data Flow

```
URL → fetch_html() → extract_description() → suggest_names() → validate → output
      ↓                 ↓                      ↓
   requests+tenacity   bs4                 openai+tenacity
   (HTTP layer)        (HTML parsing)      (LLM integration)
```

### Module Responsibilities

**agent.py:**
- HTTP fetching with retries
- HTML parsing and description extraction
- Orchestration and repair logic
- CLI interface
- Logging setup

**openai_module.py:**
- OpenAI client initialization
- Prompt construction
- Structured Outputs with JSON schema
- Response parsing and validation
- Deduplication

### Error Hierarchy

```
NamerError (base)
├── FetchError (HTTP issues)
├── ExtractionError (HTML parsing)
└── ValidationError (insufficient results)

LLMError (base)
└── ConfigError (missing/invalid config)
```

## Security

- **API keys:** Stored in `.env`, never logged or hardcoded
- **URL validation:** Only http/https schemes allowed
- **Response limits:** Max 3MB HTML to prevent memory issues
- **No sensitive data in logs:** API keys, full responses excluded
- **Prompt injection protection:** Description treated as data, not instructions

## Performance

- **Typical run time:** 5-15 seconds (depending on page size and API response)
- **Token usage:** ~500-1500 tokens per run (logged for monitoring)
- **Memory:** Minimal (HTML truncated to 6000 chars)

## Contributing

This is a reference implementation. For modifications:

1. Follow the constraints in `AGENTS.md`
2. Maintain 100% test coverage
3. Keep type hints complete (mypy strict)
4. Update documentation
5. Test with real URLs before committing

## License

MIT License - see LICENSE file for details

## Support

For issues:
1. Check the Troubleshooting section above
2. Review `errors.log` for detailed error information
3. Verify your `.env` configuration
4. Test with a simple, static HTML page first

## Acknowledgments

Built with:
- [OpenAI API](https://platform.openai.com/)
- [Requests](https://requests.readthedocs.io/)
- [BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/)
- [Tenacity](https://tenacity.readthedocs.io/)
- [python-dotenv](https://saurabh-kumar.com/python-dotenv/)
