import argparse
import sys
from pathlib import Path

from loguru import logger
from tqdm import tqdm

from transcrib.config import load_settings
from transcrib.logging_config import LOG_FILE, setup_logging
from transcrib.media import ALL_EXT, VIDEO_EXT, check_ffmpeg, extract_audio_from_video
from transcrib.text_tools import readable_text_path, save_text, split_into_paragraphs
from transcrib.transcription import Transcriber


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lite-транскрибация локального аудио/видео в текст через OpenRouter."
    )
    parser.add_argument(
        "path",
        help="Путь к аудио/видео файлу, папке с файлами или .txt файлу для разбиения на абзацы.",
    )
    parser.add_argument(
        "--formatted-suffix",
        default="_readable",
        help="Суффикс для форматированной копии .txt файла. По умолчанию: _readable.",
    )
    parser.add_argument(
        "--raw-only",
        action="store_true",
        help="Сохранить только сырой транскрипт без версии с абзацами.",
    )
    return parser.parse_args()


def process_text_file(text_path: Path, args: argparse.Namespace) -> bool:
    logger.info(f"Форматирование текстового файла: {text_path}")
    text = text_path.read_text(encoding="utf-8")
    save_text(readable_text_path(text_path, args.formatted_suffix), split_into_paragraphs(text))
    return True


def process_media_path(target_path: Path, args: argparse.Namespace, transcriber: Transcriber) -> bool:
    files_to_process = collect_media_files(target_path)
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
        if process_one_media_file(file_path, args, transcriber):
            success_count += 1
        else:
            fail_count += 1

    logger.info(f"Завершено. Успешно: {success_count}, ошибок: {fail_count}")
    return fail_count == 0


def collect_media_files(target_path: Path) -> list[Path]:
    if target_path.is_file():
        return [target_path] if target_path.suffix.lower() in ALL_EXT else []

    if not target_path.is_dir():
        logger.error(f"Папка или файл не существует: {target_path}")
        return []

    return sorted(f for f in target_path.iterdir() if f.suffix.lower() in ALL_EXT)


def process_one_media_file(file_path: Path, args: argparse.Namespace, transcriber: Transcriber) -> bool:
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

        save_text(file_path.with_name(f"{file_path.stem}_raw.txt"), text)
        if not args.raw_only:
            save_text(file_path.with_suffix(".txt"), split_into_paragraphs(text))

        logger.success(f"Готово: {file_path.name}")
        return True
    finally:
        if temp_audio_path and Path(temp_audio_path).exists():
            logger.debug(f"Удаление временного файла: {temp_audio_path}")
            Path(temp_audio_path).unlink()


def main() -> None:
    setup_logging()
    args = parse_args()
    target_path = Path(args.path)

    logger.info("Старт lite-транскрибации")
    logger.debug(f"Аргументы запуска: {sys.argv}")

    if not target_path.exists():
        logger.error(f"Папка или файл не существует: {target_path}")
        sys.exit(1)

    if target_path.is_file() and target_path.suffix.lower() == ".txt":
        ok = process_text_file(target_path, args)
        sys.exit(0 if ok else 1)

    settings = load_settings()
    transcriber = Transcriber(settings)
    ok = process_media_path(target_path, args, transcriber)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
