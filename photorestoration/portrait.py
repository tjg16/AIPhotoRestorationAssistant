"""Optional local portrait processor. No implicit downloads or model discovery."""

import hashlib, io, subprocess, sys, time, zipfile
from pathlib import Path
import cv2 as cv
import numpy as np
from . import models

REV = "d6f9a848fa5ba5628239b568777c5be3e7851a8e"
ROOT = "rapidretouch_engine/"
FILES = ["__init__.py", "interrupt.py", "parallel.py"] + [
    "tools/" + name + ".py"
    for name in (
        "__init__",
        "colour",
        "eyes",
        "filters",
        "reflection",
        "region_edit",
        "skin",
        "tone",
    )
]
EXPECTED = "f21b54c3b82219ec8decd5ca415536cd23b8d27a15a85e90dcbce837a2c6d8fd"


def location():
    return models.ROOT / "rapidretouch" / (REV + ".zip")


def bundle(fetch):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name in ["LICENSE"] + [ROOT + n for n in FILES]:
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, fetch(name if name == "LICENSE" else "engine/src/" + name))
    return buf.getvalue()


def verify(data):
    if hashlib.sha256(data).hexdigest() != EXPECTED:
        raise ValueError("RapidRetouch checksum mismatch. Reinstall the pinned engine.")


def install(checkout=None):
    """Explicit install of a reproducible unmodified upstream source subset."""
    from .setup import fetch

    def get(name):
        if checkout:
            return (Path(checkout) / name).read_bytes()
        with fetch(
            f"https://raw.githubusercontent.com/crispin81/RapidRetouch/{REV}/{name}"
        ) as f:
            return f.read(2_000_000)

    target = location()
    if not target.exists():
        data = bundle(get)
        verify(data)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as f:
            f.write(data)
    verify(target.read_bytes())
    return target


def revision():
    if not location().is_file():
        return None
    verify(location().read_bytes())
    return REV


def apply(rgb, rows, *, mode="auto", color=False, locks=None, uncertain=False):
    if mode not in ("auto", "on", "off"):
        raise ValueError("Unknown portrait mode")

    def skip(reason):
        return rgb, dict(status=reason, applied=0)

    if mode == "off":
        return skip("off")
    if mode == "on" and not revision():
        raise ValueError("Run photo-restore rapidretouch install")
    if uncertain:
        return skip("face count mismatch")
    if not len(rows):
        return skip("no faces")
    if mode == "auto" and not revision():
        return skip("not installed")
    start = time.perf_counter()
    h, w = rgb.shape[:2]
    jobs = []
    payload = {}
    for row in rows:
        if len(row) != 15 or not np.isfinite(row).all():
            continue
        x, y, b, t = map(int, row[:4])
        if (
            min(b, t) < 70
            or float(row[-1]) < 0.82
            or x < 0
            or y < 0
            or x + b > w
            or y + t > h
        ):
            continue
        patch = rgb[y : y + t, x : x + b]
        gray = cv.cvtColor(patch, cv.COLOR_RGB2GRAY)
        if np.ptp(np.percentile(gray, [10, 90])) < 38:
            continue
        points = np.array(row[4:14]).reshape(5, 2) - [x, y]
        if (
            (points < 0).any()
            or (points >= [b, t]).any()
            or np.linalg.norm(points[0] - points[1]) < 0.19 * b
        ):
            continue
        payload[str(len(jobs))] = patch
        jobs.append((x, y, b, t, points.tolist()))
    if not jobs:
        return skip("no eligible faces")
    payload["points"] = np.array([j[-1] for j in jobs])
    buf = io.BytesIO()
    np.savez(buf, **payload)
    command = [
        sys.executable,
        "-I",
        "-B",
        str(Path(__file__).with_name("portrait_worker.py")),
        str(location()),
        EXPECTED,
        str(int(color)),
    ]
    try:
        res = subprocess.run(
            command, input=buf.getvalue(), capture_output=True, timeout=45, check=True
        )
    except (subprocess.SubprocessError, OSError) as exc:
        if mode == "on":
            raise RuntimeError("RapidRetouch worker failed") from exc
        return skip("worker failed")
    out = rgb.copy()
    count = 0
    peak = 0
    with np.load(io.BytesIO(res.stdout), allow_pickle=False) as edits:
        for i, (x, y, b, t, _) in enumerate(jobs):
            before = rgb[y : y + t, x : x + b]
            after = edits[str(i)]
            if after.shape != before.shape or after.dtype != np.uint8:
                raise ValueError("Invalid retouch result")
            if locks is not None:
                np.copyto(
                    after, before, where=(locks[y : y + t, x : x + b] > 0)[..., None]
                )
            diff = cv.absdiff(before, after)
            if diff.max() > 10 or diff.mean() > 2.5:
                continue
            if diff.any():
                out[y : y + t, x : x + b] = after
                count += 1
                peak = max(peak, int(diff.max()))
    return out, dict(
        status="applied" if count else "unchanged",
        applied=count,
        eligible=len(jobs),
        peak=peak,
        revision=REV[:12],
        seconds=round(time.perf_counter() - start, 4),
    )
