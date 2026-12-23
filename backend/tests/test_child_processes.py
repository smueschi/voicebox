"""Children must be gone before the server ends; the watchdog must really start."""

import asyncio
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager

import numpy as np
import pytest
from fastapi import FastAPI

from backend.utils import child_processes as cp
from backend.utils import parent_watchdog as pw
from backend.utils import quality_check as qc

SLEEP = [sys.executable, "-c", "import time; time.sleep(60)"]


def _echo_worker(_model_dir, _audio, language):
    return language


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    monkeypatch.setattr(cp, "_stopping", False)
    monkeypatch.setattr(pw, "_watchdog_disabled", False)
    yield
    cp.stop_child_processes(final=False)


@pytest.fixture
def worker(monkeypatch):
    monkeypatch.setattr(qc, "_model_dir", "unused")
    monkeypatch.setattr(qc, "_worker_transcribe", _echo_worker)
    monkeypatch.setattr(qc, "_pool", None)
    yield
    if qc._idle_timer is not None:
        qc._idle_timer.cancel()


def _wait(condition, seconds=20.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.05)
    return False


def _pids():
    return list(qc._pool._processes.values())


def test_stop_ends_tracked_children_and_refuses_new_ones():
    child = subprocess.Popen(SLEEP)
    cp.track(child)
    cp.stop_child_processes()
    assert child.poll() is not None

    late = subprocess.Popen(SLEEP)
    with pytest.raises(RuntimeError):
        cp.track(late)
    assert late.wait(timeout=10) is not None


def test_whisper_worker_is_gone_after_stop(worker, caplog):
    audio = np.zeros(16, dtype=np.float32)
    assert qc.transcribe(audio, 16000, "de") == "de"
    # A second check binds the same worker again and must not warn.
    assert qc.transcribe(audio, 16000, "fr") == "fr"
    assert "Could not tie" not in caplog.text
    process = _pids()[0]
    assert process.is_alive()
    cp.stop_child_processes()
    assert not process.is_alive()
    with pytest.raises(RuntimeError):
        qc.transcribe(audio, 16000, "de")


def test_idle_worker_stops_and_comes_back(worker, monkeypatch):
    monkeypatch.setattr(qc, "IDLE_SECONDS", 0.3)
    audio = np.zeros(16, dtype=np.float32)
    qc.transcribe(audio, 16000, "de")
    process = _pids()[0]
    assert _wait(lambda: qc._pool is None and not process.is_alive())
    assert qc.transcribe(audio, 16000, "it") == "it"


def test_running_check_keeps_the_worker(worker, monkeypatch):
    monkeypatch.setattr(qc, "IDLE_SECONDS", 0.2)
    audio = np.zeros(16, dtype=np.float32)
    qc._check_started()
    try:
        qc.transcribe(audio, 16000, "de")
        time.sleep(0.6)
        qc._stop_idle_worker()
        assert qc._pool is not None
    finally:
        qc._check_finished()


def test_watchdog_starts_with_a_custom_lifespan(monkeypatch):
    calls = []
    monkeypatch.setattr(pw, "start_parent_watchdog", lambda pid, data_dir: calls.append((pid, data_dir)))

    @asynccontextmanager
    async def lifespan(_app):
        calls.append("app ready")
        yield

    app = FastAPI(lifespan=lifespan)
    pw.attach_parent_watchdog(app, 42, "data")

    async def run():
        async with app.router.lifespan_context(app):
            pass

    asyncio.run(run())
    assert calls == ["app ready", (42, "data")]


@pytest.mark.skipif(sys.platform != "win32", reason="exits through os._exit on Windows only")
@pytest.mark.parametrize("keep", [None, "flag", "sentinel"])
def test_watchdog_exit_and_keep_running(monkeypatch, tmp_path, keep):
    events = []
    exited = threading.Event()
    monkeypatch.setattr(pw, "stop_child_processes", lambda: events.append("children"))
    monkeypatch.setattr(pw.os, "_exit", lambda code: (events.append("exit"), exited.set()))
    parent = subprocess.Popen(SLEEP)
    pw.start_parent_watchdog(parent.pid, str(tmp_path))
    log = tmp_path / "logs" / "watchdog.log"
    assert _wait(lambda: log.exists() and "alive=True" in log.read_text())
    time.sleep(0.2)
    if keep == "flag":
        pw.disable_watchdog()
    elif keep == "sentinel":
        (tmp_path / ".keep-running").write_text("1")
    parent.kill()
    parent.wait()
    if keep:
        assert not exited.wait(5)
        assert events == []
    else:
        assert exited.wait(8)
        assert events == ["children", "exit"]
