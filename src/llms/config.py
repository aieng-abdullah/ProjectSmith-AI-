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
    TAVILY_API_KEY: str
    TAVILY_API_URL: str
    LLM_PROVIDER: str
    GEMINI_API_KEY: str
    GEMINI_MODEL: str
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
    LLM_TIMEOUT_S: int
    LLM_MAX_TOKENS: int
    USER_DAILY_TOKEN_BUDGET: int

    @staticmethod
    def _int_env(name: str, default: int) -> int:
        """Parse an int env var; invalid or missing falls back to default."""
        raw = _clean(os.getenv(name, ""))
        try:
            return int(raw) if raw else default
        except ValueError:
            logging.getLogger(__name__).warning(
                "Invalid %s=%r — using default %d", name, raw, default
            )
            return default

    @staticmethod
    def load() -> "Settings":
        """Read env vars (with dev defaults) into a Settings instance."""
        groq_api_key = _clean(os.getenv("GROQ_API_KEY", ""))
        tavily_api_key = _clean(os.getenv("TAVILY_API_KEY", ""))
        tavily_api_url = _clean(
            os.getenv("TAVILY_API_URL", "https://api.tavily.com/search")
        )
        # "groq" = prod default; "google" = Google AI Studio free tier (eval runs)
        llm_provider = _clean(os.getenv("LLM_PROVIDER", "groq")).lower()
        gemini_api_key = _clean(os.getenv("GEMINI_API_KEY", ""))
        gemini_model = _clean(os.getenv("GEMINI_MODEL", "gemini-3.5-flash"))
        postgres_url = _clean(
            os.getenv("POSTGRES_URL", "postgresql://test:test@localhost:5432/test")
        )
        fast_api = _clean(os.getenv("FAST_API", "http://localhost:8000"))
        supabase_url = _clean(os.getenv("SUPABASE_URL", "")).rstrip("/")
        supabase_key = _clean(os.getenv("SUPABASE_KEY", ""))

        return Settings(
            GROQ_API_KEY=groq_api_key,
            TAVILY_API_KEY=tavily_api_key,
            TAVILY_API_URL=tavily_api_url,
            LLM_PROVIDER=llm_provider,
            GEMINI_API_KEY=gemini_api_key,
            GEMINI_MODEL=gemini_model,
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
            # Loop/budget caps — kill runaway LLM calls and per-user burn
            LLM_TIMEOUT_S=Settings._int_env("LLM_TIMEOUT_S", 60),
            LLM_MAX_TOKENS=Settings._int_env("LLM_MAX_TOKENS", 8192),
            USER_DAILY_TOKEN_BUDGET=Settings._int_env(
                "USER_DAILY_TOKEN_BUDGET", 500_000
            ),
        )


# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logging.getLogger("httpx").setLevel(logging.WARNING)

# Create a single settings instance
settings = Settings.load()
