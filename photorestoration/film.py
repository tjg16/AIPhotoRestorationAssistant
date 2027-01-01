"""Photographic preparation. Coordinates are always pixel coordinates."""

import shutil, subprocess, csv, io
import cv2 as cv
import numpy as np
from PIL import Image, ImageOps
from .assess import gray, small, detect, log
from .models import pixels, audit


def regions(a):
    # Separate prints on a uniform scanner bed using edge colors as paper samples.
    b = small(a, 1800)
    border = np.concatenate((b[0], b[-1], b[:, 0], b[:, -1]))
    bg = np.median(border, axis=0)
    diff = np.max(abs(b.astype("float32") - bg.astype("float32")), axis=2)
    mask = cv.morphologyEx(
        (diff > 24).astype("uint8"), cv.MORPH_CLOSE, np.ones((13, 13), np.uint8)
    )
    boxes = []
    for c in cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv.boundingRect(c)
        if w * h < 0.035 * mask.size or cv.contourArea(c) < 0.65 * w * h:
            continue
        s = a.shape[1] / b.shape[1]
        boxes.append(tuple(round(z * s) for z in (x, y, x + w, y + h)))
    for i, (x, y, r, bottom) in enumerate(boxes):
        if any(
            min(r, v) > max(x, l) and min(bottom, u) > max(y, t)
            for l, t, v, u in boxes[:i]
        ):
            raise ValueError("Ambiguous overlapping photos")
    if len(boxes) < 2:
        raise ValueError("No separate prints found. Use a manual crop.")
    return sorted(boxes, key=lambda box: (box[1], box[0]))


def orient(a):
    scores = []
    for k in range(4):
        rows = detect(np.ascontiguousarray(np.rot90(small(a, 960), k)))
        scores.append(sum(float(r[-1]) for r in rows if r[-1] > 0.86))
    log("Orientation evidence", scores)
    return (
        int(np.argmax(scores)) if sorted(scores)[-1] - sorted(scores)[-2] > 0.4 else 0
    )


def develop(a, kind):
    if kind == "positive":
        return a
    x = a.astype("float32")
    if kind == "negative":
        base = np.percentile(x[::3, ::3], 99.8, axis=(0, 1))
        x = -np.log((x + 1) / (base + 1))
    low, high = np.percentile(x[::3, ::3], [0.4, 99.6], axis=(0, 1))
    if np.any(high - low < 1e-4):
        raise ValueError("Film channel has no range")
    x = np.clip((x - low) / (high - low), 0, 1)
    return pixels(255 * x ** (0.7 if kind == "negative" else 1))


def fuse(a, files):
    # Register repeats of the exact print with feature matches and reject weak fits.
    result = a.copy()
    for f in files:
        with Image.open(f) as im:
            if im.width * im.height > 80000000:
                raise ValueError("Oversized extra scan")
            b = np.array(ImageOps.exif_transpose(im).convert("RGB"))
        orb = cv.ORB_create(nfeatures=4000)

        def features(x):
            sm = small(x, 1600)
            k, d = orb.detectAndCompute(gray(sm), None)
            if d is None:
                raise ValueError("Not enough registration features")
            return np.float32([p.pt for p in k]) * (x.shape[1] / sm.shape[1]), d

        p, d = features(a)
        q, e = features(b)
        matches = cv.BFMatcher(cv.NORM_HAMMING, crossCheck=True).match(d, e)
        if len(matches) < 20:
            raise ValueError("Not enough overlap")
        src = np.float32([q[m.trainIdx] for m in matches])
        dst = np.float32([p[m.queryIdx] for m in matches])
        mat, ok = cv.findHomography(src, dst, cv.RANSAC, 3)
        if mat is None or ok.sum() < 18 or ok.mean() < 0.28:
            raise ValueError("Scan alignment rejected")
        aligned = cv.warpPerspective(b, mat, a.shape[1::-1])
        valid = (
            cv.warpPerspective(np.ones(b.shape[:2], np.uint8), mat, a.shape[1::-1]) > 0
        )
        y, z = gray(result), gray(aligned)
        if valid.mean() < 0.72 or np.median(cv.absdiff(y, z)[valid]) > 16:
            raise ValueError("Scans differ too much")
        # Prefer valid alternate exposures at blown highlights or blocked shadows.
        replace = valid & (
            ((y > 245) & (z < 235) & (z > 20)) | ((y < 9) & (z > 18) & (z < 235))
        )
        # Reject displaced structure around clipped holes, preserving the base scan.
        comparable = valid & (y > 9) & (y < 245)
        mismatch = (comparable & (cv.absdiff(y, z) > 24)).astype(np.float32)
        support = cv.blur(comparable.astype(np.float32), (51, 51))
        uncertain = cv.blur(mismatch, (51, 51)) > 0.22 * np.maximum(0.05, support)
        replace &= ~uncertain
        smooth = valid & ~uncertain & (cv.absdiff(y, z) < 9)
        result[smooth] = cv.addWeighted(result, 0.65, aligned, 0.35, 0)[smooth]
        result[replace] = aligned[replace]
    return result


def text_mask(a, setting):
    m = np.zeros(a.shape[:2], np.uint8)
    if setting == "off":
        return m
    exe = shutil.which("tesseract")
    if not exe:
        if setting == "on":
            raise ValueError("Install Tesseract for OCR protection")
        if audit.get() is not None:
            audit.get()["ocr"] = "unavailable"
        log("OCR unavailable, using stroke protection only")
        return m
    b = small(a, 2600)
    ok, encoded = cv.imencode(".png", gray(b))
    if not ok:
        raise ValueError("OCR encoding failed")
    proc = subprocess.run(
        [exe, "stdin", "stdout", "--psm", "11", "tsv"],
        input=encoded.tobytes(),
        capture_output=True,
        timeout=70,
    )
    if proc.returncode:
        if setting == "on":
            raise ValueError("OCR failed")
        if audit.get() is not None:
            audit.get()["ocr"] = "failed"
        log("OCR failed, using stroke protection only")
        return m
    s = a.shape[1] / b.shape[1]
    for row in csv.DictReader(
        io.StringIO(proc.stdout.decode(errors="replace")),
        delimiter="\t",
        quoting=csv.QUOTE_NONE,
    ):
        if row["level"] != "5" or float(row["conf"]) < 35:
            continue
        x, y, w, h = [
            round(int(row[k]) * s) for k in ("left", "top", "width", "height")
        ]
        cv.rectangle(m, (x - 4, y - 4), (x + w + 4, y + h + 4), 255, -1)
    log("OCR protected pixels", cv.countNonZero(m))
    return m


def clean(a, rows, protected, glare, stains):
    b = small(a, 1800)
    y = gray(b)
    out = a.copy()
    # Suppress diffuse reflection where some tone survives.
    if glare:
        field = cv.GaussianBlur(y, (0, 0), max(3, min(y.shape) / 22))
        weight = np.clip((field.astype("float32") - 155) / 75, 0, 1)
        weight *= np.clip((y.astype("float32") - 112) / 80, 0, 1)
        weight = cv.resize(weight, a.shape[1::-1])
        out = pixels(out.astype("float32") - weight[:, :, None] * 24)
    if stains:
        lab = cv.cvtColor(b, cv.COLOR_RGB2Lab).astype("float32")
        chroma = lab[:, :, 1:]
        normal = cv.GaussianBlur(chroma, (0, 0), max(5, min(y.shape) / 18))
        delta = chroma - normal
        selected = (
            (delta[:, :, 1] > 7)
            & (chroma[:, :, 1] > 138)
            & (y > 70)
            & (abs(delta[:, :, 0]) < 24)
        )
        delta *= cv.GaussianBlur(selected.astype("float32"), (0, 0), 3)[:, :, None]
        full = cv.cvtColor(out, cv.COLOR_RGB2Lab)
        full[:, :, 1:] = pixels(
            full[:, :, 1:] - 0.75 * cv.resize(delta, a.shape[1::-1])
        )
        out = cv.cvtColor(full, cv.COLOR_Lab2RGB)
    for x, y, w, h, *_ in rows:
        out[max(0, int(y)) : int(y + h), max(0, int(x)) : int(x + w)] = a[
            max(0, int(y)) : int(y + h), max(0, int(x)) : int(x + w)
        ]
    out[protected > 0] = a[protected > 0]
    return out


def palette(rgb, hints):
    lab = cv.cvtColor(rgb, cv.COLOR_RGB2Lab)
    for left, top, right, bottom, r, g, b in hints:
        if not (
            0 <= left < right <= rgb.shape[1]
            and 0 <= top < bottom <= rgb.shape[0]
            and 0 <= min(r, g, b) <= max(r, g, b) <= 255
        ):
            raise ValueError("Invalid historical color region or RGB")
        tone = cv.cvtColor(np.uint8([[[r, g, b]]]), cv.COLOR_RGB2Lab)[0, 0, 1:]
        m = np.zeros(rgb.shape[:2], np.float32)
        m[top:bottom, left:right] = 0.82
        m = cv.GaussianBlur(m, (0, 0), max(1, min(right - left, bottom - top) * 0.04))[
            :, :, None
        ]
        lab[:, :, 1:] = pixels(lab[:, :, 1:] * (1 - m) + tone * m)
    return cv.cvtColor(lab, cv.COLOR_Lab2RGB)
