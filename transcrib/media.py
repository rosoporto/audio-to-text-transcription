import subprocess
import tempfile
from pathlib import Path
from shutil import which

from loguru import logger

from .config import OPENROUTER_CHUNK_SECONDS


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


def split_audio_into_chunks(audio_path: Path, chunk_seconds: int = OPENROUTER_CHUNK_SECONDS) -> list[Path]:
    temp_dir = Path(tempfile.mkdtemp(prefix="transcribe_chunks_"))
    output_pattern = temp_dir / "chunk_%03d.mp3"
    cmd = [
        "ffmpeg",
        "-i", str(audio_path),
        "-vn",
        "-acodec", "libmp3lame",
        "-b:a", "64k",
        "-ar", "16000",
        "-ac", "1",
        "-f", "segment",
        "-segment_time", str(chunk_seconds),
        "-reset_timestamps", "1",
        str(output_pattern),
        "-y",
    ]
    logger.info(f"Файл большой, режу на чанки по {chunk_seconds} секунд: {audio_path.name}")
    logger.debug(f"Команда FFmpeg для чанков: {' '.join(cmd)}")
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=True)
    chunks = sorted(temp_dir.glob("chunk_*.mp3"))
    logger.success(f"Создано чанков: {len(chunks)}")
    return chunks


def cleanup_chunk_dir(chunks: list[Path]) -> None:
    if not chunks:
        return

    chunk_dir = chunks[0].parent
    for chunk in chunks:
        try:
            chunk.unlink(missing_ok=True)
        except OSError:
            logger.debug(f"Не удалось удалить чанк: {chunk}")

    try:
        chunk_dir.rmdir()
        logger.debug(f"Удалена временная папка чанков: {chunk_dir}")
    except OSError:
        logger.debug(f"Не удалось удалить временную папку чанков: {chunk_dir}")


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
