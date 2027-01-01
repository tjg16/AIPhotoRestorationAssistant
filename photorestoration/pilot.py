"""No-write benchmark for explicitly selected scans and optional older JPEG sets."""

import argparse, contextlib, io, json, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
from . import engine, review, conservation, archive


def trial(job):
    import os

    index, path, flags, baselines, processes = job
    if processes > 1:
        os.environ["PHOTO_PROCESSES"] = str(processes)
    try:
        opts = engine.parser.parse_args([str(path), *flags])
        opts.trial = True
        opts.hold_for_review = True
        with contextlib.redirect_stderr(io.StringIO()):
            try:
                engine.run(opts)
            except review.ReviewRequired:
                pass
        report = opts.review_report
        stages = report["stages"]
        results = []
        for folder in baselines:
            paths = [
                f
                for f in {
                    folder / path.name,
                    folder / (path.stem + "-restored.jpg"),
                    folder / (path.name + "-restored.jpg"),
                }
                if f.is_file() and not f.is_symlink() and f.resolve() != path.resolve()
            ]
            if len(paths) != 1:
                results.append(None)
                continue
            with Image.open(paths[0]) as im:
                if im.width * im.height > 80000000:
                    raise ValueError("Oversized baseline")
                if im.format != "JPEG":
                    results.append(None)
                    continue
                results.append(
                    conservation.measure(
                        np.array(ImageOps.exif_transpose(im).convert("RGB"))
                    )
                )
        return dict(
            index=index,
            held=report["held"],
            reasons=report["reasons"],
            resources=report["resources"],
            before=stages["before"],
            after=stages["after"],
            baselines=results,
            reviewer=stages.get("reviewer"),
            timings=stages.get("timings", {}),
            jpeg_mae=stages.get("jpeg_mae"),
            residual_pixels=stages.get("residual_mask_pixels"),
        )
    except (Exception, SystemExit) as exc:
        return dict(index=index, error=type(exc).__name__)


def run(argv):
    p = argparse.ArgumentParser(prog="photo-restore pilot")
    p.add_argument("photos", nargs="+", type=Path)
    p.add_argument("--baseline", type=Path, action="append", default=[])
    p.add_argument("--workers", type=int, choices=(1, 2), default=1)
    p.add_argument("--details", action="store_true")
    args, flags = p.parse_known_args(argv)
    opts = engine.parser.parse_args(["scan", *flags])
    if any(
        (
            opts.visual_reviewed,
            opts.window,
            opts.analyze,
            opts.inspect,
            opts.preview,
            opts.focus_preview,
            opts.output,
            opts.resume,
            opts.region,
            opts.proof_profile,
        )
    ):
        p.error("Pilot only evaluates new candidates in memory")
    if len(args.photos) > 12:
        p.error("Keep pilots to at most twelve inputs")
    if opts.colorize is None and opts.mode != "archival":
        p.error("Select --no-colorize or --colorize --color-strength VALUE")
    if opts.colorize and opts.color_strength is None:
        p.error("Select color strength")
    from .workers import pressure

    requested = args.workers
    if requested == 2 and pressure():
        args.workers = 1
    jobs = [
        (i, f, flags, args.baseline, args.workers) for i, f in enumerate(args.photos, 1)
    ]
    start = time.monotonic()
    swap = archive.swap()
    if args.workers == 2:
        import multiprocessing
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(
            max_workers=2, mp_context=multiprocessing.get_context("spawn")
        ) as pool:
            rows = list(pool.map(trial, jobs))
    else:
        rows = list(map(trial, jobs))
    errors = [r for r in rows if "error" in r]
    metrics = dict(
        tested=len(rows),
        failed=errors,
        held=sum(bool(r.get("held")) for r in rows),
        workers=args.workers,
        requested_workers=requested,
        resources=archive.resources(start, swap),
        saved=0,
    )
    metrics["largest_worker_peak_mib"] = max(
        (r.get("resources", {}).get("process_peak_mib", 0) for r in rows), default=0
    )
    if args.details or args.baseline:
        metrics["cases"] = rows
    print(json.dumps(metrics))
    return int(bool(errors))
