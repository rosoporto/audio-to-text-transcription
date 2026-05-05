import httpx
from loguru import logger

from .config import SUMMARY_MAX_CHARS, Settings


def create_summary(text: str, settings: Settings, summary_model: str) -> str | None:
    if not settings.openrouter_api_key:
        logger.error("Для саммари через OpenRouter нужен OPENROUTER_API_KEY в .env")
        return None

    source_text = text.strip()
    if len(source_text) > SUMMARY_MAX_CHARS:
        logger.warning(f"Текст длиннее {SUMMARY_MAX_CHARS} символов, для саммари будет взято начало.")
        source_text = source_text[:SUMMARY_MAX_CHARS]

    payload = {
        "model": summary_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Ты редактор русскоязычных транскриптов. Делай точное, полезное саммари "
                    "без выдуманных фактов. Пиши структурированно в Markdown."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Сделай подробное саммари транскрипта. Нужны: короткое описание, "
                    "ключевые тезисы, пошаговый план/инструкция если она есть в видео, "
                    "важные предупреждения, список упомянутых инструментов и итог.\n\n"
                    f"Транскрипт:\n{source_text}"
                ),
            },
        ],
        "temperature": 0.2,
    }

    try:
        logger.info(f"Создание саммари OpenRouter, модель: {summary_model}")
        response = httpx.post(
            f"{settings.openrouter_base_url.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.openrouter_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=300,
        )
        logger.debug(f"OpenRouter summary HTTP status: {response.status_code}")
        response.raise_for_status()
        response_data = response.json()
        content = response_data["choices"][0]["message"]["content"].strip()
        logger.debug(f"OpenRouter summary usage: {response_data.get('usage')}")
        logger.success(f"Саммари создано, символов: {len(content)}")
        return content
    except httpx.HTTPStatusError as error:
        logger.error(f"Ошибка OpenRouter при создании саммари: HTTP {error.response.status_code}")
        logger.debug(f"Тело ответа OpenRouter: {error.response.text}")
        return None
    except Exception:
        logger.exception("Не удалось создать саммари")
        return None
