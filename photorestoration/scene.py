"""Local color decisions. All maps and candidates stay in memory."""

import sys, subprocess, os
from pathlib import Path
import cv2 as cv
import numpy as np
from . import assess, models, finish


def lab(rgb):
    return cv.cvtColor(rgb.astype(np.float32) / 255, cv.COLOR_RGB2Lab)


def render(field):
    return models.pixels(cv.cvtColor(field, cv.COLOR_Lab2RGB) * 255)


def length(ab):
    return np.hypot(ab[:, :, 0], ab[:, :, 1])


def classify(rgb):
    from .conservation import print_type

    return print_type(rgb)[0]


def subjects(rgb):
    """Apple Vision when available, with a portable contour fallback."""
    h, w = rgb.shape[:2]
    labels = np.zeros((h, w), np.uint8)
    if (
        sys.platform == "darwin"
        and os.getenv("PHOTO_VISION", "1") != "0"
        and Path("/usr/bin/swift").exists()
    ):
        try:
            png = cv.imencode(".png", cv.cvtColor(rgb, cv.COLOR_RGB2BGR))[1]
            proc = subprocess.run(
                ["/usr/bin/swift", str(Path(__file__).with_name("subjects.swift"))],
                input=png.tobytes(),
                capture_output=True,
                timeout=35,
            )
            if proc.returncode == 0 and proc.stdout.startswith(b"P5"):
                mask = cv.imdecode(
                    np.frombuffer(proc.stdout, np.uint8), cv.IMREAD_GRAYSCALE
                )
                if mask is not None and mask.any():
                    labels = cv.resize(mask, (w, h), interpolation=cv.INTER_NEAREST)
                    assess.log(
                        "Apple Vision foreground instances",
                        len(np.unique(labels[labels > 0])),
                    )
        except (OSError, subprocess.TimeoutExpired, cv.error):
            pass
    if not labels.any():
        assess.log("Using portable contour regions")
    gray = cv.GaussianBlur(assess.gray(rgb), (5, 5), 1)
    edges = cv.morphologyEx(
        cv.Canny(gray, 28, 75), cv.MORPH_CLOSE, np.ones((5, 5), np.uint8)
    )
    contours = cv.findContours(edges, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)[0]
    masks = []
    for n in np.unique(labels[labels > 0]):
        masks.append(labels == n)
    regions = np.zeros_like(labels)
    for c in sorted(contours, key=cv.contourArea, reverse=True)[:40]:
        if 0.008 * h * w < cv.contourArea(c) < 0.55 * h * w:
            regions.fill(0)
            cv.drawContours(regions, [c], -1, 1, -1)
            masks.append(regions > 0)
        if len(masks) >= 16:
            break
    return masks


def masks_for_faces(shape, rows):
    m = np.zeros(shape, np.uint8)
    for x, y, w, h, *_ in rows:
        cv.ellipse(
            m,
            (int(x + w * 0.5), int(y + h * 0.53)),
            (max(1, int(w * 0.39)), max(1, int(h * 0.42))),
            0,
            0,
            360,
            1,
            -1,
        )
    return m.astype(bool)


def inspect(field, face):
    """Penalty map for candidate ranking and measurable review flags."""
    light = field[:, :, 0]
    ab = field[:, :, 1:]
    mag = length(ab)
    mid = (light > 16) & (light < 89)
    weak = (mag < 4) & mid
    extreme = mag > 68
    paper = (light > 94) | (light < 6)
    smooth = np.abs(cv.Laplacian(light, cv.CV_32F)) < 3
    diff = length(ab - cv.blur(ab, (7, 7)))
    bleed = (diff > 5) & smooth
    # Penalize obvious chromatic outliers without prescribing a complexion.
    skin = face & mid
    odd = skin & ((ab[:, :, 0] < -2) | (ab[:, :, 1] < -4) | (mag > 29) | (mag < 3))
    penalty = (
        weak.astype(np.float32) * 0.45
        + extreme * 3
        + bleed * 2
        + odd * 4
        + paper * np.maximum(mag - 6, 0) * 0.12
    )
    if mid.any():
        tint = np.mean(ab[mid], axis=0)
        cast = max(0.0, float(np.linalg.norm(tint)) - 8)
    else:
        cast = 0.0
    details = dict(
        weak=weak.mean(),
        extreme=extreme.mean(),
        bleed=bleed.mean(),
        face=odd.sum() / max(1, skin.sum()),
        cast=cast,
    )
    return (
        penalty,
        float(penalty.mean() + 0.045 * cast + 0.45 * details["face"]),
        details,
    )


def audit(rgb, faces, report=None):
    reduced = assess.small(rgb, 768)
    ratio = reduced.shape[0] / rgb.shape[0]
    face = masks_for_faces(
        reduced.shape[:2], [np.asarray(row[:4]) * ratio for row in faces]
    )
    _, _, d = inspect(lab(reduced), face)
    if report is not None:
        report["color_metrics"] = {k: round(float(v), 4) for k, v in d.items()}
        report["severe_cast"] = bool(d["cast"] > 12)
        if d["bleed"] > 0.025:
            # Distinguish a legitimate chroma edge beside a luminance edge
            # from unexplained spill on an otherwise even surface.
            data = lab(reduced)
            pixels = data[:, :, 1:]
            light = data[:, :, 0]
            aligned = (
                cv.dilate(
                    cv.Canny(assess.gray(reduced), 28, 70), np.ones((5, 5), np.uint8)
                )
                > 0
            )
            drift = (length(pixels - cv.blur(pixels, (7, 7))) > 5) & (
                abs(cv.Laplacian(light, cv.CV_32F)) < 3
            )
            report["unaligned_spill"] = round(float((drift & ~aligned).mean()), 5)
            report["face_spill"] = bool(
                (drift & face & ~aligned).sum() > max(5, face.sum() * 0.015)
            )
    flags = [
        k
        for k, v in dict(
            weak=0.48, extreme=0.12, bleed=0.025, face=0.18, cast=6
        ).items()
        if d[k] > v
    ]
    assess.log(
        "Color review",
        {k: round(float(v), 3) for k, v in d.items()},
        "check " + ",".join(flags) if flags else "within screening thresholds",
    )
    return flags


def guided(light, ab, radius):
    """Local linear guided filter, using full resolution L* as the guide."""
    size = (2 * radius + 1,) * 2
    mean = cv.blur(light, size)
    var = cv.blur(light * light, size) - mean * mean
    out = np.empty_like(ab)
    for i in range(2):
        a = ab[:, :, i]
        base = cv.blur(a, size)
        slope = (cv.blur(light * a, size) - mean * base) / (np.maximum(var, 0) + 12)
        out[:, :, i] = cv.blur(slope, size) * light + cv.blur(base - slope * mean, size)
    return out


def refine(light, ab):
    h, w = light.shape
    result = cv.resize(ab, (w, h), interpolation=cv.INTER_CUBIC)
    r = min(16, max(2, round(max(w, h) / 440)))
    # Each band includes both box filter halos.
    previous = None
    for y in range(0, h, 512):
        top = max(0, y - 2 * r)
        bottom = min(h, y + 512 + 2 * r)
        crop = result[top:bottom].copy()
        if previous is not None:
            crop[: y - top] = previous
        previous = crop[max(0, y + 512 - top - 2 * r) : y + 512 - top].copy()
        result[y : y + 512] = guided(light[top:bottom], crop, r)[
            y - top : y + 512 - top
        ]
    return result


def compare(rgb, rows, model, report=None):
    small = assess.small(rgb, 896)
    h, w = small.shape[:2]
    scale = np.float32([w / rgb.shape[1], h / rgb.shape[0]] * 2)
    boxes = [np.asarray(row[:4]) * scale for row in rows]
    face = masks_for_faces((h, w), boxes)
    from . import workers, runtime
    from concurrent.futures import ThreadPoolExecutor

    pending = None
    if (
        model == "auto"
        and sys.platform == "darwin"
        and os.getenv("PHOTO_OVERLAP") != "0"
        and not workers.pressure()
    ):
        pool = ThreadPoolExecutor(max_workers=1)
        pending = pool.submit(subjects, small)
        pool.shutdown(wait=False)
    regions = [] if pending else subjects(small)
    regions.extend(masks_for_faces((h, w), [r]) for r in boxes[:12])
    names = (
        [model]
        if model not in ("auto", "adaptive")
        else [
            n
            for n in ("ddcolor", "artistic", "deoldify", "color")
            if models.filename(n).is_file()
        ]
    )
    if not names:
        raise ValueError("Install a local color model before rendering")
    trials = []
    for name in names:
        with runtime.phase("infer_" + name):
            inferred = lab(models.colorize(small, name))
        penalty, score, metrics = inspect(inferred, face)
        assess.log("Color candidate", name, "penalty", round(score, 4))
        trials.append((score, name, inferred[:, :, 1:].copy(), penalty))
        if model == "adaptive" and len(trials) == 2 and len(names) > 2:
            # Early exit only for low-risk, mutually consistent predictions.
            delta = length(trials[0][2] - trials[1][2])
            if (
                max(t[0] for t in trials) < 0.18
                and metrics["cast"] < 1
                and metrics["face"] < 0.03
                and metrics["bleed"] < 0.01
                and np.percentile(delta, 95) < 10
                and all(delta[r].mean() < 6 for r in regions if r.any())
            ):
                if report is not None:
                    report["color_early_exit"] = True
                break
    # Avoid rewarding a washed-out candidate just because the scene is
    # dominated by a colorful object. Look for cross-model agreement.
    if len(trials) > 1:
        consensus = np.median(np.stack([item[2] for item in trials]), axis=0)
        ranked = []
        for score, name, candidate, cost in trials:
            distance = length(candidate - consensus)
            adjusted = np.minimum(cost, 0.6) + 0.025 * distance
            adjusted_score = (
                float(adjusted.mean())
                + 0.04 * min(score, 1)
                + (0.055 if name in ("color", "deoldify") else 0)
            )
            ranked.append((adjusted_score, name, candidate, adjusted))
        trials = ranked
    trials.sort(key=lambda item: item[0])
    score, name, ab, _ = trials[0]
    ab = ab.copy()
    if report is not None:
        report["color_models"] = [item[1] for item in trials]
        report["selected_color"] = name
        report["subject_disagreement"] = False
    if pending:
        regions = pending.result() + regions
    switches = 0
    for region in regions:
        if region.sum() < 48:
            continue
        if report is not None and len(trials) > 1:
            medians = np.stack([np.median(t[2][region], axis=0) for t in trials])
            if np.max(np.linalg.norm(medians - medians[0], axis=1)) > 32:
                report["subject_disagreement"] = True
        costs = [
            float(cost[region].mean()) + 0.25 * global_cost
            for global_cost, _, _, cost in trials
        ]
        winner = int(np.argmin(costs))
        if costs[winner] + 0.09 < costs[0]:
            weight = cv.GaussianBlur(region.astype(np.float32), (0, 0), 2)[:, :, None]
            ab += (trials[winner][2] - ab) * weight
            switches += 1
    if report is not None:
        report["region_switches"] = switches
    assess.log("Selected color", name, "region switches", switches)
    # Re-evaluate overlapping parts of large originals. Limit local changes
    # to compatible hues to keep adjacent regions consistent.
    H, W = rgb.shape[:2]
    if max(H, W) > 850 and min(H, W) >= 220 and name != "blend":
        net = models.session("color" if name == "tiny" else name)
        total = np.zeros_like(ab)
        weights = np.zeros((h, w), np.float32)
        for y0, y1 in [(0, int(h * 0.64)), (int(h * 0.36), h)]:
            for x0, x1 in [(0, int(w * 0.64)), (int(w * 0.36), w)]:
                runtime.checkpoint()
                tile = rgb[
                    round(y0 * H / h) : round(y1 * H / h),
                    round(x0 * W / w) : round(x1 * W / w),
                ]
                local = lab(
                    models.colorize(
                        cv.resize(
                            tile, (x1 - x0, y1 - y0), interpolation=cv.INTER_AREA
                        ),
                        name,
                        net,
                    )
                )[:, :, 1:]
                region = np.s_[y0:y1, x0:x1]
                local -= np.clip(
                    np.median((local - ab[region])[::4, ::4], axis=(0, 1)), -6, 6
                )
                weight = cv.createHanningWindow((x1 - x0, y1 - y0), cv.CV_32F)
                weight *= np.clip(1 - length(local - ab[region]) / 24, 0, 1)
                total[region] += local * weight[:, :, None]
                weights[region] += weight
        ab += (
            0.36
            * (total - weights[:, :, None] * ab)
            / np.maximum(1, weights[:, :, None])
        )
        assess.log("Refined four overlapping color tiles")
    return ab


def restore(rgb, rows, kind, model, strength, report=None):
    field = lab(rgb)
    light = field[:, :, 0]
    ab = field[:, :, 1:]
    if kind == "uncertain":
        return rgb
    if kind in ("color", "faded", "hand"):
        assess.log("Retaining surviving color", kind)
        if kind == "faded":
            # A weak white-point correction, bounded to avoid neutralizing warm light.
            white = ab[(light > 82) & (length(ab) < 18)]
            if len(white) > 100:
                ab -= np.clip(np.median(white, axis=0), -5, 5) * 0.7
            ab *= 1.18
        return finish.vibrance(render(field), rows, strength)
    ab[:] = refine(light, compare(rgb, rows, model, report))
    sample = ab[::4, ::4]
    cast = np.median(sample.reshape(-1, 2), axis=0)
    if cast[0] > 0 and cast[1] > 8 and (sample[:, :, 1] > 4).mean() > 0.7:
        ab -= np.clip(cast, -7, 10) * 0.48
        assess.log("Reduced widespread yellow cast")
    for x, y, w, h, *_ in rows:
        l, t = max(0, int(x)), max(0, int(y))
        r, b = min(rgb.shape[1], int(x + w)), min(rgb.shape[0], int(y + h))
        if r <= l or b <= t:
            continue
        yy, xx = np.ogrid[t:b, l:r]
        weight = np.clip(
            (
                1
                - ((xx - x - w * 0.5) / (0.44 * w)) ** 2
                - ((yy - y - h * 0.54) / (0.47 * h)) ** 2
            )
            * 2,
            0,
            1,
        )
        patch = ab[t:b, l:r]
        L = light[t:b, l:r]
        weight *= np.clip((L - 12) / 18, 0, 1) * np.clip((94 - L) / 12, 0, 1)
        # Correct only near-neutral or implausibly green/blue midtones.
        weight *= np.maximum(
            np.clip((7 - length(patch)) / 7, 0, 1),
            np.clip(-patch.min(axis=2) / 6, 0, 1),
        )
        plausible = (
            (patch[:, :, 0] > 1)
            & (patch[:, :, 1] > 0)
            & (length(patch) < 28)
            & (L > 20)
            & (L < 85)
        )
        if plausible.sum() >= 16:
            patch += (
                (np.median(patch[plausible], axis=0) - patch)
                * weight[:, :, None]
                * 0.72
            )
    result = finish.normalize(render(field), rows, light, adaptive=True)
    result = finish.vibrance(result, rows, strength)
    audit_report = {}
    flags = audit(result, rows, audit_report)
    if audit_report["severe_cast"]:
        candidate = lab(result)
        chroma = candidate[:, :, 1:]
        offset = np.median(chroma[::4, ::4], axis=(0, 1))
        if np.linalg.norm(offset) > 14:
            # Test a bounded correction only on inferred hues that share this cast.
            mask = masks_for_faces(result.shape[:2], rows)
            aligned = (chroma @ offset) > 0
            weight = np.clip(length(chroma) / 14, 0, 1) * (aligned & ~mask)
            prior = inspect(candidate, mask)[1]
            chroma -= weight[:, :, None] * np.clip(offset, -12, 12) * 0.65
            retry = finish.gamut(candidate)
            post = inspect(lab(retry), mask)[1]
            newflags = audit(retry, rows)
            accepted = bool(post < prior and set(newflags) <= set(flags))
            if report is not None:
                report["cast_retry"] = dict(
                    before=float(prior), after=float(post), accepted=accepted
                )
            if accepted:
                result, flags = retry, newflags
    if set(flags) & {"extreme", "bleed", "face"}:
        candidate = lab(result)
        chroma = candidate[:, :, 1:]
        face = masks_for_faces(candidate.shape[:2], rows)
        penalty, prior, _ = inspect(candidate, face)
        problem = (penalty >= 1) | (length(chroma) > 65)
        weight = cv.GaussianBlur(problem.astype(np.float32), (7, 7), 1.3)[:, :, None]
        chroma[:] = guided(candidate[:, :, 0], chroma, 3)
        chroma *= np.minimum(1, 39 / np.maximum(1, length(chroma)))[:, :, None]
        chroma[:] = lab(result)[:, :, 1:] * (1 - weight) + chroma * weight
        retry = render(candidate)
        post = inspect(lab(retry), face)[1]
        accept = bool(post < prior and set(audit(retry, rows)) <= set(flags))
        if report is not None:
            report["color_retry"] = {
                "before": float(prior),
                "after": float(post),
                "accepted": accept,
            }
        if accept:
            assess.log("Accepted color refinement")
            result = retry
    return result


def hint_colors(rgb, hints, exclude=()):
    """Seed a bounded, connected area of similar lightness. Never recolor an entire frame."""
    field = lab(rgb)
    height, width = field.shape[:2]
    block = np.zeros((height, width), np.uint8)
    for x, y, r in exclude or ():
        if not (0 <= x < width and 0 <= y < height and 1 <= r <= max(width, height)):
            raise ValueError("Invalid exclusion")
        cv.circle(block, (x, y), r, 255, -1)
    for x, y, r, red, green, blue in hints:
        if not (
            0 <= x < width
            and 0 <= y < height
            and 1 <= r <= max(height, width)
            and all(0 <= v <= 255 for v in (red, green, blue))
        ):
            raise ValueError("Invalid color seed")
        x0, y0 = max(0, x - r), max(0, y - r)
        region = field[y0 : y + r + 1, x0 : x + r + 1]
        yy, xx = np.ogrid[: region.shape[0], : region.shape[1]]
        distance = np.hypot(xx + x0 - x, yy + y0 - y)
        gray = cv.GaussianBlur(region[:, :, 0], (3, 3), 0)
        mask = np.zeros((gray.shape[0] + 2, gray.shape[1] + 2), np.uint8)
        barrier = block[y0 : y + r + 1, x0 : x + r + 1]
        mask[1:-1, 1:-1] = barrier
        cv.floodFill(
            gray,
            mask,
            (x - x0, y - y0),
            0,
            14,
            14,
            4 | cv.FLOODFILL_MASK_ONLY | cv.FLOODFILL_FIXED_RANGE,
        )
        weight = (mask[1:-1, 1:-1] == 1) * np.clip(
            (r + 0.5 - distance) / max(1, 0.15 * r), 0, 1
        )
        goal = lab(np.uint8([[[red, green, blue]]]))[0, 0, 1:]
        region[:, :, 1:] += (goal - region[:, :, 1:]) * weight[:, :, None] * 0.93
    return render(field)


def palette_hints(plan, filename, reference=None):
    """Resolve named, user-confirmed swatches for one exact basename."""
    import json

    data = json.loads(plan) if isinstance(plan, str) else plan
    colors = data["colors"]
    result = []
    for name, x, y, r in data.get("photos", {}).get(filename, []):
        color = colors[name]
        if isinstance(color, dict):
            if reference is None:
                raise ValueError("Provide an authorized color reference")
            left, top, right, bottom = color["sample"]
            if (
                not 0 <= left < right <= reference.shape[1]
                or not 0 <= top < bottom <= reference.shape[0]
            ):
                raise ValueError("Invalid reference sample")
            color = (
                np.median(reference[top:bottom, left:right].reshape(-1, 3), axis=0)
                .astype(int)
                .tolist()
            )
        if len(color) != 3 or not all(type(v) is int for v in [x, y, r, *color]):
            raise ValueError("Use integer seed and RGB values")
        result.append((x, y, r, *color))
    return result
