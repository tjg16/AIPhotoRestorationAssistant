# SPDX-License-Identifier: MIT OR AGPL-3.0-only
"""Standalone RapidRetouch bridge. Exchange only RGB face crops over pipes."""

import hashlib, io, sys
from pathlib import Path
from types import SimpleNamespace
import cv2 as cv
import numpy as np


def finish(patch, points, color):
    from rapidretouch_engine.tools import skin

    t, b = patch.shape[:2]
    lab = cv.cvtColor(patch.astype("f") / 255, cv.COLOR_RGB2Lab)
    yy, xx = np.indices((t, b), dtype="f")
    radius = ((xx / b - 0.50) / 0.44) ** 2 + ((yy / t - 0.49) / 0.47) ** 2
    mask = np.clip((1 - radius) * 3, 0, 1)
    for j, (x, y) in enumerate(points):
        rx, ry = [
            (0.19, 0.108),
            (0.19, 0.108),
            (0.11, 0.09),
            (0.22, 0.115),
            (0.22, 0.115),
        ][j]
        mask *= np.clip(
            (((xx - x) / (rx * b)) ** 2 + ((yy - y) / (ry * t)) ** 2 - 1) * 2, 0, 1
        )
    # Exclude the mouth between the two corners and strong texture edges.
    x, y = points[3:].mean(0)
    mask *= np.clip(
        (((xx - x) / (0.27 * b)) ** 2 + ((yy - y) / (0.12 * t)) ** 2 - 1) * 2, 0, 1
    )
    light = lab[:, :, 0]
    mask *= np.clip((light - 10) / 18, 0, 1)
    mask *= np.clip((100 - light) / 6, 0, 1)
    mask *= np.clip(1 - np.abs(light - cv.GaussianBlur(light, (0, 0), 1.5)) / 9, 0, 1)
    sel = mask > 0.45
    if sel.sum() < 100:
        return patch
    eye = float(np.linalg.norm(points[0] - points[1])) * 0.4
    if color:
        rg = skin._chromaticity(lab)[sel]
        avg = np.median(rg, axis=0).astype("f")
        if avg[0] > avg[1] and avg[0] < 0.63:
            skin._even_tone(lab, mask, b, 0.55, SimpleNamespace(rg_mean=avg[:2]))
    if np.percentile(light[sel], 90) > 77:
        skin._shine(lab, mask, b, -0.42, eye)
    noise = np.std((light - cv.GaussianBlur(light, (0, 0), 1))[sel])
    if noise > 1.2:
        skin._smooth(lab, mask, b, 0.14, eye)
    # Only adjust broad existing lighting. Leave landmark cores untouched.
    skin._relight(lab, mask * np.clip((61 - light) * 0.095, -2.3, 2.3), eye)
    delta = cv.cvtColor(lab, cv.COLOR_Lab2RGB) * 255 - patch
    if not color:
        delta = delta.mean(axis=2, keepdims=True)
    return np.clip(
        np.rint(patch + np.clip(delta, -9, 9) * mask[..., None]), 0, 255
    ).astype("uint8")


def main():
    path, expected, color = sys.argv[1:]
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
        raise ValueError("Unexpected source")
    sys.path.insert(0, path)
    cv.setNumThreads(1)
    with np.load(io.BytesIO(sys.stdin.buffer.read()), allow_pickle=False) as batch:
        out = {
            str(i): finish(batch[str(i)], points, color == "1")
            for i, points in enumerate(batch["points"])
        }
    buf = io.BytesIO()
    np.savez(buf, **out)
    sys.stdout.buffer.write(buf.getvalue())


if __name__ == "__main__":
    main()
