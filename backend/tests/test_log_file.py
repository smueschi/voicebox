"""The server log is also kept in <data dir>/logs/voicebox.log."""
import logging

import pytest

from backend.utils import log_file


@pytest.fixture
def root_logger():
    root = logging.getLogger()
    before, level = list(root.handlers), root.level
    root.setLevel(logging.INFO)
    yield root
    root.setLevel(level)
    for handler in [h for h in root.handlers if h not in before]:
        root.removeHandler(handler)
        handler.close()


def test_messages_reach_the_file(tmp_path, root_logger):
    path = log_file.attach_log_file(tmp_path)
    logging.getLogger("voicebox.chunked-tts").warning("Quality check: heard %r", "zwölf Uhr")
    assert path == tmp_path / "logs" / "voicebox.log"
    assert "Quality check: heard 'zwölf Uhr'" in path.read_text(encoding="utf-8")


def test_file_size_is_limited(tmp_path, root_logger, monkeypatch):
    monkeypatch.setattr(log_file, "MAX_BYTES", 500)
    log_file.attach_log_file(tmp_path)
    for i in range(100):
        logging.getLogger("x").info("line %d", i)
    files = list((tmp_path / "logs").iterdir())
    assert len(files) == log_file.BACKUP_COUNT + 1
    assert all(f.stat().st_size <= 500 for f in files)


def test_unwritable_folder_does_not_stop_the_server(tmp_path, root_logger):
    (tmp_path / "logs").write_text("a file, not a folder")
    assert log_file.attach_log_file(tmp_path) is None
