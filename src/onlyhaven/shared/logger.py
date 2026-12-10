
import logging
import sys
from datetime import datetime
from logging import LogRecord
from pathlib import Path

LOG_DIR = Path("logs")
LOG_FILE = LOG_DIR / "app.log"

class CustomFormatter(logging.Formatter):
    RESET = "\033[0m"
    GREY = "\033[90m"
    BLUE = "\033[94m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BOLD_RED = "\033[1;91m"

    LEVEL_COLORS = {
        logging.DEBUG: GREY,
        logging.INFO: BLUE,
        logging.WARNING: YELLOW,
        logging.ERROR: RED,
        logging.CRITICAL: BOLD_RED,
    }

    def format(self, record: logging.LogRecord) -> str:
        color = self.LEVEL_COLORS.get(record.levelno, self.RESET)

        timestamp = datetime.fromtimestamp(
            record.created
        ).strftime("%Y-%m-%d %H:%M:%S")

        level = f"{color}{record.levelname:<8}{self.RESET}"
        name = record.name.upper()

        message = record.getMessage()

        if record.exc_info:
            message += "\n" + self.formatException(record.exc_info)

        seperator = f" {color}┃{self.RESET} "

        return (
            f"{self.GREY}{timestamp}{self.RESET}{seperator}"
            f"{level}{seperator}"
            f"{color}{name:<15}{self.RESET}{seperator}{message}"
        )

class FileFormatter(logging.Formatter):
    def __init__(self):
        super().__init__(
            fmt="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )

    def format(self, record: LogRecord) -> str:
        timestamp = datetime.fromtimestamp(
            record.created
        ).strftime("%Y-%m-%d %H:%M:%S")

        level = f"{record.levelname:<8}"
        name = record.name.upper()

        message = record.getMessage()

        if record.exc_info:
            message += "\n" + self.formatException(record.exc_info)

        seperator = f" ┃ "

        return (
            f"{timestamp}{seperator}"
            f"{level}{seperator}"
            f"{name:<10}{seperator}{message}"
        )

def configure_logger(debug: bool = False) -> logging.Logger:
    root_logger = logging.getLogger()
    root_logger.setLevel(
        logging.DEBUG if debug else logging.INFO
    )

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    # Console handler.
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(CustomFormatter())

    # File handler.
    file_handler = logging.FileHandler(
        LOG_FILE,
        mode="w",
        encoding="utf-8"
    )
    file_handler.setFormatter(FileFormatter())

    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("aiosqlite").setLevel(logging.WARNING)
    logging.getLogger("filelock").setLevel(logging.WARNING)
    logging.getLogger("PIL").setLevel(logging.WARNING)

    return root_logger