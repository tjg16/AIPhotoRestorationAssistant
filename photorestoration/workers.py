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
    key = (
        name,
        threads(),
        os.getenv("PHOTO_COREML"),
        os.getenv("RESTORE_CPU"),
        tuple(stamp(p) for p in files),
    )
    size = sum(p.stat().st_size for p in files) // 1048576
    with lock:
        free = available()
        # Approximate weights budget, allowing additional room for activation buffers.
        cap = (
            min(4600, max(0, free + sum(v[0] for v in pool.values()) - 4200))
            if free > 3000
            else 0
        )
        if os.getenv("PHOTO_CACHE") == "0":
            cap = 0
        obj = pool.pop(key, None)
        while pool and (
            sum(v[0] for v in pool.values()) + size > cap or len(pool) >= 10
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


def threads():
    """Allow explicit tuning, reserving capacity for the OS and local review."""
    cpus = os.cpu_count() or 2
    if hasattr(os, "sched_getaffinity"):
        cpus = min(cpus, len(os.sched_getaffinity(0)))
    requested = int(os.getenv("PHOTO_THREADS", "0"))
    if requested < 0:
        raise ValueError("PHOTO_THREADS must be nonnegative")
    if requested:
        return min(requested, cpus)
    return max(1, min(6, cpus // 2))


def prefetch(jobs):
    """Warm at most one regular input ahead, without retaining photo bytes."""
    from concurrent.futures import ThreadPoolExecutor
    import stat

    def read(path):
        try:
            fd = os.open(
                path,
                os.O_RDONLY
                | getattr(os, "O_NOFOLLOW", 0)
                | getattr(os, "O_NONBLOCK", 0),
            )
            with os.fdopen(fd, "rb") as stream:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    return
                for _ in range(32):
                    if not stream.read(1024 * 1024):
                        break
        except OSError:
            pass  # Actual decode still reports errors.

    with ThreadPoolExecutor(max_workers=1) as pool:
        task = None
        for i, job in enumerate(jobs):
            if (
                i + 1 < len(jobs)
                and (not task or task.done())
                and os.getenv("PHOTO_PREFETCH") != "0"
                and jobs[i + 1][0] != job[0]
            ):
                task = pool.submit(read, jobs[i + 1][0])
            yield job


def retry_key(a, region):
    """Only guide edits may reuse the last session's pre-guide render."""
    import copy
    from . import models, archive

    if not (
        getattr(a, "session", None)
        and a.color_guide
        and not (a.analyze or a.inspect or a.preview)
    ):
        return None
    opts = copy.copy(a)
    opts.color_guide = None
    return (
        archive.identity(opts, region),
        a.source.resolve(),
        tuple(
            stamp(models.filename(n))
            for n in models.MODELS
            if models.filename(n).is_file()
        ),
        tuple(
            os.getenv(k)
            for k in ("RESTORE_CPU", "PHOTO_COREML", "PHOTO_THREADS", "PHOTO_VISION")
        ),
    )


def remember_base(a, key, source, rgb, protected, guard, mono, hints):
    import copy

    session = a.session
    session.base = None
    cost = source.nbytes + rgb.nbytes + protected.nbytes
    if cost > session.cap or available() < 3000 or os.getenv("PHOTO_CACHE") == "0":
        return
    session.base = (
        key,
        copy.deepcopy((a.stages, a.reasons, a.advisories)),
        (source, rgb.copy(), protected, guard, mono, hints),
        {},
    )


def tune(names):
    """Probe only installed networks on generated data. Never persist settings."""
    from . import models
    import numpy as np
    import time, json, statistics
    from unittest.mock import patch
    from contextlib import redirect_stderr
    import io

    y, x = np.indices((512, 512))
    test = np.repeat(
        ((x + y + 50 * np.sin(x / 32)) % 256).astype(np.uint8)[:, :, None], 3, axis=2
    )

    def infer(net, name):
        if name == "naf":
            x = models.tensor(test[:384, :384])
            pred = net.run(None, {net.get_inputs()[0].name: x})[0]
            return pred * 255
        if name == "scratch":
            x = (test[:, :, 0].astype(np.float32) / 127.5 - 1)[None, None]
            return net.run(None, {net.get_inputs()[0].name: x})[0] * 255
        return models.colorize(test, name, net)

    for name in names:
        if not models.filename(name).is_file():
            print(json.dumps(dict(model=name, status="not installed")))
            continue
        reference = None
        for backend in ("cpu", "coreml"):
            if (
                backend == "coreml"
                and "CoreMLExecutionProvider"
                not in models.ort.get_available_providers()
            ):
                continue
            with patch.dict(
                os.environ,
                RESTORE_CPU="1" if backend == "cpu" else "0",
                PHOTO_COREML=name,
            ):
                with redirect_stderr(io.StringIO()):
                    start = time.monotonic()
                    net = models.open_session(name)
                    result = infer(net, name)
                    first = time.monotonic() - start
                    if reference is None:
                        reference = result
                    measurements = []
                    for _ in range(3):
                        start = time.monotonic()
                        result = infer(net, name)
                        measurements.append(time.monotonic() - start)
                diff = np.abs(result.astype(np.float32) - reference)
                print(
                    json.dumps(
                        dict(
                            model=name,
                            requested=backend,
                            providers=net.get_providers(),
                            threads=threads(),
                            first=round(first, 3),
                            median=round(statistics.median(measurements), 3),
                            max_difference=round(float(diff.max()), 5),
                            mean_difference=round(float(diff.mean()), 4),
                        )
                    ),
                    flush=True,
                )
                del net


def start_review(source, decoded, a):
    """Start the offline advisor while independent final quality checks run."""
    from . import assess, localvision
    from types import SimpleNamespace
    from concurrent.futures import ThreadPoolExecutor
    import cv2 as cv

    if (
        a.reviewer == "off"
        or (
            a.reviewer == "auto"
            and not (a.reasons or a.strict_review or a.processing == "expert")
        )
        or available() < 4000
        or os.getenv("PHOTO_OVERLAP") == "0"
    ):
        return None
    sample = assess.small(source, 768)
    result = cv.resize(decoded, sample.shape[1::-1], interpolation=cv.INTER_AREA)
    report = SimpleNamespace(stages={}, reasons=[], advisories=[], reviewer=a.reviewer)
    executor = ThreadPoolExecutor(max_workers=1)
    task = executor.submit(localvision.advise, sample, result, report)
    executor.shutdown(wait=False)
    return task, report
