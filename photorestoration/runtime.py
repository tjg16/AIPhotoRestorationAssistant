"""Scheduling and instrumentation. Never record paths or pixel data."""

import os, time, platform, sys, threading
from dataclasses import dataclass
from concurrent.futures import CancelledError
from pathlib import Path
from contextvars import ContextVar
from contextlib import contextmanager

cancel: ContextVar[threading.Event | None] = ContextVar("cancel", default=None)


def checkpoint() -> None:
    event = cancel.get()
    if event is not None and event.is_set():
        raise CancelledError("Restoration cancelled before publication")


@dataclass(frozen=True)
class Policy:
    idle: int = 300
    reserve: int = 3600
    cache: int = 8192
    tile: int = 384
    halo: int = 48
    drift: float = 0.25
    clip: float = 0.035
    jpeg_mae: float = 2.0

    @classmethod
    def read(cls):
        idle = int(os.getenv("PHOTO_IDLE_SECONDS", "300"))
        cap = int(os.getenv("PHOTO_MEMORY_MIB", "8192"))
        if not 0 <= idle <= 86400 or not 128 <= cap <= 65536:
            raise ValueError("Expected idle seconds 0..86400 and memory MiB 128..65536")
        return cls(idle=idle, cache=cap)


def rss() -> int:
    try:
        if sys.platform == "darwin":
            import ctypes as c

            # mach_task_basic_info, 64-bit resident_size follows virtual_size
            lib = c.CDLL(None)
            info = (c.c_uint64 * 8)()
            n = c.c_uint(16)
            if (
                lib.task_info(
                    c.c_uint.in_dll(lib, "mach_task_self_").value,
                    20,
                    c.byref(info),
                    c.byref(n),
                )
                == 0
            ):
                return int(info[1] // 1048576)
        if sys.platform.startswith("linux"):
            return (
                int(Path("/proc/self/statm").read_text().split()[1])
                * os.sysconf("SC_PAGE_SIZE")
                // 1048576
            )
        if sys.platform == "win32":
            import ctypes as c

            buf = (c.c_size_t * 12)()
            if c.windll.psapi.GetProcessMemoryInfo(
                c.c_void_p(-1), c.byref(buf), c.sizeof(buf)
            ):
                return int(buf[8 // c.sizeof(c.c_size_t) + 1] // 1048576)
    except (AttributeError, OSError, ValueError, IndexError):
        pass
    return 0


def windows_free() -> int:
    import ctypes as c

    buf = (c.c_uint64 * 8)()
    buf[0] = c.sizeof(buf)
    return (
        int(buf[2] // 1048576)
        if getattr(c, "windll").kernel32.GlobalMemoryStatusEx(c.byref(buf))
        else 0
    )


def compiled(name: str, digest: str, version: str) -> dict[str, str]:
    if os.getenv("PHOTO_CACHE") == "0" or os.getenv("PHOTO_COMPILED") == "0":
        return {}
    import hashlib
    from platformdirs import user_cache_path

    key = hashlib.sha256(
        repr(
            (
                digest,
                version,
                platform.release(),
                platform.machine(),
                Policy.tile,
                "CPUAndGPU",
                "MLProgram",
            )
        ).encode()
    ).hexdigest()
    folder = (
        user_cache_path("AI Photo Restoration", appauthor=False)
        / "compiled"
        / name
        / key
    )
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        if os.access(folder, os.W_OK):
            return {"ModelCacheDirectory": str(folder)}
    except OSError:
        pass
    return {}


@contextmanager
def phase(name: str):
    from .models import audit

    checkpoint()
    report = audit.get()
    start = time.perf_counter()
    try:
        yield
    finally:
        if report is not None:
            timings = report.setdefault("timings", {})
            timings[name] = round(timings.get(name, 0) + time.perf_counter() - start, 4)


_execution = threading.RLock()


@contextmanager
def thread_budget():
    """OpenCV settings are process-wide. Restore host configuration on exit."""
    import cv2 as cv
    from .workers import thread_limit

    with _execution:
        previous = cv.getNumThreads()
        try:
            if previous > thread_limit():
                cv.setNumThreads(thread_limit())
            yield
        finally:
            if previous != cv.getNumThreads():
                cv.setNumThreads(previous)
