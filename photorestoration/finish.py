"""Bound chroma without redrawing faces or changing the source lightness plane."""

import cv2 as cv
import numpy as np
from .models import pixels


def normalize(rgb, faces=(), lightness=None, adaptive=False):
    """Restrain color casts and isolated saturation spikes in inferred color only."""
    lab = cv.cvtColor(rgb.astype("float32") / 255, cv.COLOR_RGB2Lab)
    if lightness is not None:
        lab[:, :, 0] = lightness
    light = lab[:, :, 0]
    h, w = light.shape
    # Measure midtone chroma, ignoring white borders and deep shadows.
    ab = lab[:, :, 1:]
    sample = lab[::4, ::4]
    mid = sample[(sample[:, :, 0] > 18) & (sample[:, :, 0] < 86)]
    gain = 1.0
    if len(mid) > 100:
        typical = np.percentile(np.linalg.norm(mid[:, 1:], axis=1), 85)
        gain = np.clip(21 / max(typical, 1), 0.60, 1.22)
    if adaptive:
        gain = max(gain, 0.95)
    ab *= gain
    for row in faces:
        # Smooth hue fluctuations within a face, keeping each person's own average color.
        x, y, u, v = map(int, row[:4])
        l, t, r, b = max(0, x), max(0, y), min(w, x + u), min(h, y + v)
        if r - l < 8 or b - t < 8:
            continue
        yy, xx = np.ogrid[t:b, l:r]
        ellipse = ((xx - x - u * 0.5) / (u * 0.5)) ** 2 + (
            (yy - y - v * 0.53) / (v * 0.54)
        ) ** 2
        weight = np.clip((1 - ellipse) * 2, 0, 1)
        region = ab[t:b, l:r]
        field = light[t:b, l:r]
        valid = (weight > 0.65) & (field > 25) & (field < 85)
        if valid.sum() < 16:
            continue
        center = np.median(region[valid], axis=0)
        center *= min(1.0, 18 / max(1.0, np.linalg.norm(center)))
        region += 0.5 * weight[:, :, None] * (center - region)
    # Soft saturation limit plus gradual neutralization near black and paper white.
    norm = cv.magnitude(ab[:, :, 0], ab[:, :, 1])
    limit = np.minimum(1, (65 if adaptive else 30) / np.maximum(norm, 1))
    rolloff = np.minimum(np.clip((100 - light) / 16, 0, 1), np.clip(light / 14, 0, 1))
    ab *= (limit * rolloff)[:, :, None]
    return gamut(lab)


def repair_regions(rgb, mask, repair):
    """Keep distant marks in separate LaMa contexts, never modify unselected pixels."""
    result = rgb.copy()
    binary = (mask > 0).astype("uint8")
    neighborhoods = cv.dilate(binary, np.ones((25, 25), np.uint8))
    count, labels, stats, _ = cv.connectedComponentsWithStats(neighborhoods)
    if count > 65:
        raise ValueError("Use targeted LaMa selections for at most 64 regions per pass")
    for index, (x, y, w, h, _) in enumerate(stats[1:], 1):
        left = max(0, x - 96)
        top = max(0, y - 96)
        region = np.s_[top : y + h + 96, left : x + w + 96]
        chosen = (labels[region] == index) & (binary[region] > 0)
        local = chosen.astype("uint8") * 255
        crop = result[region]
        restored = repair(crop.copy(), local)
        crop[chosen] = restored[chosen]
    return result


def vibrance(rgb, faces=(), strength=1.0):
    """Raise weak chroma more than already colorful areas, retaining local detail."""
    if strength == 1:
        return rgb
    lab = cv.cvtColor(rgb.astype("float32") / 255, cv.COLOR_RGB2Lab)
    light = lab[:, :, 0]
    ab = lab[:, :, 1:]
    mag = cv.magnitude(ab[:, :, 0], ab[:, :, 1])
    if strength < 1:
        ab *= strength
    else:
        # Taper the boost for near-neutral paper, deep shadows and saturated objects.
        weight = (
            np.clip(mag / 4, 0, 1)
            * np.clip(light / 15, 0, 1)
            * np.clip((100 - light) / 12, 0, 1)
        )
        weight *= np.clip((45 - mag) / 32, 0, 1)
        h, w = light.shape
        for row in faces:
            x, y, u, v = map(int, row[:4])
            if min(u, v) <= 0:
                continue
            l, t, r, b = max(0, x), max(0, y), min(w, x + u), min(h, y + v)
            if l >= r or t >= b:
                continue
            yy, xx = np.ogrid[t:b, l:r]
            ellipse = ((xx - x - u * 0.50) / (u * 0.5)) ** 2 + (
                (yy - y - v * 0.52) / (v * 0.52)
            ) ** 2
            weight[t:b, l:r] *= 1 - 0.65 * np.clip((1 - ellipse) * 2, 0, 1)
        ab *= (1 + (strength - 1) * weight)[:, :, None]
    return gamut(lab)


def gamut(field):
    """Back off only chroma at out-of-gamut pixels, retaining the Lab hue."""
    result = np.empty(field.shape, np.uint8)
    for start in range(0, len(field), 384):
        band = field[start : start + 384].copy()
        for _ in range(6):
            rgb = cv.cvtColor(band, cv.COLOR_Lab2RGB)
            outside = ((rgb <= 0) | (rgb >= 1)).any(axis=2) & (
                np.hypot(band[:, :, 1], band[:, :, 2]) > 2
            )
            if not outside.any():
                break
            band[:, :, 1:][outside] *= 0.91
        result[start : start + 384] = pixels(255 * cv.cvtColor(band, cv.COLOR_Lab2RGB))
    return result
