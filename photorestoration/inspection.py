"""Local paired inspection and conservative, bounded regional treatments."""

import cv2 as cv
import numpy as np
from . import assess, scene, models, retouch


def sensitive(shape, rows, protected):
    blocked = protected.copy()
    for x, y, w, h, *_ in rows:
        cv.ellipse(
            blocked,
            (int(x + w / 2), int(y + h * 0.45)),
            (int(w * 0.91), int(h * 1.04)),
            0,
            0,
            360,
            255,
            -1,
        )
    return blocked


def box(mask, shape):
    if not mask.any():
        return None
    u, v, w, h = cv.boundingRect(mask.astype(np.uint8))
    H, W = shape[:2]
    x, y = W / mask.shape[1], H / mask.shape[0]
    return [
        max(0, int((u - 12) * x)),
        max(0, int((v - 12) * y)),
        min(W, int((u + w + 12) * x)),
        min(H, int((v + h + 12) * y)),
    ]


def folds(y, blocked):
    """Require a long paired highlight and trough with matched undamaged flanks."""
    work = cv.GaussianBlur(y, (3, 3), 0.7).astype(np.float32)
    high = work - cv.GaussianBlur(work, (0, 0), 6)
    lines = cv.HoughLinesP(
        (high > 13).astype(np.uint8),
        1,
        np.pi / 360,
        36,
        minLineLength=max(48, min(y.shape) // 5),
        maxLineGap=6,
    )
    if lines is None:
        return []
    tests = []
    for x, t, u, v in lines.reshape(-1, 4)[:32]:
        n = np.hypot(u - x, v - t)
        xx = np.linspace(x, u, 48)
        yy = np.linspace(t, v, 48)
        for sign in (-1, 1):
            for gap in (3, 5, 8):

                def sample(d):
                    a = np.rint(xx - sign * d * (v - t) / n).astype(int)
                    b = np.rint(yy + sign * d * (u - x) / n).astype(int)
                    return b.clip(0, y.shape[0] - 1), a.clip(0, y.shape[1] - 1)

                bright = work[sample(0)]
                dark = work[sample(gap)]
                left, right = work[sample(-2 * gap)], work[sample(3 * gap)]
                good = (
                    (bright > left + 14)
                    & (dark < right - 14)
                    & (abs(left - right) < 12)
                )
                if good.mean() < 0.81:
                    continue
                b, a = sample(gap / 2)
                stroke = tuple(map(int, (a[0], b[0], a[-1], b[-1], gap * 3 + 2)))
                mask = np.zeros(y.shape, np.uint8)
                cv.line(mask, stroke[:2], stroke[2:4], 255, stroke[4])
                tests.append(
                    (float(good.mean()), stroke, bool((blocked[mask > 0] > 0).any()))
                )
    return sorted(tests, reverse=True)


def surface(rgb, rows, protected, a):
    reduced = assess.small(rgb, 1100)
    y = assess.gray(reduced)
    h, w = y.shape
    if min(h, w) < 80:
        return rgb
    block = sensitive(rgb.shape[:2], rows, protected)
    blocked = cv.resize(block, (w, h), interpolation=cv.INTER_AREA)
    # Periodic energy is a warning only. Weave and halftone are often authentic.
    spectrum = abs(np.fft.rfft2(y.astype(np.float32) - cv.GaussianBlur(y, (5, 5), 1)))
    band = spectrum[:, max(2, w // 10) :]
    flags = []
    if band.max() > max(15000, 120 * np.median(band)):
        flags.append("periodic print or scanner texture")
    # Identify tightly curved ridge clusters and reflective edge patches for review.
    dark = y.astype(np.float32) - cv.GaussianBlur(y, (0, 0), 3)
    edge = np.zeros_like(y, bool)
    k = max(3, min(h, w) // 10)
    edge[k:-k, k:-k] = True
    cool = (reduced[:, :, 2].astype(float) - reduced[:, :, 0] > 12) & (y < 145) & ~edge
    if cool.mean() > 0.015 and a.stages["print_type"] in ("mono", "sepia", "uncertain"):
        flags.append("possible reflective silvering")
    if not a.no_auto_repair:
        peaks = (dark > 8) & (y < 235) & (blocked == 0)
        contours = cv.findContours(
            peaks.astype(np.uint8), cv.RETR_LIST, cv.CHAIN_APPROX_NONE
        )[0]
        arcs = np.zeros_like(y, np.float32)
        for contour in sorted(contours, key=len, reverse=True)[:400]:
            if not 32 < len(contour) < 180:
                continue
            x, t, u, v = cv.boundingRect(contour)
            if min(u, v) >= 6 and cv.contourArea(contour) < u * v * 0.23:
                arcs[t + v // 2, x + u // 2] += 1
        if (
            cv.boxFilter(
                arcs, -1, (48, 48), normalize=False, borderType=cv.BORDER_CONSTANT
            ).max()
            >= 7
        ):
            flags.append("possible fingerprints or patterned detail")
        tests = folds(y, blocked) if not a.fold else []
        if tests:
            score, stroke, overlap = tests[0]
            s = rgb.shape[1] / w
            line = [round(i * s) for i in stroke]
            line[4] = min(256, line[4])
            mask = np.zeros(rgb.shape[:2], np.uint8)
            cv.line(mask, tuple(line[:2]), tuple(line[2:4]), 255, line[4])
            a.stages["fold_candidate"] = line
            a.stages["focus"] = box(mask, rgb.shape)
            if (
                overlap
                or (block[mask > 0] > 0).any()
                or score < 0.94
                or mask.mean() > 25
            ):
                a.reasons.append("possible fold")
            else:
                candidate = retouch.flatten(rgb, [line])
                zone = mask > 0

                def contrast(pic):
                    l = assess.gray(pic)
                    return float(
                        cv.absdiff(l, cv.GaussianBlur(l, (0, 0), 4))[zone].mean()
                    )

                if contrast(candidate) < contrast(rgb) * 0.75:
                    rgb = candidate
                    a.reasons.append("automatic fold correction")
                else:
                    a.reasons.append("possible fold")
    a.advisories.extend(flags)
    a.stages["surface"] = flags
    return rgb


def grain(before, proposal, inside, rim):
    """Match subdued grain only where the fill lost texture, without synthetic noise."""
    gray = assess.gray(before)
    detail = gray.astype(np.float32) - cv.GaussianBlur(gray, (5, 5), 1)
    samples = detail[rim]
    samples = samples[abs(samples) < 8]
    if len(samples) < 40 or samples.std() < 0.7:
        return proposal
    current = assess.gray(proposal)
    filled = current.astype(np.float32) - cv.GaussianBlur(current, (5, 5), 1)
    zone = cv.erode(inside.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    if not zone.any() or filled[zone].std() >= samples.std() * 0.6:
        return proposal
    candidate = proposal.copy()
    values = np.random.default_rng(17).choice(samples, int(zone.sum()))
    candidate[zone] = models.pixels(
        proposal[zone] + np.clip(values - samples.mean(), -3, 3)[:, None]
    )
    return candidate


def features(source, result, rows):
    """Protect peripheral contours and local texture at facial landmarks."""
    issues = []
    for row in rows:
        x, y, w, h = map(int, row[:4])
        if min(w, h) < 12:
            continue

        def regions():
            yield "hairline", x, y - h // 4, w, h // 2
            yield "left ear", x - w // 5, y + h // 4, w // 3, h // 2
            yield "right ear", x + 4 * w // 5, y + h // 4, w // 3, h // 2
            for name, u, v in zip(
                ("eye detail", "eye detail", "nose", "mouth detail", "mouth detail"),
                row[4::2],
                row[5::2],
            ):
                yield (
                    name,
                    int(u - w * 0.15),
                    int(v - h * 0.12),
                    int(w * 0.3),
                    int(h * 0.24),
                )

        for name, l, t, u, v in regions():
            l0, t0 = max(0, l), max(0, t)
            patch = np.s_[t0 : t + v, l0 : l + u]
            if min(source[patch].shape[:2]) < 4:
                continue
            old, new = [
                cv.Laplacian(assess.gray(pic[patch]), cv.CV_32F)
                for pic in (source, result)
            ]
            ratio = (new.std() + 2) / (old.std() + 2)
            if not 0.44 <= ratio <= 2.1 and max(new.std(), old.std()) > 10:
                issues.append(
                    (
                        name,
                        [
                            l0,
                            t0,
                            min(l + u, source.shape[1]),
                            min(t + v, source.shape[0]),
                        ],
                    )
                )
    return issues


def regional(rgb, rows, controls, report):
    """Lightness-preserving, independent adjustments for inferred regions only."""
    if not rows and controls == [1, 1, 1]:
        return rgb
    field = scene.lab(rgb)
    L, ab = field[:, :, 0], field[:, :, 1:]
    h, w = L.shape
    skin = scene.masks_for_faces((h, w), rows)
    clothing = np.zeros_like(skin)
    for x, y, u, v, *_ in rows:
        sl = np.s_[
            max(0, int(y + 1.12 * v)) : int(y + 3.65 * v),
            max(0, int(x - 0.7 * u)) : int(x + 1.7 * u),
        ]
        clothing[sl] = True
    # Approximate continuous skin along the neck. Do not assign a fixed complexion.
    plausible = (ab[:, :, 0] > 2) & (ab[:, :, 1] > 0) & (scene.length(ab) < 35)
    skin |= (
        plausible
        & clothing
        & (cv.dilate(skin.astype(np.uint8), np.ones((19, 19), np.uint8)) > 0)
    )
    gain = np.full((h, w), controls[2], np.float32)
    gain[clothing] = controls[1]
    gain[skin] = controls[0]
    gain = cv.GaussianBlur(gain, (9, 9), 2)
    ab *= gain[:, :, None]
    from .finish import gamut

    report["region_gains"] = list(controls)
    return gamut(field)


def corrections(rgb, rows, report):
    """At most three chroma-only candidate passes. Accept strict measured improvements."""
    from .finish import gamut

    field = scene.lab(rgb)
    l = field[:, :, 0]
    face = scene.masks_for_faces(l.shape, rows)

    def score(data):
        penalty, total, metrics = scene.inspect(data, face)
        return total, metrics

    prior, metrics = score(field)
    attempts = []
    for task in ("face", "bleed", "shadows"):
        ab = field[:, :, 1:]
        mag = scene.length(ab)
        if task == "face":
            selected = (
                face
                & (l > 16)
                & (l < 90)
                & ((mag > 30) | (ab[:, :, 0] < -2) | (ab[:, :, 1] < -4))
            )
            if not selected.any():
                continue
            proposal = ab.copy()
            for row in rows:
                part = scene.masks_for_faces(l.shape, [row])
                valid = part & ~selected & (mag > 4) & (l > 20) & (l < 85)
                if valid.sum() > 24:
                    proposal[part & selected] = np.median(ab[valid], axis=0)
        elif task == "bleed":
            selected = (
                (scene.length(ab - cv.blur(ab, (7, 7))) > 5)
                & (abs(cv.Laplacian(l, cv.CV_32F)) < 3)
                & ~face
            )
            if not selected.any():
                continue
            proposal = scene.guided(l, ab, 3)
        else:
            selected = ((l < 13) | (l > 90)) & (mag > 10)
            if not selected.any():
                continue
            proposal = ab * 0.5
        weight = cv.GaussianBlur(selected.astype(np.float32), (5, 5), 1)[:, :, None]
        trial = field.copy()
        trial[:, :, 1:] += weight * (proposal - ab)
        result = gamut(trial)
        winner = scene.lab(result)
        cost, after = score(winner)
        accepted = bool(
            cost + 1e-5 < prior
            and after["face"] <= metrics["face"] + 0.001
            and after["extreme"] <= metrics["extreme"] + 0.001
            and after["bleed"] <= metrics["bleed"] + 0.001
        )
        attempts.append(
            dict(
                region=task,
                before=round(float(prior), 5),
                after=round(float(cost), 5),
                accepted=accepted,
            )
        )
        if accepted:
            rgb, field, prior, metrics = result, winner, cost, after
    report["regional_trials"] = attempts
    return rgb


def paired(source, decoded, rows, a):
    sample = assess.small(source, 768)
    result = cv.resize(decoded, sample.shape[1::-1], interpolation=cv.INTER_AREA)
    if getattr(a, "thorough", False):
        from . import quality

        quality.inspect(sample, result, rows, a, sample.shape[1] / source.shape[1])
    y, z = map(assess.gray, (sample, result))
    before = cv.Canny(y, 55, 125) > 0
    after = cv.Canny(z, 55, 125)
    retained = (cv.dilate(after, None) > 0) & before
    ratio = float(retained.sum() / max(1, before.sum()))
    if before.sum() > 300 and ratio < 0.58:
        a.reasons.append("possible lost structure")
    a.stages["edge_retention"] = round(ratio, 4)
    if rows:
        issues = features(
            source,
            cv.resize(decoded, source.shape[1::-1], interpolation=cv.INTER_AREA),
            rows,
        )
        if issues:
            a.reasons.append("local facial texture")
            a.stages["detail_alerts"] = sorted({k for k, _ in issues})
            a.stages["focus"] = issues[0][1]
        elif "color face" in a.reasons or "small face" in a.reasons:
            x, t, u, v, *_ = min(rows, key=lambda r: r[2])
            a.stages["focus"] = [
                max(0, int(x - 0.45 * u)),
                max(0, int(t - 0.5 * v)),
                min(source.shape[1], int(x + 1.45 * u)),
                min(source.shape[0], int(t + 1.5 * v)),
            ]
    if "focus" not in a.stages and a.stages.get("damage_boxes"):
        x, t, w, h = max(a.stages["damage_boxes"], key=lambda r: r[2] * r[3])
        a.stages["focus"] = [
            max(0, x - 40),
            max(0, t - 40),
            min(source.shape[1], x + w + 40),
            min(source.shape[0], t + h + 40),
        ]
    if "focus" not in a.stages and a.colorize:
        ab = scene.lab(result)[:, :, 1:]
        spill = scene.length(ab - cv.blur(ab, (7, 7)))
        _, peak, _, (x, t) = cv.minMaxLoc(cv.blur(spill, (31, 31)))
        if peak > 2:
            scale = source.shape[1] / sample.shape[1]
            a.stages["focus"] = [
                max(0, int((x - 75) * scale)),
                max(0, int((t - 75) * scale)),
                min(source.shape[1], int((x + 75) * scale)),
                min(source.shape[0], int((t + 75) * scale)),
            ]
    a.stages["geometry_size"] = list(source.shape[1::-1])
    if a.reviewer != "off" and (
        a.reasons or a.strict_review or a.processing == "expert" or a.reviewer != "auto"
    ):
        from . import localvision

        if getattr(a, "review_task", None) is None:
            localvision.advise(sample, result, a)
        else:
            task, report = a.review_task
            a.review_task = None
            task.result()
            a.stages.update(report.stages)
            a.stages["overlapped_review"] = True
            a.reasons.extend(report.reasons)
            a.advisories.extend(report.advisories)


def border(rgb, mask):
    """Match the two intact ends of a selected ornamental border to a nearby repeat."""
    x, y, w, h = cv.boundingRect(mask)
    H, W = mask.shape
    horizontal = y + h <= H * 0.14 or y >= H * 0.86
    vertical = x + w <= W * 0.14 or x >= W * 0.86
    if not (horizontal or vertical) or horizontal and vertical:
        raise ValueError("Select one edge away from corners")
    if vertical:
        return (
            border(rgb.transpose(1, 0, 2).copy(), mask.T.copy())
            .transpose(1, 0, 2)
            .copy()
        )
    pad = max(8, min(36, w))
    if x < pad or x + w + pad > W:
        raise ValueError("Insufficient intact border")
    t, b = max(0, y - 3), min(H, y + h + 3)
    row = assess.gray(rgb[t:b])
    left = row[:, x - pad : x]
    right = row[:, x + w : x + w + pad]
    if min(left.std(), right.std()) < 8:
        raise ValueError("No repeated border texture")
    L = cv.matchTemplate(row, left, cv.TM_CCOEFF_NORMED)[0]
    R = cv.matchTemplate(row, right, cv.TM_CCOEFF_NORMED)[0]
    candidates = []
    for i in range(pad, W - w - pad + 1):
        if abs(i - x) < w + pad:
            continue
        candidates.append((min(L[i - pad], R[i + w]), i))
    if not candidates or max(candidates)[0] < 0.88:
        raise ValueError("No reliable border match")
    offset = max(candidates)[1] - x
    v, u = np.nonzero(mask)
    out = rgb.copy()
    out[v, u] = rgb[v, u + offset]
    return out


def objects(rgb, entries):
    """Refine confirmed material seeds against edges and bounded connected regions."""
    field = scene.lab(rgb)
    h, w = field.shape[:2]
    for entry in entries:
        name, x, y, r, red, green, blue = entry
        if name not in (
            "skin",
            "hair",
            "clothing",
            "uniform",
            "vegetation",
            "building",
            "vehicle",
            "white",
            "background",
        ):
            raise ValueError("Unknown material")
        if not all(type(v) is int for v in entry[1:]) or not (
            0 <= x < w
            and 0 <= y < h
            and 2 <= r <= max(h, w)
            and min(red, green, blue) >= 0
            and max(red, green, blue) <= 255
        ):
            raise ValueError("Invalid material seed")
        l, t = max(0, x - r), max(0, y - r)
        patch = field[t : y + r + 1, l : x + r + 1]
        gray = cv.GaussianBlur(patch[:, :, 0], (5, 5), 1)
        edge = cv.Canny(models.pixels(gray * 2.55), 35, 90)
        yy, xx = np.ogrid[: gray.shape[0], : gray.shape[1]]
        d = np.hypot(xx + l - x, yy + t - y)
        edge[d > r] = 255
        if edge[y - t, x - l]:
            raise ValueError("Move the seed inside the object")
        mask = cv.copyMakeBorder(edge, 1, 1, 1, 1, cv.BORDER_CONSTANT, value=255)
        tolerance = {"white": 11, "skin": 18, "hair": 20, "vegetation": 29}.get(
            name, 24
        )
        cv.floodFill(
            gray,
            mask,
            (x - l, y - t),
            0,
            tolerance,
            tolerance,
            4 | cv.FLOODFILL_MASK_ONLY | cv.FLOODFILL_FIXED_RANGE,
        )
        region = mask[1:-1, 1:-1] == 1
        if name == "white":
            region &= gray > 68
        if not region.any():
            raise ValueError("Material does not match seed")
        ab = scene.lab(np.uint8([[[red, green, blue]]]))[0, 0, 1:]
        strength = 0.68 if name == "skin" else 0.94
        weight = cv.GaussianBlur(region.astype(np.float32), (5, 5), 1) * strength
        weight *= np.minimum(np.clip(gray / 14, 0, 1), np.clip((100 - gray) / 14, 0, 1))
        patch[:, :, 1:] += (ab - patch[:, :, 1:]) * weight[:, :, None]
    from .finish import gamut

    return gamut(field)
