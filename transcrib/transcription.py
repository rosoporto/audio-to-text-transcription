import base64
from pathlib import Path

import httpx
from loguru import logger

from .config import LITE_MAX_FILE_MB, Settings
from .media import audio_format
from .text_tools import human_size


class Transcriber:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def transcribe(self, file_path: Path) -> str | None:
        file_size = file_path.stat().st_size
        max_bytes = LITE_MAX_FILE_MB * 1024 * 1024
        if file_size > max_bytes:
            logger.error(
                f"Файл слишком большой для lite-версии: {human_size(file_size)}. "
                f"Лимит: {LITE_MAX_FILE_MB} MB. Обработка длинных файлов и чанки доступны в full-версии."
            )
            return None

        return self._transcribe_openrouter(file_path)

    def _transcribe_openrouter(self, file_path: Path) -> str | None:
        try:
            fmt = audio_format(file_path)
            file_size = file_path.stat().st_size
            logger.info(
                f"Транскрибация OpenRouter: {file_path.name} ({human_size(file_size)}), "
                f"модель: {self.settings.transcription_model}"
            )
            logger.debug(f"API base_url: {self.settings.openrouter_base_url}, audio format: {fmt}")

            payload = {
                "model": self.settings.transcription_model,
                "input_audio": {
                    "data": base64.b64encode(file_path.read_bytes()).decode("ascii"),
                    "format": fmt,
                },
            }
            if self.settings.language:
                payload["language"] = self.settings.language

            response = httpx.post(
                f"{self.settings.openrouter_base_url.rstrip('/')}/audio/transcriptions",
                headers={
                    "Authorization": f"Bearer {self.settings.openrouter_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=300,
            )
            logger.debug(f"OpenRouter HTTP status: {response.status_code}")
            response.raise_for_status()

            response_data = response.json()
            text = str(response_data.get("text", "")).strip()
            logger.debug(f"OpenRouter usage: {response_data.get('usage')}")

            if not text:
                logger.error(f"OpenRouter вернул ответ без поля text: {response_data}")
                return None

            logger.success(f"Транскрибация завершена: {file_path.name}, символов: {len(text)}")
            return text
        except httpx.HTTPStatusError as error:
            logger.error(f"Ошибка OpenRouter API: HTTP {error.response.status_code}")
            logger.debug(f"Тело ответа OpenRouter: {error.response.text}")
            return None
        except Exception:
            logger.exception(f"Не удалось транскрибировать файл через OpenRouter: {file_path}")
            return None
