"""Fixed-shape deblurring with independent CPU verification."""

import os, sys, time
from concurrent.futures import ThreadPoolExecutor
import cv2 as cv
import numpy as np
from . import models, workers, runtime
from .assess import gray

P = runtime.Policy
STEP = P.tile - 2 * P.halo
# Process-local calibration, no photos or paths.
costs: dict[str, float] = {}


def samples(y, positions, rows):
    chosen = {positions[0]}
    if len(positions) < 5:
        return chosen

    def risk(pos):
        t, l = pos
        part = y[t : t + STEP : 4, l : l + STEP : 4]
        return float(part.std() + 0.2 * (255 - part.mean()))

    chosen.add(max(positions[1:], key=risk))
    if len(positions) >= 12:
        faces = [
            (t, l)
            for t, l in positions
            if any(
                l <= x + w / 2 < l + STEP and t <= z + h / 2 < t + STEP
                for x, z, w, h, *_ in rows
            )
        ]
        if faces:
            chosen.add(max(faces, key=risk))
        else:
            chosen.add(
                min(
                    positions,
                    key=lambda p: y[
                        p[0] : p[0] + STEP : 4, p[1] : p[1] + STEP : 4
                    ].mean(),
                )
            )
    return chosen


def deblur(a, rows=()):
    y = gray(a)
    h, w = y.shape
    p = P.halo
    positions = [(t, l) for t in range(0, h, STEP) for l in range(0, w, STEP)]
    src = cv.copyMakeBorder(y, p, p + STEP, p, p + STEP, cv.BORDER_REFLECT)
    stage = models.audit.get()
    checks = samples(y, positions, rows)
    cold = "coreml" not in costs
    n = len(positions)
    prefer_cpu = (
        n <= 4 if cold else (n <= 1 or n * costs.get("cpu", 1) < n * costs["coreml"])
    )

    def reference():
        return workers.session("naf", models, cpu=True)

    auto = (
        sys.platform == "darwin"
        and "PHOTO_COREML" not in os.environ
        and "CUDAExecutionProvider" not in models.ort.get_available_providers()
    )
    net = (
        reference()
        if auto and prefer_cpu and (h * w <= 512**2 or not cold) and stage is not None
        else models.session("naf")
    )
    gpu = "CoreMLExecutionProvider" in net.get_providers()

    def inputs(pos):
        t, l = pos
        tile = src[t : t + P.tile, l : l + P.tile]
        return tile, np.repeat(tile[None, None], 3, axis=1).astype("float32") / 255

    def infer(network, x, backend):
        start = time.perf_counter()
        pred = network.run(None, {"input": x})[0][0].mean(0) * 255
        elapsed = time.perf_counter() - start
        costs[backend] = costs.get(backend, elapsed) * 0.8 + elapsed * 0.2
        if not np.isfinite(pred).all():
            raise ValueError("Invalid tile")
        return pred

    def render(network, accelerated):
        dst = a.copy()
        cpu = reference() if accelerated else None
        ordered = sorted(checks) + [q for q in positions if q not in checks]
        overlap = (
            accelerated and os.getenv("PHOTO_OVERLAP") != "0" and not workers.pressure()
        )
        with ThreadPoolExecutor(max_workers=1) as pool:
            futures = (
                {
                    q: pool.submit(infer, cpu, inputs(q)[1], "cpu")
                    for q in sorted(checks)
                }
                if overlap
                else {}
            )
            deferred = []
            for q in ordered:
                runtime.checkpoint()
                tile, x = inputs(q)
                pred = infer(network, x, "coreml" if accelerated else "cpu")
                if accelerated and q in checks and overlap and q != (0, 0):
                    deferred.append((pred, futures[q]))
                elif accelerated and q in checks:
                    baseline = futures[q].result() if overlap else infer(cpu, x, "cpu")
                    if np.max(np.abs(baseline - pred)) > P.drift:
                        raise ValueError("Accelerator failed tile agreement")
                    if q == (0, 0):
                        pred = baseline
                t, l = q
                target = dst[t : t + STEP, l : l + STEP]
                delta = np.clip(pred - tile, -30, 30)[
                    p : p + target.shape[0], p : p + target.shape[1]
                ]
                target[:] = models.pixels(target + 0.65 * delta[:, :, None])
            for prediction, task in deferred:
                if np.max(np.abs(task.result() - prediction)) > P.drift:
                    raise ValueError("Accelerator failed late tile agreement")
        if stage is not None and accelerated:
            stage.update(naf_cpu_check=True, verified_tiles=len(checks))
        return dst

    with runtime.phase("deblur"):
        try:
            return render(net, gpu)
        except runtime.CancelledError:
            raise
        except Exception as e:
            if not gpu:
                raise
            if stage is not None:
                stage.update(naf_cpu_fallback=True, fallback_cause=type(e).__name__)
            return render(reference(), False)
