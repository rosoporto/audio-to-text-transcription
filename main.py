import argparse
import os
import sys
from pathlib import Path

from loguru import logger
from tqdm import tqdm

from transcrib.config import DEFAULT_SUMMARY_MODEL, load_settings
from transcrib.logging_config import LOG_FILE, setup_logging
from transcrib.media import ALL_EXT, VIDEO_EXT, check_ffmpeg, extract_audio_from_video
from transcrib.summary import create_summary
from transcrib.text_tools import readable_text_path, save_text, split_into_paragraphs
from transcrib.transcription import Transcriber
from transcrib.youtube import download_youtube_audio


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Скачивает YouTube, транскрибирует аудио/видео, форматирует текст и делает саммари."
    )
    parser.add_argument(
        "path",
        nargs="?",
        help="Путь к папке с аудио/видео или к .txt файлу для локального форматирования.",
    )
    parser.add_argument(
        "--url",
        help="YouTube URL видео, плейлиста или канала. Аудио будет скачано через yt-dlp.",
    )
    parser.add_argument(
        "--download-dir",
        default=os.getenv("DOWNLOAD_DIR", "transcrib/material/youtube"),
        help="Папка для загрузок yt-dlp. По умолчанию: transcrib/material/youtube.",
    )
    parser.add_argument(
        "--audio-format",
        default=os.getenv("YTDLP_AUDIO_FORMAT", "mp3"),
        help="Формат аудио после yt-dlp. По умолчанию: mp3.",
    )
    parser.add_argument(
        "--sub-langs",
        default=os.getenv("YTDLP_SUB_LANGS", "ru,en"),
        help="Языки субтитров для yt-dlp через запятую. По умолчанию: ru,en.",
    )
    parser.add_argument(
        "--no-subs",
        action="store_true",
        help="Не скачивать субтитры и авто-субтитры через yt-dlp.",
    )
    parser.add_argument(
        "--skip-transcribe",
        action="store_true",
        help="Только скачать YouTube-аудио и метаданные, без транскрибации.",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Создать Markdown-саммари через OpenRouter рядом с транскриптом.",
    )
    parser.add_argument(
        "--summary-model",
        default=os.getenv("SUMMARY_MODEL", DEFAULT_SUMMARY_MODEL),
        help=f"Модель OpenRouter для саммари. По умолчанию: {DEFAULT_SUMMARY_MODEL}.",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Сохранять сырой транскрипт без локального разбиения на абзацы.",
    )
    parser.add_argument(
        "--formatted-suffix",
        default=os.getenv("FORMATTED_SUFFIX", "_readable"),
        help="Суффикс для форматированной копии .txt файла. По умолчанию: _readable.",
    )
    return parser.parse_args()


def process_text_file(text_path: Path, args: argparse.Namespace, settings) -> bool:
    logger.info(f"Форматирование текстового файла: {text_path}")
    text = text_path.read_text(encoding="utf-8")
    formatted_text = text if args.raw else split_into_paragraphs(text)
    save_text(readable_text_path(text_path, args.formatted_suffix), formatted_text)

    if not args.summary:
        return True

    summary = create_summary(formatted_text, settings, args.summary_model)
    if not summary:
        return False

    save_text(text_path.with_name(f"{text_path.stem}_summary.md"), summary)
    return True


def process_media_path(target_path: Path, args: argparse.Namespace, settings, transcriber: Transcriber) -> bool:
    if target_path.is_file():
        files_to_process = [target_path] if target_path.suffix.lower() in ALL_EXT else []
    else:
        if not target_path.is_dir():
            logger.error(f"Папка или файл не существует: {target_path}")
            return False
        files_to_process = sorted(f for f in target_path.iterdir() if f.suffix.lower() in ALL_EXT)

    if not files_to_process:
        logger.warning("Не найдено видео или аудио файлов.")
        return True

    if any(file_path.suffix.lower() in VIDEO_EXT for file_path in files_to_process) and not check_ffmpeg():
        return False

    logger.info(f"Найдено файлов: {len(files_to_process)}")
    logger.info(f"Подробный лог пишется в {Path(LOG_FILE).resolve()}")

    success_count = 0
    fail_count = 0

    for file_path in tqdm(files_to_process, desc="Обработка файлов", unit="файл"):
        if _process_one_media_file(file_path, args, settings, transcriber):
            success_count += 1
        else:
            fail_count += 1

    logger.info(f"Завершено. Успешно: {success_count}, ошибок: {fail_count}")
    return fail_count == 0


def _process_one_media_file(file_path: Path, args: argparse.Namespace, settings, transcriber: Transcriber) -> bool:
    logger.info(f"Обработка файла: {file_path.name}")
    temp_audio_path: str | None = None

    try:
        source_path = file_path
        if file_path.suffix.lower() in VIDEO_EXT:
            temp_audio_path = extract_audio_from_video(file_path)
            if not temp_audio_path:
                return False
            source_path = Path(temp_audio_path)

        text = transcriber.transcribe(source_path)
        if not text:
            logger.warning(f"Не удалось получить текст: {file_path.name}")
            return False

        output_text = text if args.raw else split_into_paragraphs(text)
        output_path = file_path.with_suffix(".txt")
        save_text(output_path, output_text)

        if args.summary:
            summary = create_summary(output_text, settings, args.summary_model)
            if summary:
                save_text(file_path.with_name(f"{file_path.stem}_summary.md"), summary)
            else:
                logger.warning(f"Не удалось создать саммари: {file_path.name}")
                return False

        logger.success(f"Готово: {file_path.name}")
        return True
    finally:
        if temp_audio_path and Path(temp_audio_path).exists():
            logger.debug(f"Удаление временного файла: {temp_audio_path}")
            Path(temp_audio_path).unlink()


def resolve_input(args: argparse.Namespace) -> Path | None:
    if args.url:
        downloaded_path = download_youtube_audio(
            url=args.url,
            output_dir=Path(args.download_dir),
            audio_format=args.audio_format,
            sub_langs=args.sub_langs,
            write_subs=not args.no_subs,
        )
        return downloaded_path

    if args.path:
        return Path(args.path)

    logger.error("Укажите путь к файлу/папке или YouTube URL через --url.")
    logger.info('Пример: uv run python main.py "./transcrib/material" --summary')
    logger.info('Пример: uv run python main.py --url "https://www.youtube.com/watch?v=..." --summary')
    return None


def main() -> None:
    setup_logging()
    args = parse_args()
    path_arg = Path(args.path) if args.path else None
    text_only = bool(path_arg and path_arg.is_file() and path_arg.suffix.lower() == ".txt" and not args.summary)
    settings_required = bool(args.summary or (args.url and not args.skip_transcribe) or (args.path and not text_only))
    settings = load_settings(require_api=settings_required)

    logger.info("Старт")
    logger.info(f"Провайдер транскрибации: {settings.provider}, модель: {settings.transcription_model}")
    logger.debug(f"Аргументы запуска: {sys.argv}")

    target_path = resolve_input(args)
    if args.url and args.skip_transcribe:
        sys.exit(0 if target_path else 1)

    if target_path is None:
        sys.exit(1)

    if target_path.is_file() and target_path.suffix.lower() == ".txt":
        ok = process_text_file(target_path, args, settings)
        sys.exit(0 if ok else 1)

    transcriber = Transcriber(settings)
    ok = process_media_path(target_path, args, settings, transcriber)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
