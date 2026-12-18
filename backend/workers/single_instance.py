"""Process-wide worker ownership guard.

Paper and live workers must never run in the same stack. The guard is a
Windows named mutex (session-local) or, on non-Windows, an exclusive lock file.
It does not replace the per-cycle DB lock; it prevents two long-lived loops and
manual duplicates from running at all.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


class WorkerLock:
    def __init__(
        self,
        name: str = "AI_Smart_MT5_Worker",
        lock_path: str | os.PathLike[str] | None = None,
    ) -> None:
        self.name = name
        self.lock_path = Path(lock_path) if lock_path else None
        self._handle: object | None = None
        self._file: Path | None = None

    def acquire(self) -> bool:
        if os.name == "nt":
            import ctypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CreateMutexW.restype = ctypes.c_void_p
            kernel32.CreateMutexW.argtypes = (
                ctypes.c_void_p,
                ctypes.c_bool,
                ctypes.c_wchar_p,
            )
            kernel32.CloseHandle.restype = ctypes.c_bool
            kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
            handle = kernel32.CreateMutexW(None, False, self.name)
            if not handle:
                return False
            if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
                kernel32.CloseHandle(handle)
                return False
            self._handle = handle
            return True

        path = self.lock_path or Path(tempfile.gettempdir()) / "ai-smart-mt5-worker.lock"
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pid = self._read_pid(path)
            if pid is not None and _pid_alive(pid):
                return False
            try:
                path.unlink()
            except OSError:
                pass
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                return False
        os.write(fd, f"{os.getpid()}\n".encode())
        os.close(fd)
        self._file = path
        return True

    def release(self) -> None:
        if self._handle is not None:
            import ctypes

            ctypes.WinDLL("kernel32").CloseHandle(self._handle)  # type: ignore[arg-type]
            self._handle = None
        if self._file is not None:
            try:
                self._file.unlink()
            except OSError:
                pass
            self._file = None

    def __enter__(self) -> WorkerLock:
        if not self.acquire():
            raise RuntimeError("another worker is already running")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()

    @staticmethod
    def _read_pid(path: Path) -> int | None:
        try:
            text = path.read_text(encoding="utf-8").strip()
        except OSError:
            return None
        try:
            return int(text)
        except ValueError:
            return None


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
