"""Post-encode checks. Suspect regions are review prompts, never identity claims."""

import cv2 as cv
import numpy as np
from . import scene, assess, runtime


def jpeg(out, decoded, a):
    # Bound the additional comparison memory even for print-size output.
    total = 0
    peak = 0
    for y in range(0, out.height, 256):
        part = np.asarray(out.crop((0, y, out.width, min(out.height, y + 256))))
        delta = cv.absdiff(part, decoded[y : y + 256])
        peak = max(peak, int(delta.max()))
        total += int(delta.sum())
    mae = total / decoded.size
    a.stages.update(jpeg_mae=round(mae, 4), jpeg_max=peak)
    if mae > runtime.Policy.jpeg_mae:
        raise ValueError("Encoded JPEG deviates excessively from the candidate")


def rectangles(field):
    # Four straight chroma edges with weak corresponding luminance support.
    mask = np.zeros(field.shape[:2], np.uint8)
    for channel in cv.split(field[:, :, 1:]):
        mask |= cv.Canny(np.clip(channel + 128, 0, 255).astype("uint8"), 18, 35)
    aligned = cv.dilate(cv.Canny(np.uint8(field[:, :, 0] * 2.5), 32, 72), None)
    mask[aligned > 0] = 0
    found = []
    for c in cv.findContours(
        cv.morphologyEx(mask, cv.MORPH_CLOSE, np.ones((3, 3), np.uint8)),
        cv.RETR_EXTERNAL,
        cv.CHAIN_APPROX_SIMPLE,
    )[0]:
        x, y, w, h = cv.boundingRect(c)
        if (
            min(w, h) >= 7
            and cv.contourArea(c) > 0.76 * w * h
            and len(cv.approxPolyDP(c, 0.04 * cv.arcLength(c, True), True)) == 4
        ):
            found.append([x, y, w, h])
    return sorted(found, key=lambda box: -box[2] * box[3])[:8]


def inspect(sample, result, rows, a, scale):
    before = assess.gray(sample)
    after = assess.gray(result)
    for key, p, q in (
        ("shadows", before < 2, after < 2),
        ("highlights", before > 253, after > 253),
    ):
        change = float(q.mean() - p.mean())
        a.stages[key + "_delta"] = round(change, 5)
        if change > runtime.Policy.clip:
            a.reasons.append("lost " + key)
    count = int(cv.countNonZero(streaks(result)))
    a.stages["residual_streak_pixels"] = count
    if count >= 50:
        a.reasons.append("check fine lines")
    if not a.colorize or min(before.shape) < 32:
        return
    field = scene.lab(result)
    boxes = rectangles(field)
    if boxes:
        a.stages["chroma_boxes"] = [[round(v / scale) for v in b] for b in boxes]
        a.reasons.append("rectangular color patch")
    for row in rows:
        x, y, w, h = np.asarray(row[:4]) * scale
        for label, l, t, r, b in (
            ("face", x + 0.17 * w, y + 0.2 * h, x + 0.83 * w, y + 0.85 * h),
            ("clothing", x - 0.12 * w, y + 1.24 * h, x + 1.12 * w, y + 2.2 * h),
        ):
            part = field[max(0, int(t)) : int(b), max(0, int(l)) : int(r)]
            mid = part[(part[:, :, 0] > 18) & (part[:, :, 0] < 90)]
            if len(mid) < 100:
                continue
            ab = mid[:, 1:]
            dev = np.linalg.norm(ab - np.median(ab, axis=0), axis=1)
            if label == "face":
                if np.mean((dev > 14) & ((ab[:, 0] < -3) | (ab[:, 1] < -4))) > 0.045:
                    a.reasons.append("uneven facial color")
            elif np.mean(dev > 25) > 0.12 and np.std(mid[:, 0]) < 16:
                a.reasons.append("check clothing continuity")


def protect_tones(rgb, base):
    """Roll newly clipped extremes back toward available pre-tone detail."""
    y = assess.gray(rgb)
    old = assess.gray(base)
    zone = ((y < 2) & (old >= 5)) | ((y > 253) & (old <= 250))
    if zone.mean() <= 0.01:
        return rgb
    weight = np.minimum(0.8, cv.GaussianBlur(zone.astype(np.float32), (5, 5), 1))[
        :, :, None
    ]
    return np.rint((1 - weight) * rgb + weight * base).astype(np.uint8)


def streaks(rgb):
    """Review-only screen for narrow clipped lines crossing textured areas."""
    y = assess.gray(rgb)
    if min(y.shape) < 48:
        return np.zeros_like(y)
    base = cv.medianBlur(y, 5)
    out = np.zeros_like(y)
    for bright in (True, False):
        residual = cv.subtract(y, base) if bright else cv.subtract(base, y)
        candidates = ((y >= 249) if bright else (y < 6)) & (residual >= 25)
        mask = candidates.astype(np.uint8) * 255
        for shape in [(1, 25), (25, 1)]:
            direction = cv.morphologyEx(
                mask,
                cv.MORPH_CLOSE,
                np.ones((1, 4) if shape[0] == 1 else (4, 1), np.uint8),
            )
            out |= mask & cv.morphologyEx(
                direction, cv.MORPH_OPEN, np.ones(shape, np.uint8)
            )
    return out
