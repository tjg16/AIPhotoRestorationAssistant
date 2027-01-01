"""Bounded session pool for inference. ReviewSession owns guided-edit buffers."""

from collections import OrderedDict
import os, sys, threading, time, weakref
from pathlib import Path
from . import runtime

from typing import Any

sessions: weakref.WeakSet[Any] = weakref.WeakSet()
deadline = 0.0
timer: threading.Timer | None = None


def expire():
    global timer
    with lock:
        remaining = deadline - time.monotonic()
        timer = None
        if remaining <= 0:
            pool.clear()
        else:
            schedule(remaining)


def schedule(seconds):
    global timer
    if timer is None and seconds:
        timer = threading.Timer(seconds, expire)
        timer.daemon = True
        timer.start()


def register(session):
    with lock:
        sessions.add(session)


def retained():
    return sum(s.retained() for s in list(sessions)) // 1048576


def trim():
    with lock:
        budget = runtime.Policy.read().cache - retained()
        while pool and sum(x[0] for x in pool.values()) > budget:
            pool.popitem(last=False)


def pressure():
    from .archive import swap

    global last_swap
    now = swap()
    rising = now is not None and last_swap is not None and now - last_swap > 64
    last_swap = now
    return rising or available() < runtime.Policy.reserve


last_swap = None

pool: OrderedDict[tuple, tuple[int, Any]] = OrderedDict()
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
        if sys.platform == "win32":
            return runtime.windows_free()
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


def session(name, model, cpu=False):
    global deadline
    runtime.checkpoint()
    policy = runtime.Policy.read()
    files = [model.filename(name)]
    if name == "dbcnn_model":
        files.append(model.filename("dbcnn_data"))
    key = (
        name,
        cpu,
        thread_limit(),
        os.getenv("PHOTO_COREML"),
        os.getenv("RESTORE_CPU"),
        tuple(stamp(p) for p in files),
    )
    size = sum(p.stat().st_size for p in files) // 1048576
    with lock:
        free = available()
        # Approximate weights budget, allowing additional room for activation buffers.
        cap = (
            min(
                policy.cache - retained(),
                max(0, free + sum(v[0] for v in pool.values()) - policy.reserve),
            )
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
            before = runtime.rss()
            with runtime.phase("load_" + name + ("_cpu" if cpu else "")):
                net = (
                    model.open_session(name, cpu_only=True)
                    if cpu
                    else model.open_session(name)
                )
            obj = (max(1, size, runtime.rss() - before), net)
        elif stage is not None:
            stage.setdefault("reused", []).append(name)
            stage.setdefault("model_revisions", {})[name] = model.MODELS[name][1][:12]
        if 0 < obj[0] <= cap:
            pool[key] = obj
            while sum(x[0] for x in pool.values()) > cap:
                pool.popitem(last=False)
            deadline = time.monotonic() + policy.idle
            if policy.idle:
                schedule(policy.idle)
            else:
                pool.clear()
        if stage is not None:
            stage.setdefault("providers", {})[name + ("_cpu" if cpu else "")] = obj[
                1
            ].get_providers()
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
                and not pressure()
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
    if (
        cost + session.retained() > session.cap
        or available() < 3000
        or os.getenv("PHOTO_CACHE") == "0"
    ):
        return
    session.base = (
        key,
        copy.deepcopy((a.stages, a.reasons, a.advisories)),
        (source, rgb.copy(), protected, guard, mono, hints),
        {},
    )


def tune(names, profile=False):
    import tempfile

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
                with (
                    redirect_stderr(io.StringIO()),
                    tempfile.TemporaryDirectory() as directory,
                ):
                    start = time.monotonic()
                    net = (
                        models.open_session(name, profile=directory)
                        if profile
                        else models.open_session(name)
                    )
                    result = infer(net, name)
                    first = time.monotonic() - start
                    if reference is None:
                        reference = result
                    measurements = []
                    for _ in range(3):
                        start = time.monotonic()
                        result = infer(net, name)
                        measurements.append(time.monotonic() - start)
                    provider_us: dict[str, int] = {}
                    if profile:
                        for event in json.loads(Path(net.end_profiling()).read_text()):
                            provider = event.get("args", {}).get("provider")
                            if provider:
                                provider_us[provider] = provider_us.get(
                                    provider, 0
                                ) + event.get("dur", 0)
                diff = np.abs(result.astype(np.float32) - reference)
                print(
                    json.dumps(
                        dict(
                            model=name,
                            requested=backend,
                            provider_node_us=provider_us,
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
        or pressure()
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


def thread_limit():
    """Share available cores with local review and sibling pilot workers."""
    count = threads()
    return min(
        count,
        max(
            1,
            (os.cpu_count() or 2)
            // max(1, int(os.environ.get("PHOTO_PROCESSES", "1"))),
        ),
    )


def ordered(jobs):
    """Stable groups for batches with different per-photo processing options."""
    groups: OrderedDict[tuple, list] = OrderedDict()
    for job in jobs:
        options = job[2]
        key = tuple(
            str(options.get(k))
            for k in (
                "mode",
                "thorough",
                "colorize",
                "color_model",
                "scale",
                "reviewer",
            )
        )
        groups.setdefault(key, []).append(job)
    for group in groups.values():
        yield from group
