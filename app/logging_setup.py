import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path


def configure_logging():
    logger = logging.getLogger("modelagem")
    if logger.handlers:
        return logger
    directory = Path(os.getenv("MODELAGEM_LOG_DIR", Path(__file__).resolve().parent.parent / "logs"))
    directory.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(directory / "sistema.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger
