"""Public interface. Model setup and update checks are explicit operations."""

from .review import ReviewRequired as ReviewRequired

__version__ = "1.5.0"


def restore(source, output=None, **options):
    """Return the one verified JPEG path. Options follow the restore CLI."""
    from .engine import run, parser
    from pathlib import Path

    argv = [str(Path(source).resolve())]
    if output is not None:
        argv += ["--output", str(output)]
    for key, value in options.items():
        switch = "--" + key.replace("_", "-")
        if (
            key in ("analyze", "inspect", "preview", "source", "output", "help")
            or switch not in parser._option_string_actions
        ):
            raise TypeError("Unsupported option " + key)
        if key == "palette" and isinstance(value, dict):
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
            "fold",
        )
        for item in value if repeated else [value]:
            argv.append(switch)
            argv.extend(map(str, item if isinstance(item, (list, tuple)) else [item]))
    try:
        return run(parser.parse_args(argv))
    except SystemExit as e:
        raise ValueError("Invalid options or failed restoration checks") from e
