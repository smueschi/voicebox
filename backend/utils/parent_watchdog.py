"""
Ends the server when the desktop app that started it is gone.

Lives outside ``server.py`` because that file runs as ``__main__``: importing
``backend.server`` from a route would create a second copy with its own flag.
"""

import logging
import os
import signal
import sys
import threading
import time
from contextlib import asynccontextmanager

from .child_processes import stop_child_processes

_watchdog_disabled = False


def disable_watchdog():
    """Disable the parent watchdog so the server keeps running after parent exits."""
    global _watchdog_disabled
    _watchdog_disabled = True
    # Ignore SIGHUP so the server survives when the parent Tauri process exits.
    # On Unix, child processes receive SIGHUP when the parent's session leader
    # exits, which would kill the server even though we want it to persist.
    if sys.platform != "win32":
        signal.signal(signal.SIGHUP, signal.SIG_IGN)


def start_parent_watchdog(parent_pid, data_dir=None):
    """Monitor parent process and exit if it dies.

    This is the clean shutdown mechanism: instead of the Tauri app trying to
    forcefully kill the server (which spawns console windows on Windows),
    the server monitors its parent and shuts itself down gracefully.

    The Tauri app writes a .keep-running sentinel file to data_dir before
    exiting when "remain running after close" is enabled. This is a reliable
    fallback for the HTTP /watchdog/disable request, which can race with
    process exit on Windows.
    """
    # Set up a file logger so we can debug in production
    watchdog_logger = logging.getLogger("watchdog")
    if data_dir:
        try:
            log_dir = os.path.join(data_dir, "logs")
            os.makedirs(log_dir, exist_ok=True)
            fh = logging.FileHandler(os.path.join(log_dir, "watchdog.log"))
            fh.setFormatter(logging.Formatter('%(asctime)s - %(message)s'))
            watchdog_logger.addHandler(fh)
        except Exception:
            pass
    watchdog_logger.setLevel(logging.INFO)

    def _is_pid_alive(pid):
        """Check if a process with the given PID exists (cross-platform)."""
        try:
            if sys.platform == "win32":
                import ctypes
                kernel32 = ctypes.windll.kernel32
                PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
                handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
                if handle:
                    # Check if process has actually exited
                    STILL_ACTIVE = 259
                    exit_code = ctypes.c_ulong()
                    result = kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
                    kernel32.CloseHandle(handle)
                    if result and exit_code.value == STILL_ACTIVE:
                        return True
                    watchdog_logger.info(f"PID {pid}: exited with code {exit_code.value}")
                    return False
                # OpenProcess failed — check if it's an access error (process exists
                # but we can't open it) vs process not found
                error = ctypes.GetLastError()
                ACCESS_DENIED = 5
                if error == ACCESS_DENIED:
                    return True  # process exists, we just can't open it
                watchdog_logger.info(f"PID {pid}: OpenProcess failed, error={error}")
                return False
            else:
                os.kill(pid, 0)
                return True
        except (OSError, PermissionError):
            return False

    def _watch():
        watchdog_logger.info(f"Parent watchdog started, monitoring PID {parent_pid}, server PID {os.getpid()}")
        # Verify parent is alive before starting the loop
        alive = _is_pid_alive(parent_pid)
        watchdog_logger.info(f"Parent PID {parent_pid} initial check: alive={alive}")
        if not alive:
            watchdog_logger.warning(f"Parent PID {parent_pid} not found on first check — disabling watchdog")
            return
        # Clear any stale .keep-running sentinel from a previous session. The
        # sentinel is only removed by the watchdog when it's consumed during a
        # grace period; if the HTTP /watchdog/disable path wins the race on a
        # "keep running" exit, the sentinel is left on disk. Wipe it here so a
        # future session can't inherit that stale signal.
        if data_dir:
            stale = os.path.join(data_dir, ".keep-running")
            if os.path.exists(stale):
                try:
                    os.remove(stale)
                    watchdog_logger.info("Removed stale .keep-running sentinel from previous session")
                except OSError as e:
                    watchdog_logger.warning(f"Failed to remove stale sentinel: {e}")
        while True:
            if _watchdog_disabled:
                watchdog_logger.info("Watchdog disabled (keep server running), stopping monitor")
                return
            if not _is_pid_alive(parent_pid):
                # Parent is gone. Before shutting down, give the app a moment
                # to send /watchdog/disable — there is a race where the Tauri
                # RunEvent::Exit handler sends the disable request while we are
                # mid-iteration (already past the _watchdog_disabled check above).
                watchdog_logger.info(f"Parent process {parent_pid} gone, waiting for possible disable request...")
                time.sleep(1)
                if _watchdog_disabled:
                    watchdog_logger.info("Watchdog was disabled during grace period, keeping server alive")
                    return
                # Check for sentinel file written by Tauri before exit.
                # This catches the case where the HTTP disable request
                # didn't arrive before the parent process died (common
                # on Windows where process teardown is fast).
                sentinel = os.path.join(data_dir, ".keep-running") if data_dir else None
                if sentinel and os.path.exists(sentinel):
                    watchdog_logger.info("Found .keep-running sentinel file, keeping server alive")
                    try:
                        os.remove(sentinel)
                    except OSError:
                        pass
                    return
                watchdog_logger.info("Watchdog still enabled after grace period, shutting down server...")
                stop_child_processes()
                if sys.platform == "win32":
                    # sys.exit triggers SystemExit, allowing uvicorn to run
                    # shutdown handlers. os.kill(SIGTERM) on Windows calls
                    # TerminateProcess which hard-kills without cleanup.
                    os._exit(0)
                else:
                    os.kill(os.getpid(), signal.SIGTERM)
                return
            time.sleep(2)

    t = threading.Thread(target=_watch, daemon=True)
    t.start()


def attach_parent_watchdog(app, parent_pid, data_dir=None):
    """Start the watchdog once the app is ready.

    ``app.on_event("startup")`` is ignored for apps with their own lifespan,
    so the watchdog wraps that lifespan instead.
    """
    inner = app.router.lifespan_context

    @asynccontextmanager
    async def _lifespan(application):
        async with inner(application) as state:
            start_parent_watchdog(parent_pid, data_dir)
            yield state

    app.router.lifespan_context = _lifespan
