import subprocess
import tempfile
from pathlib import Path
from shutil import which

from loguru import logger


VIDEO_EXT = [".mp4", ".mkv", ".avi", ".mov", ".flv", ".webm"]
AUDIO_EXT = [".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"]
ALL_EXT = VIDEO_EXT + AUDIO_EXT


def check_ffmpeg() -> bool:
    ffmpeg_path = which("ffmpeg")
    if not ffmpeg_path:
        logger.error("FFmpeg не найден. Установите FFmpeg и добавьте его в PATH.")
        return False

    logger.debug(f"FFmpeg найден: {ffmpeg_path}")
    return True


def extract_audio_from_video(video_path: Path) -> str | None:
    try:
        temp_audio = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        temp_audio.close()

        logger.info(f"Извлечение аудио: {video_path.name}")
        cmd = [
            "ffmpeg", "-i", str(video_path), "-vn", "-acodec", "pcm_s16le",
            "-ar", "16000", "-ac", "1", temp_audio.name, "-y"
        ]
        logger.debug(f"Команда FFmpeg: {' '.join(cmd)}")
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=True)
        logger.success(f"Аудио извлечено во временный файл: {temp_audio.name}")
        return temp_audio.name
    except subprocess.CalledProcessError as error:
        logger.error("FFmpeg не смог обработать видео.")
        logger.debug(f"stderr FFmpeg: {error.stderr}")
        return None
    except FileNotFoundError:
        logger.error("FFmpeg не найден. Установите FFmpeg и добавьте в PATH.")
        return None


def audio_format(file_path: Path) -> str:
    suffix = file_path.suffix.lower().lstrip(".")
    if suffix == "mp3":
        return "mp3"
    if suffix in {"m4a", "mp4"}:
        return "mp4"
    if suffix in {"wav", "webm", "flac", "ogg"}:
        return suffix
    if suffix == "aac":
        return "mp4"
    return "wav"
