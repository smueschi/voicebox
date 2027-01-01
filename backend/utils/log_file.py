"""
Keeps the server log in ``<data dir>/logs/voicebox.log``.

The desktop app reads the server's stderr through a pipe and does not store
it. This file shows why a generation failed or needed several attempts.
"""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_NAME = "voicebox.log"
MAX_BYTES = 2_000_000
BACKUP_COUNT = 2

logger = logging.getLogger(__name__)


def attach_log_file(data_dir: str | Path) -> Path | None:
    """Also write the root logger to a rotating file. Never raises; None when it failed."""
    path = Path(data_dir) / "logs" / LOG_NAME
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8")
    except OSError as e:
        logger.warning("No log file at %s: %s", path, e)
        return None
    handler.setFormatter(logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s"))
    logging.getLogger().addHandler(handler)
    return path
