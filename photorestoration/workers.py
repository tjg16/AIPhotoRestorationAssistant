"""Bounded process-local inference cache. Never retain an image or embeddings."""

from collections import OrderedDict
import os, sys, threading
from pathlib import Path

pool = OrderedDict()
lock = threading.RLock()


def available():
    """Estimate memory that can be used without paging."""
    try:
        if sys.platform == "darwin":
            import re, subprocess

            data = subprocess.check_output(["/usr/bin/vm_stat"], text=True)
            pages = sum(
                map(
                    int,
                    re.findall(r"Pages (?:free|inactive|speculative):\s+(\d+)", data),
                )
            )
            return pages * os.sysconf("SC_PAGE_SIZE") // 1048576
        if sys.platform.startswith("linux"):
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
    except (OSError, AttributeError, ValueError):
        pass
    return 0


def stamp(p):
    s = p.stat()
    return str(p), s.st_size, s.st_ino, s.st_mtime_ns, s.st_ctime_ns


def session(name, model):
    files = [model.filename(name)]
    if name == "dbcnn_model":
        files.append(model.filename("dbcnn_data"))
    key = (name, os.getenv("RESTORE_CPU"), tuple(stamp(p) for p in files))
    size = sum(p.stat().st_size for p in files) // 1048576
    with lock:
        free = available()
        # Approximate weights budget, allowing additional room for activation buffers.
        cap = (
            3200 if free > 9000 else 1250 if free > 6500 else 300 if free > 3000 else 0
        )
        if os.getenv("PHOTO_CACHE") == "0":
            cap = 0
        obj = pool.pop(key, None)
        while pool and (
            sum(v[0] for v in pool.values()) + size > cap or len(pool) >= 6
        ):
            pool.popitem(last=False)
        stage = model.audit.get()
        if obj is None:
            obj = (size, model.open_session(name))
        elif stage is not None:
            stage.setdefault("reused", []).append(name)
            stage.setdefault("model_revisions", {})[name] = model.MODELS[name][1][:12]
        if cap and size <= cap:
            pool[key] = obj
        if stage is not None:
            stage.setdefault("providers", {})[name] = obj[1].get_providers()
        return obj[1]
