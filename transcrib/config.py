import os
from dataclasses import dataclass

from dotenv import load_dotenv
from loguru import logger
from openai import OpenAI


DEFAULT_OPENAI_MODEL = "whisper-1"
DEFAULT_OPENROUTER_MODEL = "openai/whisper-large-v3-turbo"
DEFAULT_SUMMARY_MODEL = "openai/gpt-4.1-mini"
OPENAI_DEFAULT_BASE_URL = "https://api.openai.com/v1"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
SUMMARY_MAX_CHARS = 120_000
OPENROUTER_CHUNK_THRESHOLD_MB = 24
OPENROUTER_CHUNK_SECONDS = 600


@dataclass(frozen=True)
class Settings:
    provider: str
    transcription_model: str
    summary_model: str
    openai_api_key: str | None
    openrouter_api_key: str | None
    openai_base_url: str
    openrouter_base_url: str
    language: str | None


def load_settings(require_api: bool = True) -> Settings:
    load_dotenv()

    openai_api_key = os.getenv("OPENAI_API_KEY")
    openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
    provider = os.getenv("TRANSCRIPTION_PROVIDER", "auto").strip().lower()

    if provider == "auto":
        provider = "openai" if openai_api_key else "openrouter" if openrouter_api_key else ""

    if provider not in {"openai", "openrouter"} and require_api:
        logger.error("Не найден OPENAI_API_KEY или OPENROUTER_API_KEY в файле .env")
        raise SystemExit(1)

    if provider == "openai" and not openai_api_key and require_api:
        logger.error("Выбран TRANSCRIPTION_PROVIDER=openai, но OPENAI_API_KEY не найден в .env")
        raise SystemExit(1)

    if provider == "openrouter" and not openrouter_api_key and require_api:
        logger.error("Выбран TRANSCRIPTION_PROVIDER=openrouter, но OPENROUTER_API_KEY не найден в .env")
        raise SystemExit(1)

    if provider not in {"openai", "openrouter"}:
        provider = "openrouter"

    default_model = DEFAULT_OPENAI_MODEL if provider == "openai" else DEFAULT_OPENROUTER_MODEL
    return Settings(
        provider=provider,
        transcription_model=os.getenv("TRANSCRIPTION_MODEL", default_model),
        summary_model=os.getenv("SUMMARY_MODEL", DEFAULT_SUMMARY_MODEL),
        openai_api_key=openai_api_key,
        openrouter_api_key=openrouter_api_key,
        openai_base_url=os.getenv("OPENAI_BASE_URL", OPENAI_DEFAULT_BASE_URL),
        openrouter_base_url=os.getenv("OPENROUTER_BASE_URL", OPENROUTER_BASE_URL),
        language=os.getenv("TRANSCRIPTION_LANGUAGE"),
    )


def create_openai_client(settings: Settings) -> OpenAI:
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is required for OpenAI transcription")
    return OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)
