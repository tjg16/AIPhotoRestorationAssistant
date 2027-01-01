"""Public interface. Model setup and update checks are explicit operations."""

from .review import ReviewRequired as ReviewRequired, ReviewSession as ReviewSession

__version__ = "1.8.0"


def restore(source, output=None, *, report=None, session=None, **options):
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
