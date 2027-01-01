"""Differentiate surface shadows, narrow defects and actual missing material."""

import numpy as np
import cv2 as cv
from . import assess, models, finish


def flatten(rgb, strokes):
    """Interpolate illumination across a traced crease, retaining fine texture."""
    field = cv.cvtColor(rgb.astype(np.float32) / 255, cv.COLOR_RGB2Lab)
    light = field[:, :, 0].copy()
    h, w = light.shape
    mask = np.zeros((h, w), np.uint8)
    for x, y, u, v, t in strokes:
        if not (
            0 <= x < w
            and 0 <= u < w
            and 0 <= y < h
            and 0 <= v < h
            and 3 <= t <= min(256, max(w, h))
        ):
            raise ValueError("Invalid fold stroke")
        cv.line(mask, (x, y), (u, v), 255, t)
    if mask.mean() > 255 * 0.2:
        raise ValueError("Trace only the fold")
    base = cv.GaussianBlur(light, (0, 0), 1.35)
    estimate = cv.inpaint(base, mask, 4, cv.INPAINT_NS)
    weight = np.minimum(1, cv.distanceTransform(mask, cv.DIST_L2, 3) / 2)
    correction = np.clip(estimate - base, -32, 32) * weight
    field[:, :, 0] = np.clip(light + correction, 0, 100)
    repaired = rgb.copy()
    repaired[mask > 0] = models.pixels(cv.cvtColor(field, cv.COLOR_Lab2RGB) * 255)[
        mask > 0
    ]
    return repaired


def scratch_mask(rgb, rows, protected, reasons=None, advisories=None):
    """Only promote high confidence linear defects away from faces and writing."""
    y = assess.gray(assess.small(rgb, 1024))
    h, w = y.shape
    padded = cv.copyMakeBorder(y, 0, (-h) % 16, 0, (-w) % 16, cv.BORDER_REFLECT)
    net = models.session("scratch")
    prediction = net.run(
        None,
        {net.get_inputs()[0].name: (padded.astype(np.float32) / 127.5 - 1)[None, None]},
    )[0][0, 0, :h, :w]
    rotated = net.run(
        None,
        {
            net.get_inputs()[0].name: np.rot90(padded.astype(np.float32) / 127.5 - 1)[
                None, None
            ]
        },
    )[0][0, 0]
    prediction = np.maximum(prediction, np.rot90(rotated, -1)[:h, :w])
    if prediction.shape != y.shape or not np.isfinite(prediction).all():
        raise ValueError("Invalid scratch map")
    blocked = protected.copy()
    for x, t, u, v, *_ in rows:
        cv.rectangle(
            blocked,
            (int(x - u * 0.23), int(t - v * 0.35)),
            (int(x + 1.23 * u), int(t + 1.23 * v)),
            255,
            -1,
        )
    blocked = cv.resize(blocked, (w, h), interpolation=cv.INTER_AREA)
    mask = np.zeros_like(y)
    count, labels, stats, _ = cv.connectedComponentsWithStats(
        (prediction > 0.55).astype(np.uint8)
    )
    review = []
    urgent = False
    residual = cv.absdiff(y, cv.medianBlur(y, 9))
    for i, (x, t, u, v, size) in enumerate(stats[1:], 1):
        if size < 3:
            continue
        sl = np.s_[t : t + v, x : x + u]
        selection = labels[sl] == i
        if prediction[sl][selection].max() < 0.9:
            continue
        if (
            blocked[sl][selection].any()
            or size > max(u, v) * 7
            or max(u, v) > min(w, h) * 0.65
            or size > y.size * 0.003
        ):
            urgent |= bool(
                blocked[sl][selection].any()
                or max(u, v) > min(w, h) * 0.1
                or size > y.size * 0.0006
                or (residual[sl][selection] > 20).sum() >= 10
            )
            review.append(
                [
                    round(float(a * b))
                    for a, b in zip(
                        (x, t, u, v), (rgb.shape[1] / w, rgb.shape[0] / h) * 2
                    )
                ]
            )
            continue
        if max(u, v) >= 8 and size <= max(u, v) * 5 and min(u, v) < max(u, v) * 0.55:
            mask[sl][selection] = 255
    if review:
        if reasons is not None:
            (reasons if urgent or advisories is None else advisories).append(
                "possible complex damage"
            )
        if models.audit.get() is not None:
            models.audit.get()["damage_boxes"] = review[:20]
        assess.log("Review possible damage boxes x y width height", review[:20])
    # Require visible ridge evidence. Follow connected extreme pixels
    # to bridge small gaps left by either orientation of the detector.
    residual = cv.absdiff(y, cv.medianBlur(y, 9))
    near = cv.dilate(mask, np.ones((5, 5), np.uint8)) > 0
    evidence = (residual > 22) & ((y > 210) | (y < 42))
    strict = (residual > 15) & (prediction > 0.92)
    mask = np.where(near & (evidence | strict), 255, 0).astype(np.uint8)
    count, components, stats, _ = cv.connectedComponentsWithStats(
        (evidence & (blocked == 0)).astype(np.uint8)
    )
    for n in np.unique(components[mask > 0]):
        if n == 0:
            continue
        x, t, u, v, size = stats[n]
        if max(u, v) < 16 or size > max(u, v) * 4 or size > y.size * 0.004:
            continue
        sl = np.s_[t : t + v, x : x + u]
        selected = components[sl] == n
        if (
            near[sl][selected].mean() > 0.24
            and min(cv.minAreaRect(cv.findNonZero(selected.astype(np.uint8)))[1]) < 6
        ):
            mask[sl][selected] = 255
    # Long ridges can intersect a seam and get rejected as one large blob.
    # Only reconnect near-white lines corroborated by the probability map.
    ridge = (y > 235) & (residual > 25) & (blocked == 0)
    lines = cv.HoughLinesP(
        ridge.astype(np.uint8), 1, np.pi / 360, 32, minLineLength=42, maxLineGap=5
    )
    if lines is not None:
        for x1, y1, x2, y2 in lines.reshape(-1, 4)[:64]:
            line = np.zeros_like(mask)
            cv.line(line, (x1, y1), (x2, y2), 1, 3)
            pts = (line > 0) & ridge
            if (
                pts.sum() > 40
                and (prediction[pts] > 0.45).mean() > 0.25
                and not blocked[line > 0].any()
            ):
                mask[pts] = 255
    # Bridge short interruptions only along corroborated ridges, never across people or text.
    for kernel in (
        np.ones((7, 1), np.uint8),
        np.ones((1, 7), np.uint8),
        np.eye(7, dtype=np.uint8),
        np.fliplr(np.eye(7, dtype=np.uint8)).copy(),
    ):
        close = cv.morphologyEx(mask, cv.MORPH_CLOSE, kernel)
        match = (close > 0) & (blocked == 0) & (prediction > 0.65) & (residual > 12)
        mask[match] = 255
    if mask.mean() > 255 * 0.008:
        if reasons is not None:
            reasons.append("extensive predicted damage")
        assess.log("Extensive predicted damage, manual selection required")
        mask.fill(0)
    mask = cv.resize(mask, rgb.shape[1::-1], interpolation=cv.INTER_NEAREST)
    mask[protected > 0] = 0
    for x, t, u, v, *_ in rows:
        cv.rectangle(
            mask,
            (int(x - u * 0.23), int(t - v * 0.35)),
            (int(x + 1.23 * u), int(t + 1.23 * v)),
            0,
            -1,
        )
    if reasons is not None and mask.mean() > 0.35:
        reasons.append("extensive scratch repair")
    assess.log("Learned scratch pixels", cv.countNonZero(mask))
    return mask


def mend(rgb, mask):
    """Compare two neighborhood repairs inside the mask, preserving everything outside."""
    a = cv.inpaint(rgb, mask, 3, cv.INPAINT_TELEA)
    b = cv.inpaint(rgb, mask, 4, cv.INPAINT_NS)

    def residual(image):
        y = assess.gray(image).astype(np.float32)
        return cv.blur(abs(cv.Laplacian(y, cv.CV_32F)), (5, 5))

    use = (residual(b) + 1 < residual(a)) & (mask > 0)
    a[use] = b[use]
    return a


def reconstruct(rgb, mask):
    """Use global structure plus overlapping LaMa patches along long tears."""
    output = finish.repair_regions(rgb, mask, models.repair)
    x, y, w, h = cv.boundingRect(mask)
    if max(w, h) <= 620:
        return output
    # Refine only connected defects large enough to have been downscaled.
    count, labels, stats, _ = cv.connectedComponentsWithStats(
        (mask > 0).astype(np.uint8)
    )
    large = np.zeros(count, bool)
    large[1:] = stats[1:, 2:4].max(axis=1) > 620
    if not large.any():
        return output
    net = models.session("lama")
    for top in range(y, y + h, 320):
        for left in range(x, x + w, 320):
            region = np.s_[max(0, top - 80) : top + 400, max(0, left - 80) : left + 400]
            local = large[labels[region]]
            if not local.any() or local.mean() > 0.25:
                continue
            patch = rgb[region].copy()
            tile = models.repair(patch, mask[region], net)
            target = output[region]
            H, W = local.shape
            yy, xx = np.ogrid[:H, :W]
            weight = (
                np.clip(
                    np.minimum(np.minimum(xx, W - 1 - xx), np.minimum(yy, H - 1 - yy))
                    / 70,
                    0,
                    1,
                )
                * local
                * 0.7
            )
            target[:] = models.pixels(
                target * (1 - weight[:, :, None]) + tile * weight[:, :, None]
            )
    return output
