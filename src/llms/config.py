"""
Application configuration module.

This module loads environment variables and exposes a strongly-typed
configuration object used across the application. Configuration values
are loaded from the system environment or a `.env` file using python-dotenv.

The module also configures global logging behavior.
"""


import logging
import os
from dataclasses import dataclass

from dotenv import load_dotenv

# .env wins over stale shell exports (e.g. old MODEL_NAME left in terminal)
load_dotenv(override=True)


def _clean(value: str) -> str:
    """Strip whitespace and CR/LF from env values (Windows .env files)."""
    return value.strip()


@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration loaded from environment variables."""

    GROQ_API_KEY: str
    BRAVE_API_KEY: str
    BRAVE_API_URL: str
    MODEL_NAME: str
    TEMPERATURE: float
    REASONING_EFFORT: str
    STREAMING: bool
    POSTGRES_URL: str
    FAST_API: str
    SUPABASE_URL: str
    SUPABASE_KEY: str
    SUPABASE_JWT_SECRET: str
    SELF_URL: str
    FRONTEND_URL: str

    @staticmethod
    def load() -> "Settings":
        """Read env vars (with dev defaults) into a Settings instance."""
        groq_api_key = _clean(os.getenv("GROQ_API_KEY", ""))
        brave_api_key = _clean(os.getenv("BRAVE_API_KEY", ""))
        brave_api_url = _clean(
            os.getenv("BRAVE_API_URL", "https://api.search.brave.com/res/v1/web/search")
        )
        postgres_url = _clean(
            os.getenv("POSTGRES_URL", "postgresql://test:test@localhost:5432/test")
        )
        fast_api = _clean(os.getenv("FAST_API", "http://localhost:8000"))
        supabase_url = _clean(os.getenv("SUPABASE_URL", "")).rstrip("/")
        supabase_key = _clean(os.getenv("SUPABASE_KEY", ""))

        return Settings(
            GROQ_API_KEY=groq_api_key,
            BRAVE_API_KEY=brave_api_key,
            BRAVE_API_URL=brave_api_url,
            MODEL_NAME=_clean(os.getenv("MODEL_NAME", "openai/gpt-oss-120b")),
            TEMPERATURE=float(_clean(os.getenv("TEMPERATURE", "0.7"))),
            # "low" cuts ~25% LLM latency vs Groq default; "" = Groq default (medium)
            REASONING_EFFORT=_clean(os.getenv("REASONING_EFFORT", "low")),
            STREAMING=_clean(os.getenv("STREAMING", "true")).lower() == "true",
            POSTGRES_URL=postgres_url,
            FAST_API=fast_api,
            SUPABASE_URL=supabase_url,
            SUPABASE_KEY=supabase_key,
            SUPABASE_JWT_SECRET=_clean(os.getenv("SUPABASE_JWT_SECRET", "")),
            SELF_URL=_clean(os.getenv("SELF_URL", "http://localhost:8000")),
            FRONTEND_URL=_clean(os.getenv("FRONTEND_URL", "http://localhost:3000")),
        )


# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logging.getLogger("httpx").setLevel(logging.WARNING)

# Create a single settings instance
settings = Settings.load()
