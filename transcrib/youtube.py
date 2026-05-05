from pathlib import Path

from loguru import logger

try:
    from yt_dlp import YoutubeDL
except ModuleNotFoundError:
    YoutubeDL = None


def download_youtube_audio(
    url: str,
    output_dir: Path,
    audio_format: str = "mp3",
    sub_langs: str = "ru,en",
    write_subs: bool = True,
) -> Path | None:
    if YoutubeDL is None:
        logger.error("Не установлен yt-dlp. Выполните: uv pip install yt-dlp")
        return None

    output_dir.mkdir(parents=True, exist_ok=True)
    output_template = str(output_dir / "%(upload_date>%Y-%m-%d)s_%(title).120B_%(id)s.%(ext)s")

    options = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "noplaylist": False,
        "ignoreerrors": False,
        "quiet": True,
        "no_warnings": False,
        "writeinfojson": True,
        "writethumbnail": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_format,
                "preferredquality": "128",
            }
        ],
        "progress_hooks": [_log_progress],
    }

    if write_subs:
        options.update(
            {
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": [lang.strip() for lang in sub_langs.split(",") if lang.strip()],
                "subtitlesformat": "vtt/best",
            }
        )

    logger.info(f"Скачивание YouTube: {url}")
    logger.info(f"Папка загрузки: {output_dir}")

    with YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)

    if not info:
        logger.error("yt-dlp не вернул информацию о загрузке.")
        return None

    entries = info.get("entries") if isinstance(info, dict) else None
    if entries:
        logger.success(f"Загружено элементов плейлиста: {len([item for item in entries if item])}")
        return output_dir

    prepared = ydl.prepare_filename(info)
    audio_path = Path(prepared).with_suffix(f".{audio_format}")
    if audio_path.exists():
        logger.success(f"YouTube-аудио сохранено: {audio_path}")
        return audio_path

    matches = sorted(output_dir.glob(f"*{info.get('id', '')}*.{audio_format}"))
    if matches:
        logger.success(f"YouTube-аудио сохранено: {matches[0]}")
        return matches[0]

    logger.warning("Не удалось точно определить путь к скачанному аудио; будет обработана папка загрузки.")
    return output_dir


def _log_progress(status: dict) -> None:
    if status.get("status") == "downloading":
        filename = Path(status.get("filename", "media")).name
        percent = status.get("_percent_str", "").strip()
        speed = status.get("_speed_str", "").strip()
        logger.debug(f"yt-dlp: {filename} {percent} {speed}")
    elif status.get("status") == "finished":
        logger.info(f"yt-dlp: скачивание завершено, постобработка: {Path(status.get('filename', '')).name}")
