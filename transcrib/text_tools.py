import re
from pathlib import Path

from loguru import logger


def split_into_paragraphs(text: str, min_sentences: int = 3, max_chars: int = 900) -> str:
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return ""

    sentences = re.split(r"(?<=[.!?…])\s+", normalized)
    paragraphs: list[str] = []
    current: list[str] = []
    current_len = 0

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue

        sentence_len = len(sentence)
        if current and len(current) >= min_sentences and current_len + sentence_len > max_chars:
            paragraphs.append(" ".join(current))
            current = []
            current_len = 0

        current.append(sentence)
        current_len += sentence_len + 1

    if current:
        paragraphs.append(" ".join(current))

    return "\n\n".join(paragraphs)


def readable_text_path(text_path: Path, suffix: str) -> Path:
    return text_path.with_name(f"{text_path.stem}{suffix}{text_path.suffix}")


def save_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    logger.success(f"Сохранено: {path}")


def human_size(size_bytes: int) -> str:
    units = ("B", "KB", "MB", "GB")
    size = float(size_bytes)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size_bytes} B"
