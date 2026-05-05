import os
import sys

from loguru import logger


LOG_FILE = "transcribe.log"


def setup_logging() -> None:
    logger.remove()
    logger.add(
        sys.stderr,
        level=os.getenv("LOG_LEVEL", "INFO"),
        colorize=True,
        format=(
            "<green>{time:HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{message}</cyan>"
        ),
    )
    logger.add(
        LOG_FILE,
        level="DEBUG",
        encoding="utf-8",
        rotation="5 MB",
        retention=5,
        backtrace=True,
        diagnose=True,
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}",
    )
