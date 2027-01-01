"""Keep inferred chroma separate from the scan's protected detail."""

import cv2 as cv
import numpy as np
from .scene import lab, render


def detail(original, candidate, mask):
    """Blend luminance only at automatically protected regions."""
    field = lab(candidate)
    light = lab(original)[:, :, 0]
    soft = cv.GaussianBlur(mask.astype(np.float32), (0, 0), 5)
    field[:, :, 0] += soft * (light - field[:, :, 0])
    return render(field)


def clean_dust(y):
    # Isolated flecks on smooth pale stock. Avoid connected lines and dark edges.
    base = cv.medianBlur(y, 17)
    delta = cv.absdiff(y, base)
    n, labels, stats, _ = cv.connectedComponentsWithStats((delta > 6).astype("uint8"))
    widths, heights, areas = stats[:, 2:].T
    allowed = (widths <= 20) & (heights <= 20) & (areas <= 180)
    allowed[0] = False
    smooth = cv.erode(base, np.ones((11, 11), np.uint8)) > 175
    keep = (allowed[labels] & smooth) | (
        (base > 249)
        & (y > 171)
        & smooth
        & (cv.erode(base, np.ones((23, 23), np.uint8)) > 247)
    )
    cleaned = np.where(keep, base, y)
    return np.where(
        smooth & (delta <= 6), cv.addWeighted(cleaned, 0.55, base, 0.45, 0), cleaned
    )


def apply(rgb, guide):
    """Luminance-aware feathered Lab swatches in oriented image coordinates."""
    field = lab(rgb)
    l = field[:, :, 0]
    ab = field[:, :, 1:]
    h, w = l.shape
    validate(guide, (w, h))
    if guide.get("dust"):
        l[:] = clean_dust(np.rint(l * 2.55).astype("uint8")) / 2.55
    if guide.get("fabric"):
        fabric_dust(l, guide["fabric"])
    if guide.get("faded"):
        low, high = np.percentile(l, [1, 99.6])
        if high - low > 15:
            l[:] = np.clip(0.2 * l + 0.8 * (8 + 85 * (l - low) / (high - low)), 2, 99)
            l[:] += 0.32 * (l - cv.GaussianBlur(l, (0, 0), 12))
    retain = float(guide.get("retain", 0.7))
    ab[:] = cv.GaussianBlur(ab, (0, 0), 4) * retain
    for a, b, weight, blur, points in guide["regions"]:
        mask = np.zeros((h, w), np.uint8)
        if len(points) == 4:
            cv.ellipse(mask, tuple(points[:2]), tuple(points[2:]), 0, 0, 360, 255, -1)
        else:
            cv.fillPoly(mask, [np.array(points, np.int32).reshape(-1, 2)], 255)
        x, y, r, t = cv.boundingRect(mask)
        pad = blur * 4
        sl = np.s_[max(0, y - pad) : y + t + pad, max(0, x - pad) : x + r + pad]
        m = cv.GaussianBlur(mask[sl].astype(np.float32), (0, 0), blur) * (weight / 255)
        ab[sl] += m[:, :, None] * (np.array([a, b], np.float32) - ab[sl])
    ab[:] *= np.minimum(1, np.minimum(l / 15, (100 - l) / 12)).clip(0, 1)[:, :, None]
    return render(field)


def fabric_dust(l, polygon):
    """Limit bright speck removal to a reviewed area of dark fabric."""
    mask = np.zeros(l.shape, np.uint8)
    cv.fillPoly(mask, [np.asarray(polygon, np.int32).reshape(-1, 2)], 255)
    y = np.rint(l.clip(0, 100) * 2.55).astype(np.uint8)
    median = cv.medianBlur(y, 23)
    _, labels, stats, _ = cv.connectedComponentsWithStats(
        (cv.subtract(y, median) > 22).astype(np.uint8)
    )
    good = (stats[:, 2] < 26) & (stats[:, 3] < 34) & (stats[:, 4] < 390)
    good[0] = False
    select = (good[labels] & (mask > 0) & (median < 160)).astype(np.uint8)
    out = cv.dilate(select, np.ones((5, 5), np.uint8))
    amount = cv.GaussianBlur(out.astype(np.float32), (0, 0), 1.3)
    l += (mask > 0) * amount * (median / 2.55 - l)


def validate(plan, size):
    """Check per-photo coordinates before applying any local corrections."""
    import math

    def number(x):
        return type(x) in (int, float) and math.isfinite(x)

    def shape(points, ellipse=False):
        if (
            not isinstance(points, list)
            or len(points) % 2
            or not 4 <= len(points) <= 4096
        ):
            raise ValueError("Expected ellipse or polygon coordinates")
        if any(
            type(v) is not int or not 0 <= v <= size[i % 2]
            for i, v in enumerate(points)
        ):
            raise ValueError("Guide coordinates outside image")
        if len(points) == 4:
            if (
                not ellipse
                or min(points[2:]) <= 0
                or any(points[i] >= size[i] for i in (0, 1))
            ):
                raise ValueError("Invalid ellipse or missing polygon")
        elif cv.contourArea(np.array(points, np.int32).reshape(-1, 2)) == 0:
            raise ValueError("Empty polygon")

    if not isinstance(plan, dict) or plan.keys() - {
        "size",
        "regions",
        "dust",
        "fabric",
        "faded",
        "retain",
    }:
        raise ValueError("Invalid guide fields")
    if plan.get("size") != list(size):
        raise ValueError("Check guide dimensions")
    if any(type(plan.get(k, False)) is not bool for k in ("dust", "faded")):
        raise ValueError("Use boolean dust and faded options")
    if "fabric" in plan:
        shape(plan["fabric"])
    if not number(plan.get("retain", 0.7)) or not 0 <= plan.get("retain", 0.7) <= 1:
        raise ValueError("Invalid retained color fraction")
    regions = plan.get("regions")
    if not isinstance(regions, list) or len(regions) > 128:
        raise ValueError("Expected a list of up to 128 regions")
    for row in regions:
        if not isinstance(row, list) or len(row) != 5 or not all(map(number, row[:4])):
            raise ValueError("Invalid guide region")
        a, b, weight, blur, points = row
        if (
            not 0 <= weight <= 1
            or type(blur) is not int
            or not 1 <= blur <= 100
            or max(abs(a), abs(b)) > 60
        ):
            raise ValueError("Invalid regional color")
        shape(points, True)


def skin_spill(rgb, rows, reasons):
    """Dampen isolated blue/cyan contamination only with local evidence."""
    from .scene import masks_for_faces

    if not len(rows):
        return rgb
    field = lab(rgb)
    light = field[:, :, 0]
    ab = field[:, :, 1:]
    changed = False
    for row in rows:
        region = masks_for_faces(light.shape, [row]) & (light > 18) & (light < 92)
        cool = region & (ab[:, :, 1] < -6)
        if cool.sum() < max(8, region.sum() * 0.015):
            continue
        reasons.append("cool face color")
        reference = (
            region
            & (ab[:, :, 1] > 2)
            & (ab[:, :, 1] < 25)
            & (ab[:, :, 0] > 1)
            & (ab[:, :, 0] < 24)
        )
        if reference.sum() < max(24, region.sum() * 0.4):
            continue
        target = np.median(ab[reference], axis=0)
        amount = cv.GaussianBlur(cool.astype(np.float32), (0, 0), 2)
        ab[cool] += (target - ab[cool]) * (0.8 * amount[cool, None])
        changed = True
    return render(field) if changed else rgb
