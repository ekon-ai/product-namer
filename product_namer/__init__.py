"""Product Namer: AI-powered agent that generates creative product name suggestions.

This package provides a CLI and Python API for generating product name suggestions
from web page descriptions using OpenAI.

Basic usage::

    from product_namer import run

    suggestions = run("https://example.com/product")
    for item in suggestions:
        print(f"{item['name']}: {item['reason']}")

CLI usage::

    python -m product_namer.agent --url https://example.com/product
"""

from __future__ import annotations

from product_namer.agent import (
    ExtractionError,
    FetchError,
    NamerError,
    ValidationError,
    run,
)
from product_namer.openai_module import (
    ConfigError,
    LLMError,
    NameSuggestion,
)

__version__: str = "1.0.0"

__all__: list[str] = [
    # Main entry point
    "run",
    # Exceptions
    "NamerError",
    "FetchError",
    "ExtractionError",
    "ValidationError",
    "LLMError",
    "ConfigError",
    # Data types
    "NameSuggestion",
    # Metadata
    "__version__",
]