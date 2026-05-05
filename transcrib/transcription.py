import base64
import subprocess
from pathlib import Path
from typing import Any

import httpx
from loguru import logger
from openai import APIStatusError
from tqdm import tqdm

from .config import OPENAI_DEFAULT_BASE_URL, OPENROUTER_CHUNK_THRESHOLD_MB, Settings, create_openai_client
from .media import audio_format, check_ffmpeg, cleanup_chunk_dir, split_audio_into_chunks
from .text_tools import human_size


class Transcriber:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = create_openai_client(settings) if settings.provider == "openai" else None

    def transcribe(self, file_path: Path) -> str | None:
        if self.settings.provider == "openrouter":
            return self._transcribe_openrouter(file_path)
        return self._transcribe_openai(file_path)

    def _transcribe_openai(self, file_path: Path) -> str | None:
        try:
            file_size = file_path.stat().st_size
            logger.info(
                f"Транскрибация OpenAI: {file_path.name} ({human_size(file_size)}), "
                f"модель: {self.settings.transcription_model}"
            )
            logger.debug(f"API base_url: {self.settings.openai_base_url}")

            with open(file_path, "rb") as audio_file:
                response = self.client.audio.transcriptions.create(
                    model=self.settings.transcription_model,
                    file=audio_file,
                    response_format="text",
                )

            text = _normalize_response(response).strip()
            logger.success(f"Транскрибация завершена: {file_path.name}, символов: {len(text)}")
            return text
        except APIStatusError as error:
            logger.error(f"Ошибка API: HTTP {error.status_code}")
            logger.debug(f"Тело ответа API: {error.response.text}")
            if "No number after minus sign in JSON" in str(error):
                logger.error(
                    "Похоже, multipart-аудио отправлено на endpoint, который ожидает JSON. "
                    f"Проверьте OPENAI_BASE_URL: для OpenAI нужен {OPENAI_DEFAULT_BASE_URL}."
                )
            return None
        except Exception:
            logger.exception(f"Не удалось транскрибировать файл: {file_path}")
            return None

    def _transcribe_openrouter(self, file_path: Path) -> str | None:
        threshold_bytes = OPENROUTER_CHUNK_THRESHOLD_MB * 1024 * 1024
        if file_path.stat().st_size <= threshold_bytes:
            return self._transcribe_openrouter_single(file_path)

        if not check_ffmpeg():
            return None

        chunks: list[Path] = []
        try:
            chunks = split_audio_into_chunks(file_path)
            if not chunks:
                logger.error("FFmpeg не создал аудио-чанки.")
                return None

            parts: list[str] = []
            for index, chunk in enumerate(tqdm(chunks, desc=f"Чанки {file_path.name}", unit="часть"), start=1):
                logger.info(f"Транскрибация чанка {index}/{len(chunks)}: {chunk.name} ({human_size(chunk.stat().st_size)})")
                text = self._transcribe_openrouter_single(chunk)
                if not text:
                    logger.error(f"Не удалось транскрибировать чанк {index}/{len(chunks)}")
                    return None
                parts.append(text)

            full_text = "\n\n".join(parts).strip()
            logger.success(f"Все чанки транскрибированы: {file_path.name}, символов: {len(full_text)}")
            return full_text
        except subprocess.CalledProcessError as error:
            logger.error("FFmpeg не смог нарезать аудио на чанки.")
            logger.debug(f"stderr FFmpeg: {error.stderr}")
            return None
        except Exception:
            logger.exception(f"Не удалось транскрибировать большой файл через OpenRouter: {file_path}")
            return None
        finally:
            cleanup_chunk_dir(chunks)

    def _transcribe_openrouter_single(self, file_path: Path) -> str | None:
        try:
            file_size = file_path.stat().st_size
            fmt = audio_format(file_path)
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


def _normalize_response(response: Any) -> str:
    if isinstance(response, str):
        return response

    text = getattr(response, "text", None)
    if isinstance(text, str):
        return text

    if isinstance(response, dict) and isinstance(response.get("text"), str):
        return response["text"]

    return str(response)
