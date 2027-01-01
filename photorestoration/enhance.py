"""Bounded automatic repair and in-memory candidate selection."""

import cv2 as cv
import numpy as np
from . import models
from .assess import gray, small, Ranking, log
from .models import pixels


def damage(a, rows):
    y = gray(a)
    h, w = y.shape
    mask = np.zeros_like(y)
    if min(h, w) < 48:
        return mask
    protected = np.zeros_like(y)
    for x, t, u, v, *_ in rows:
        cv.rectangle(
            protected,
            (int(x - u * 0.2), int(t - v * 0.35)),
            (int(x + 1.2 * u), int(t + 1.2 * v)),
            255,
            -1,
        )
    # Protect runs of compact adjacent strokes, including many captions.
    edges = cv.Canny(y, 55, 135)
    grouped = cv.morphologyEx(edges, cv.MORPH_CLOSE, np.ones((3, 11), np.uint8))
    for c in cv.findContours(grouped, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]:
        x, t, u, v = cv.boundingRect(c)
        if 6 <= v <= 110 and u > 2 * v and edges[t : t + v, x : x + u].mean() > 26:
            cv.rectangle(protected, (x - 3, t - 3), (x + u + 3, t + v + 3), 255, -1)
    residual = cv.absdiff(y, cv.medianBlur(y, 7))
    # Only isolated impulses or narrow continuous streaks in quiet surroundings.
    candidate = (residual > 48).astype("uint8")
    n, labels, stats, _ = cv.connectedComponentsWithStats(candidate)
    if n > 50000:
        return mask
    for i, (x, t, u, v, count) in enumerate(stats[1:], 1):
        length = max(u, v)
        if x < 5 or t < 5 or x + u > w - 5 or t + v > h - 5:
            continue
        dot = length <= 4 and count <= 10
        if not dot and not (length >= 24 and count >= length and count <= length * 3):
            continue
        sl = np.s_[t - 4 : t + v + 4, x - 4 : x + u + 4]
        local = (labels[sl] == i).astype("uint8")
        if np.any(local & protected[sl]):
            continue
        if not dot:
            pts = cv.findNonZero(local)
            if min(cv.minAreaRect(pts)[1]) > 2.6:
                continue
        ring = cv.dilate(local, np.ones((7, 7), np.uint8)) - cv.dilate(
            local, np.ones((3, 3), np.uint8)
        )
        if np.std(y[sl][ring > 0]) > 9:
            continue
        patch = y[sl][local > 0]
        if dot and not (patch.max() < 26 or patch.min() > 230):
            continue
        mask[sl][local > 0] = 255
    if mask.mean() > 1.3:
        mask.fill(0)
    return mask


def multiscale_damage(a, rows, mask):
    # Detect wider defects at scan resolutions where 7 pixels spans very little paper.
    h, w = mask.shape
    combined = mask.copy()
    for factor in (2, 3):
        if min(h, w) < factor * 240:
            continue
        reduced = cv.resize(a, (w // factor, h // factor), interpolation=cv.INTER_AREA)
        boxes = [np.asarray(r[:4]) / factor for r in rows]
        extra = damage(reduced, boxes)
        if cv.countNonZero(extra):
            full = cv.resize(extra, (w, h), interpolation=cv.INTER_NEAREST)
            combined = cv.bitwise_or(combined, full)
    return combined if combined.mean() <= 1.3 else mask


def analyze(a):
    b = small(a)
    y = gray(b)
    # Robust high-frequency noise estimate on patches away from strong edges.
    d = cv.filter2D(y, cv.CV_32F, np.float32([[1, -2, 1], [-2, 4, -2], [1, -2, 1]]))
    noise = float(np.median(abs(d)) / 0.6745 / 6)
    contrast = np.percentile(y, 98) - np.percentile(y, 2)
    sharp = cv.Laplacian(y, cv.CV_32F).var()
    # Detect localized yellow/brown discoloration against neighboring paper.
    lab = cv.cvtColor(b, cv.COLOR_RGB2Lab)
    chroma = lab[:, :, 1:].astype("float32") - 128
    field = cv.GaussianBlur(chroma, (0, 0), max(3, min(y.shape) / 24))
    yellow = chroma[:, :, 1] - field[:, :, 1]
    stain = (
        (yellow > 10) & (chroma[:, :, 1] > 12) & (abs(chroma[:, :, 0]) < 18) & (y > 85)
    )
    tint = np.median(chroma.reshape(-1, 2), axis=0)
    subdued = np.percentile(np.linalg.norm(chroma - tint, axis=2), 90) < 9
    log(
        "Noise",
        round(noise, 2),
        "contrast",
        round(contrast, 1),
        "edge variance",
        round(float(sharp), 2),
        "possible stain fraction",
        round(float(stain.mean()), 4),
        "low chroma variation",
        bool(subdued),
    )
    return noise, contrast, sharp, stain, subdued


def balance(a, stain, force, subdued=False):
    b = small(a)
    y = gray(b)
    highs = b[y >= np.percentile(y, 90)]
    cast = np.median(highs, axis=0)
    shift = np.clip(cast.mean() - cast, -18, 18)
    if not force and (subdued or np.ptp(cast) < 8 or np.ptp(cast) > 45):
        shift *= 0
    out = cv.add(a, tuple(float(k) * (0.85 if force else 0.45) for k in shift))
    # Feather a restrained correction for suspected localized paper discoloration.
    if 0.0001 < stain.mean() < 0.055:
        m = cv.morphologyEx(
            stain.astype("uint8"), cv.MORPH_OPEN, np.ones((3, 3), np.uint8)
        )
        m = cv.resize(cv.GaussianBlur(m.astype("float32"), (0, 0), 2), a.shape[1::-1])
        out[:, :, 2] = pixels(out[:, :, 2] + m * 10)
        out[:, :, 0] = pixels(out[:, :, 0] - m * 4)
    return out


def deblur(a):
    net = models.session("naf")
    accelerated = "CoreMLExecutionProvider" in net.get_providers()
    cpu = None
    y = gray(a)
    h, w = y.shape
    pad = 48
    step = 384 - 2 * pad
    src = cv.copyMakeBorder(y, pad, pad + step, pad, pad + step, cv.BORDER_REFLECT)
    dst = a.copy()
    for t in range(0, h, step):
        for l in range(0, w, step):
            tile = src[t : t + 384, l : l + 384]
            x = np.repeat(tile[None, None], 3, axis=1).astype("float32") / 255
            try:
                pred = net.run(None, {"input": x})[0][0].mean(0) * 255
                if accelerated and (not np.isfinite(pred).all() or (t == 0 and l == 0)):
                    cpu = models.open_session("naf", cpu_only=True)
                    baseline = cpu.run(None, {"input": x})[0][0].mean(0) * 255
                    if (
                        not np.isfinite(pred).all()
                        or np.max(np.abs(baseline - pred)) > 0.25
                    ):
                        raise ValueError("Accelerator failed tile agreement check")
                    pred = baseline
                    if models.audit.get() is not None:
                        models.audit.get()["naf_cpu_check"] = True
            except Exception:
                if not accelerated:
                    raise
                net = cpu or models.open_session("naf", cpu_only=True)
                accelerated = False
                if models.audit.get() is not None:
                    models.audit.get()["naf_cpu_fallback"] = True
                pred = net.run(None, {"input": x})[0][0].mean(0) * 255
            target = dst[t : t + step, l : l + step]
            delta = np.clip(pred - tile, -30, 30)[
                pad : pad + target.shape[0], pad : pad + target.shape[1]
            ]
            target[:] = pixels(target + 0.65 * delta[:, :, None])
    return dst


def tone(a, strong, noise):
    ycc = cv.cvtColor(a, cv.COLOR_RGB2YCrCb)
    y = ycc[:, :, 0].copy()
    lo, hi = np.percentile(y[::2, ::2], [0.2, 99.8])
    if 30 < hi - lo < 248:
        mid = (lo + hi) / 2
        v = np.arange(256)
        y = cv.LUT(
            y,
            pixels(
                v
                + (0.75 if strong else 0.44)
                * (
                    (v - mid) * (min(1.55, 249 / (hi - lo)) - 1)
                    + np.clip(127.5 - mid, -20, 20)
                )
            ),
        )
    if strong:
        local = cv.createCLAHE(1.55, (8, 8)).apply(y)
        y = cv.addWeighted(y, 0.8, local, 0.2, 0)
    # Sharpen edges without emphasizing low-amplitude film grain.
    detail = y.astype("float32") - cv.GaussianBlur(y, (0, 0), 1)
    detail[abs(detail) < max(2, noise * 1.6)] = 0
    ycc[:, :, 0] = pixels(y + np.clip(detail, -20, 20) * (0.35 if strong else 0.15))
    return cv.cvtColor(ycc, cv.COLOR_YCrCb2RGB)


def restore(a, opt, guard):
    noise, contrast, sharp, stain, subdued = analyze(a)
    opt.stages.update(
        stain_fraction=round(float(stain.mean()), 5),
        noise=round(noise, 3),
        sharpness=round(float(sharp), 3),
    )
    mask = (
        damage(a, guard.all_rows)
        if not opt.no_auto_repair
        else np.zeros(a.shape[:2], np.uint8)
    )
    if opt.thorough and not opt.no_auto_repair:
        mask = multiscale_damage(a, guard.all_rows, mask)
    from . import conservation, retouch

    if getattr(opt, "protected", None) is not None:
        mask[opt.protected > 0] = 0
    opt.stages["automatic_mask_pixels"] = int(cv.countNonZero(mask))
    log("Automatic damage pixels", cv.countNonZero(mask))
    from .review import signals

    signals(opt, guard, noise, contrast, sharp, mask)
    if opt.analyze:
        log("Detected faces", len(guard.rows))
        return a
    if cv.countNonZero(mask):
        a = conservation.repair(
            a, retouch.mend(a, mask), mask, opt, "dust and scratches", automatic=True
        )
    if opt.thorough and opt.stages.get("automatic_mask_pixels"):
        check = damage(a, guard.all_rows)
        opt.stages["residual_mask_pixels"] = int(
            cv.countNonZero(cv.bitwise_and(check, mask))
        )
        if opt.stages["residual_mask_pixels"] > max(
            20, 0.3 * opt.stages["automatic_mask_pixels"]
        ):
            opt.reasons.append("residual damage")
    if opt.balance == "on" or (
        opt.balance == "auto" and (not subdued or 0.0001 < stain.mean() < 0.055)
    ):
        if (
            opt.stages.get("print_type") in ("hand", "uncertain")
            and opt.balance != "on"
        ):
            balanced = a
        else:
            balanced = balance(a, stain, opt.balance == "on", subdued)
    else:
        balanced = a
    if balanced is not a:
        for x, y, w, h, *_ in guard.all_rows:
            sl = np.s_[max(0, int(y)) : int(y + h), max(0, int(x)) : int(x + w)]
            balanced[sl] = a[sl]
    opt.stages.update(
        balance_candidate=balanced is not a,
        denoise_candidate=bool(opt.denoise or noise >= 5),
    )
    if opt.balance == "on":
        a = balanced
    if opt.denoise or noise >= 5:
        # Restore a fraction of the original grain, preserving more in faithful mode.
        clean = cv.bilateralFilter(balanced, 5, min(26, max(9, noise * 1.6)), 2)
        k = 0.68 if opt.denoise else 0.42
        balanced = cv.addWeighted(clean, k, balanced, 1 - k, 0)
        if opt.denoise:
            a = balanced
    ranking = Ranking(a, guard)
    ranking.offer("conservative", a)
    normal = tone(balanced, False, noise)
    ranking.offer("faithful", normal, 1)
    if opt.thorough or opt.mode == "enhanced" or contrast < 155:
        ranking.offer(
            "local contrast",
            tone(balanced, True, noise),
            2 if opt.mode == "enhanced" else 0,
        )
    opt.stages["deblur"] = "disabled" if opt.deblur == "off" else "not indicated"
    if opt.deblur == "on" or (
        opt.deblur == "auto"
        and (opt.thorough or 1 < sharp < 55)
        and contrast > 50
        and min(a.shape[:2]) >= 128
    ):
        opt.stages["deblur"] = "evaluated"
        ranking.offer("NAFNet", deblur(normal), 2 if opt.deblur == "on" else 0.4)
    if ranking.winner is None and guard.all_rows and hasattr(guard, "original"):
        for amount in (0.55, 1):
            ranking.offer(
                "protected face retry",
                conservation.soften(guard.original, a, guard.all_rows, amount),
            )
            if ranking.winner is not None:
                opt.reasons.append("face treatment reduced")
                break
    if ranking.winner is None:
        raise ValueError(
            "No safe restoration. Review manual edits or use archival mode."
        )
    if opt.faces:
        if not guard.rows:
            raise ValueError("No suitable original face for comparison")
        base = ranking.winner
        face, count = models.faces(base, opt.faces, guard.rows, opt.face_index, guard)
        ranking.offer("face blend", face, 1)
        ranking.offer("half face blend", cv.addWeighted(face, 0.5, base, 0.5, 0), 0.6)
    opt.stages.update(selected=ranking.label, candidate_scores=ranking.scores)
    log("Selected", ranking.label)
    return ranking.winner
