"""
Child processes of the server: the Whisper worker and qwentts.cpp's tts-server.

The onefile build unpacks itself to ``%TEMP%\\_MEI…`` and deletes that folder
when the server ends. A child that is still running at that moment keeps its
DLLs locked, and PyInstaller shows "Failed to remove temporary directory".
Windows ends the server with TerminateProcess, so neither atexit nor the
lifespan runs: ``stop_child_processes`` has to be called before that.
"""

import logging
import multiprocessing
import subprocess
import sys
import threading
import time

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_children: list[subprocess.Popen] = []
_stopping = False
_kill_on_close_job = None


def refuse_if_stopping() -> None:
    """A running generation must not start a new child while the server ends."""
    if _stopping:
        raise RuntimeError("The server is shutting down.")


def track(proc: subprocess.Popen) -> None:
    """Remember a child so that it ends with the server, also after a crash."""
    bind_to_this_process(proc.pid)
    with _lock:
        _children[:] = [p for p in _children if p.poll() is None]
        _children.append(proc)
    if _stopping:
        proc.kill()
        refuse_if_stopping()


def stop_child_processes(timeout: float = 5.0, final: bool = True) -> None:
    """End all children and wait until they are gone (at most ``timeout`` seconds).

    ``final`` keeps new children from starting; the server is about to end.
    """
    global _stopping
    if final:
        _stopping = True
    deadline = time.monotonic() + timeout
    while True:
        with _lock:
            _children[:] = [p for p in _children if p.poll() is None]
            running = [*_children, *multiprocessing.active_children()]
        if not running:
            return
        for child in running:
            try:
                child.kill()
            except OSError as e:
                logger.debug("Could not stop child process %s: %s", child.pid, e)
        if time.monotonic() >= deadline:
            logger.warning("Child processes still running: %s", [c.pid for c in running])
            return
        time.sleep(0.05)


def bind_to_this_process(pid: int) -> None:
    """Windows: put the child in a job that dies with this process.

    Covers a crashed or killed server, where ``stop_child_processes`` never runs.
    """
    global _kill_on_close_job
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.OpenProcess.restype = wintypes.HANDLE

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in (
                "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class BASIC_LIMIT(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class EXTENDED_LIMIT(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", BASIC_LIMIT),
                ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        if _kill_on_close_job is None:
            job = kernel32.CreateJobObjectW(None, None)
            if not job:
                raise ctypes.WinError(ctypes.get_last_error())
            info = EXTENDED_LIMIT()
            info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not kernel32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
                raise ctypes.WinError(ctypes.get_last_error())
            _kill_on_close_job = job

        handle = kernel32.OpenProcess(0x0001 | 0x0100, False, pid)  # PROCESS_TERMINATE | SET_QUOTA
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if not kernel32.AssignProcessToJobObject(_kill_on_close_job, handle):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            kernel32.CloseHandle(handle)
    except OSError as e:
        logger.warning("Could not tie child process %d to the server: %s", pid, e)
