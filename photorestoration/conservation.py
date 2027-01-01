"""Regional measurements. These checks do not establish historical accuracy."""

import cv2 as cv
import numpy as np
from . import assess, models


def print_type(rgb, protected=None):
    from .scene import lab

    field = lab(assess.small(rgb, 420))
    h, w = field.shape[:2]
    l = field[:, :, 0]
    valid = (l > 7) & (l < 96)
    if min(h, w) > 40:
        valid[: h // 22] = valid[-(h // 22) :] = False
        valid[:, : w // 22] = valid[:, -(w // 22) :] = False
    if protected is not None:
        valid &= cv.resize(protected, (w, h), interpolation=cv.INTER_AREA) == 0
    m = field[valid]
    if len(m) < 32:
        return "uncertain", "low"
    center = np.median(m[:, 1:], axis=0)
    spread = np.linalg.norm(m[:, 1:] - center, axis=1)
    bins = (m[:, 0] // 4).astype(int)
    residual = np.zeros(len(m))
    for i in np.unique(bins):
        idx = bins == i
        ab = m[idx, 1:]
        residual[idx] = np.linalg.norm(ab - np.median(ab, axis=0), axis=1)
    p80, p98 = np.percentile(spread, [80, 98])
    r90, r99 = np.percentile(residual, [90, 99])
    if p98 < 3 and np.linalg.norm(center) < 3:
        return "mono", "high"
    if p80 < 5 and p98 > 16 and (r99 > 15 or (m[:, 2] < -8).mean() > 0.02 or p98 > 40):
        return "hand", "medium"
    if r90 < 3.6 and r99 < 9:
        if center[1] > 3 and center[0] > -3 and (m[:, 2] > -3).mean() > 0.96:
            return "sepia", "high"
        if np.linalg.norm(center) < 4 and p98 < 6:
            return "mono", "medium"
        return "uncertain", "low"
    if r90 < 6 and p80 < 9:
        return "uncertain", "low"
    return ("faded", "medium") if p80 < 16 else ("color", "high")


def recover(rgb, protected):
    """Transfer only local detail from surviving channels near clipping."""
    y = assess.gray(rgb).astype(np.float32)
    zone = np.clip((abs(y - 127) - 78) / 37, 0, 1)
    zone[protected > 0] = 0
    smooth = cv.GaussianBlur(y, (5, 5), 1)
    base = smooth - cv.GaussianBlur(smooth, (0, 0), 4)
    best = base.copy()
    for plane in cv.split(rgb):
        low = cv.GaussianBlur(plane.astype(np.float32), (5, 5), 1)
        detail = low - cv.GaussianBlur(low, (0, 0), 4)
        use = (
            (low > 4)
            & (low < 251)
            & (abs(detail) > abs(best) + 1)
            & (detail * base >= 0)
        )
        best[use] = detail[use]
    delta = zone * np.clip(best - base, -10, 10) * 0.65
    return models.pixels(rgb + delta[:, :, None]), int((abs(delta) > 0.5).sum())


def repair(before, proposal, mask, a, label, alternative=None, automatic=False):
    """Compare texture inside and adjacent to a selection, before tone edits."""
    inside = mask > 0
    rim = (cv.dilate(mask, np.ones((7, 7), np.uint8)) > 0) & ~inside
    edge = inside & (cv.erode(mask, None) == 0)
    if not inside.any() or not rim.any():
        return before

    def score(pic):
        gray = assess.gray(pic).astype(np.float32)
        high = abs(gray - cv.GaussianBlur(gray, (5, 5), 1))
        seam = float(high[edge].mean()) if edge.any() else 0
        grain = abs(float(high[inside].mean() - high[rim].mean()))
        ridge = float((high[inside] > 20).mean())
        return round(seam + grain * 0.45 + 10 * ridge, 3)

    base = score(before)
    candidates = [(score(proposal), label, proposal)]
    if alternative is not None:
        candidates.append(
            (
                score(alternative),
                "donor patch" if a.patch else "local fill",
                alternative,
            )
        )
    if a.thorough and not automatic and inside.sum() > 100 and not a.patch:
        from .inspection import grain

        textured = grain(before, proposal, inside, rim)
        if textured is not proposal:
            candidates.append((score(textured), label + " with grain", textured))
    cost, name, out = min(candidates, key=lambda t: t[0])
    if np.any(cv.absdiff(before, out)[~inside]):
        raise ValueError("Repair changed unselected pixels")
    if cost > base + 1 or cost > 16:
        a.reasons.append("residual repair seam")
    if automatic and cost >= base:
        out, name = before, "unchanged"
    a.stages.setdefault("repairs", []).append(
        dict(
            stage=label,
            pixels=int(inside.sum()),
            before=base,
            after=cost if out is not before else base,
            selected=name,
            candidates=[(n, s) for s, n, _ in candidates],
        )
    )
    return out


def face_test(source, result, guard):
    if not guard.all_rows:
        return True, 0
    aligned = cv.resize(result, source.shape[1::-1], interpolation=cv.INTER_AREA)
    if guard.rows and not guard.compare(aligned)[0]:
        return False, 0
    found = assess.detect(aligned)
    missed = 0
    for row in guard.all_rows:
        x, y, w, h = row[:4]
        if not any(
            abs(u + 0.5 * s - x - 0.5 * w) < 0.38 * w
            and abs(v + 0.5 * t - y - 0.5 * h) < 0.38 * h
            for u, v, s, t, *_ in found
        ):
            missed += 1
        radius = max(3, int(w * 0.13))
        for px, py in zip(row[4:14:2], row[5:14:2]):
            area = np.s_[
                max(0, int(py) - radius) : int(py) + radius,
                max(0, int(px) - radius) : int(px) + radius,
            ]
            if not source[area].size:
                continue

            def edges(pic):
                y = assess.gray(pic[area])
                return cv.Sobel(y, cv.CV_32F, 1, 0), cv.Sobel(y, cv.CV_32F, 0, 1)

            u, v = map(lambda z: np.stack(edges(z)).flatten(), (source, aligned))
            if u.std() > 12 and (
                u @ v / max(1, np.linalg.norm(u) * np.linalg.norm(v)) < 0.68
                or not 0.43 < v.std() / u.std() < 2.15
            ):
                return False, missed
    return True, missed


def soften(source, pic, rows, amount):
    target = cv.resize(source, pic.shape[1::-1], interpolation=cv.INTER_LANCZOS4)
    mask = np.zeros(source.shape[:2], np.float32)
    for x, y, w, h, *_ in rows:
        cv.ellipse(
            mask,
            (int(x + w / 2), int(y + h / 2)),
            (int(w * 0.73), int(h * 0.78)),
            0,
            0,
            360,
            1,
            -1,
        )
    m = (
        cv.resize(
            cv.GaussianBlur(mask, (0, 0), max(3, min(mask.shape) / 100)),
            pic.shape[1::-1],
        )
        * amount
    )
    out = models.pixels(pic * (1 - m[:, :, None]) + target * m[:, :, None])
    return out


def measure(pic):
    y = assess.gray(assess.small(pic, 800))
    return dict(
        span=round(float(np.ptp(np.percentile(y, [2, 98]))), 2),
        clipped=round(float(((y < 2) | (y > 253)).mean()), 5),
        edge_energy=round(float(cv.Laplacian(y, cv.CV_32F).var()), 2),
    )


def prepare16(samples):
    """Map high-depth monochrome prints in floating point before model quantization."""
    gray = samples.astype(np.float32) / 257
    low, high = np.percentile(gray[::2, ::2], [0.1, 99.9])
    if 1 < high - low < 220:
        mapped = (gray - low) * (247 / (high - low)) + 4
        gray += np.clip(mapped - gray, -24, 24) * 0.65
    return models.pixels(gray)


def donor(rgb, mask, dx, dy):
    """Copy a user-selected intact texture into a missing strip, matching local levels."""
    y, x = np.nonzero(mask)
    h, w = mask.shape
    if (
        (x + dx).min() < 0
        or (x + dx).max() >= w
        or (y + dy).min() < 0
        or (y + dy).max() >= h
        or mask[y + dy, x + dx].any()
    ):
        raise ValueError("Choose an intact donor within the same photograph")
    halo = cv.dilate(mask, np.ones((9, 9), np.uint8)) > 0
    v, u = np.nonzero(halo & (mask == 0))
    valid = (v + dy >= 0) & (v + dy < h) & (u + dx >= 0) & (u + dx < w)
    v, u = v[valid], u[valid]
    valid = mask[v + dy, u + dx] == 0
    v, u = v[valid], u[valid]
    if len(v) < 8:
        raise ValueError("Insufficient context around patch")
    difference = rgb[v, u].astype(np.float32) - rgb[v + dy, u + dx]
    offset = np.median(difference, axis=0)
    if np.median(abs(difference - offset)) > 24:
        raise ValueError("Donor context mismatch")
    out = rgb.copy()
    out[y, x] = models.pixels(rgb[y + dy, x + dx] + np.clip(offset, -18, 18))
    return out
