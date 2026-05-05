import os
from dataclasses import dataclass

from dotenv import load_dotenv
from loguru import logger


DEFAULT_OPENROUTER_MODEL = "openai/whisper-large-v3-turbo"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
LITE_MAX_FILE_MB = 24


@dataclass(frozen=True)
class Settings:
    transcription_model: str
    openrouter_api_key: str
    openrouter_base_url: str
    language: str | None


def load_settings() -> Settings:
    load_dotenv()

    openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
    if not openrouter_api_key:
        logger.error("Не найден OPENROUTER_API_KEY в файле .env")
        raise SystemExit(1)

    return Settings(
        transcription_model=os.getenv("TRANSCRIPTION_MODEL", DEFAULT_OPENROUTER_MODEL),
        openrouter_api_key=openrouter_api_key,
        openrouter_base_url=os.getenv("OPENROUTER_BASE_URL", OPENROUTER_BASE_URL),
        language=os.getenv("TRANSCRIPTION_LANGUAGE"),
    )
