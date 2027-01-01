"""Private derivative handoff. No changes to the tree or evidence inventory."""

from pathlib import Path
import hashlib, json
from .engine import parser, run
from . import __version__, review


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def derivative(project, source, reviewed=False, extra=()):
    if not reviewed:
        raise ValueError(
            "Review rights, living privacy and visible identifiers before use"
        )
    root = Path(project).resolve(strict=True)
    photos = root / "04_Photographs"
    src = Path(source).resolve(strict=True)
    if (
        photos.is_symlink()
        or not src.is_relative_to(photos)
        or src.is_relative_to(photos / "Restored")
    ):
        raise ValueError("Choose an original under project/04_Photographs")
    dest = (
        photos
        / "Restored"
        / src.relative_to(photos).parent
        / (src.name + "-restored.jpg")
    )
    if dest.parent.resolve() != dest.parent:
        raise ValueError("Linked output directories are not supported")
    args = parser.parse_args([str(src), *extra])
    if (
        args.output
        or args.inspect
        or args.preview
        or args.analyze
        or args.focus_preview
    ):
        raise ValueError("Use the managed derivative destination")
    args.output = dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    before = digest(src)
    run(args)
    if digest(src) != before:
        raise ValueError("Source changed during handoff")
    return json.dumps(
        dict(
            source=src.relative_to(root).as_posix(),
            source_sha256=before,
            file=dest.relative_to(root).as_posix(),
            sha256=digest(dest),
            version=__version__,
            description="Private restored derivative. Review before display. No independent evidence.",
            colorized=bool(args.colorize),
            estimated_colors=args.stages.get("inference"),
            evidence_status="interpretive derivative",
            private_job_id=args.job,
            reconstruction=args.mode == "reconstructed",
            review_required=True,
            processing_review=review.compact(args.review_report)
            if args.compact
            else args.review_report,
        )
    )
