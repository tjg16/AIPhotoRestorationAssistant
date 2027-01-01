"""Public interface. Model setup and update checks are explicit operations."""

from .review import ReviewRequired as ReviewRequired, ReviewSession as ReviewSession

__version__ = "1.10.0"


def restore(source, output=None, *, report=None, session=None, cancel=None, **options):
    """Return the one verified JPEG path. Options follow the restore CLI."""
    from .engine import run, parser
    from pathlib import Path

    argv = [str(Path(source).resolve())]
    if output is not None:
        argv += ["--output", str(output)]
    for key, value in options.items():
        switch = "--" + key.replace("_", "-")
        if (
            key
            in (
                "analyze",
                "inspect",
                "preview",
                "focus_preview",
                "source",
                "output",
                "help",
            )
            or switch not in parser._option_string_actions
        ):
            raise TypeError("Unsupported option " + key)
        if key in ("palette", "color_guide") and isinstance(value, dict):
            import json

            value = json.dumps(value)
        if value is None or value is False:
            continue
        if value is True:
            argv.append(switch)
            continue
        repeated = key in (
            "stroke",
            "tint",
            "scan",
            "face_index",
            "remove_mark",
            "hint",
            "exclude_hint",
            "protect",
            "fold",
        )
        for item in value if repeated else [value]:
            argv.append(switch)
            argv.extend(map(str, item if isinstance(item, (list, tuple)) else [item]))
    try:
        args = parser.parse_args(argv)
        args.cancel = cancel
        if session is not None:
            args.session = session
            args.hold_for_review = True
        if report is not None and not isinstance(report, dict):
            raise TypeError("Use a dict for report")
        path = run(args)
        if report is not None:
            report.update(args.review_report)
        return path
    except SystemExit as e:
        raise ValueError("Invalid options or failed restoration checks") from e


def review_stream(jobs, *, limit_mib=128, group_models=False):
    """Yield (source, path, report, session) with at most one render ahead.

    Pass an authorized sequence of (source, destination, options) triples. Use
    session.preview and session.approve only for individually reviewed holds.
    No approval is inferred by advancing the iterator. Already started work
    finishes on close. Use one stream per process.
    """
    from concurrent.futures import ThreadPoolExecutor
    import os
    from pathlib import Path
    from . import workers

    def process(job):
        source, destination, options = job
        if (
            destination is None
            or options.get("visual_reviewed")
            or options.get("window")
        ):
            raise ValueError("Use explicit destinations and individual review")
        if options.get("processing", "intelligent") not in ("intelligent", "expert"):
            raise ValueError("Review streams require Intelligent or Expert processing")
        session = ReviewSession(limit_mib)
        report = {}
        try:
            path = restore(
                source, destination, session=session, report=report, **options
            )
        except ReviewRequired as exc:
            report = exc.report
            path = None
        return source, path, report, session

    items = list(workers.ordered(jobs) if group_models else jobs)
    if len({Path(d).resolve() for _, d, _ in items if d is not None}) != len(items):
        raise ValueError("Choose distinct destinations")
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = None
        for i, job in enumerate(items):
            result = (future or pool.submit(process, job)).result()
            future = None
            if (
                i + 1 < len(items)
                and workers.available() > 4500
                and not workers.pressure()
                and os.getenv("PHOTO_OVERLAP") != "0"
            ):
                future = pool.submit(process, items[i + 1])
            yield result
