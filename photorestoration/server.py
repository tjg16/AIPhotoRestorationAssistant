"""Local MCP stdio. Expose only explicitly scoped operations."""

from pathlib import Path
import argparse, contextlib, io, threading
from typing import Literal
from mcp.server.fastmcp import FastMCP
from .cli import EXT, LEVELS, LEVEL_QUESTION
from .engine import parser, run
from . import ReviewRequired


def create(root):
    root = Path(root).resolve(strict=True)
    if not root.is_dir() or root == Path(root.anchor):
        raise ValueError("Choose a dedicated photo directory")
    service = FastMCP("AI Photo Restoration Assistant")
    lock = threading.Lock()

    def source(name):
        p = (root / name).resolve(strict=True)
        if not p.is_relative_to(root) or p.suffix.lower() not in EXT or not p.is_file():
            raise ValueError("Select a photo inside the configured directory")
        return p

    @service.tool()
    def analyze_photo(photo: str) -> str:
        """Analyze an authorized relative photo path without saving files."""
        with lock, contextlib.redirect_stderr(io.StringIO()) as output:
            run(parser.parse_args([str(source(photo)), "--analyze"]))
            return output.getvalue()

    @service.tool()
    def restore_photo(
        photo: str,
        mode: Literal["faithful", "archival", "enhanced", "reconstructed"] = "faithful",
        colorize: bool | None = None,
        color_model: Literal[
            "auto", "adaptive", "blend", "ddcolor", "artistic", "deoldify", "tiny"
        ] = "auto",
        color_strength: float | None = None,
        stroke: list[tuple[int, int, int, int, int]] | None = None,
        remove_mark: list[tuple[int, int, int, int, int]] | None = None,
        tint: list[tuple[int, int, int, int, int, int, int]] | None = None,
        fold: list[tuple[int, int, int, int, int]] | None = None,
        hint: list[tuple[int, int, int, int, int, int]] | None = None,
        source_kind: Literal[
            "auto", "mono", "sepia", "color", "hand", "faded"
        ] = "auto",
        processing: Literal["automatic", "intelligent", "expert"] = "intelligent",
        visual_reviewed: bool = False,
        thorough: bool = False,
        protect: list[tuple[int, int, int, int]] | None = None,
        exclude_hint: list[tuple[int, int, int]] | None = None,
        palette: dict | None = None,
        strict_review: bool = False,
        no_provenance: bool = False,
        receipt: bool = False,
        resume: bool = False,
        border: bool = False,
        reviewer: Literal["auto", "small", "qwen", "off"] = "auto",
        compact: bool = False,
        region_gains: tuple[float, float, float] = (1, 1, 1),
        orient: bool = False,
        glare: bool = False,
        stains: bool = False,
        film: Literal["negative", "positive", "slide"] = "positive",
        color_guide: dict | None = None,
    ) -> dict:
        """Offer Local Intelligent (recommended, flagged photos only), Local Automatic (no visual review), or Expert Restoration (requires individual visual review of every photo). Only confirm visual_reviewed after actual review. Ask once per job whether to colorize (Yes/No), then ask for strength on Yes (Vivid 2.0 recommended). Pass the answers for each photo. Keep faces authentic. Confirm later marks before remove_mark (x1,y1,x2,y2,width). Ask for known colors before tint (left,top,right,bottom,R,G,B). Never overwrite."""
        if colorize is None and mode != "archival":
            return {
                "question": "Would you like the pictures colorized? (Yes/No)",
                "choices": ["Yes", "No"],
                "saved": False,
            }
        if colorize and color_strength is None and mode != "archival":
            return dict(
                question=LEVEL_QUESTION,
                choices=list(LEVELS),
                recommended="Vivid",
                strengths=LEVELS,
                saved=False,
            )
        with lock, contextlib.redirect_stderr(io.StringIO()) as output:
            args = parser.parse_args([str(source(photo))])
            (
                args.mode,
                args.colorize,
                args.orient,
                args.glare,
                args.stains,
                args.film,
            ) = mode, colorize, orient, glare, stains, film
            args.color_model = color_model
            args.color_strength = color_strength
            args.stroke, args.remove_mark, args.tint = stroke, remove_mark, tint
            import json

            args.palette = json.dumps(palette) if palette is not None else None
            args.color_guide = (
                json.dumps(color_guide) if color_guide is not None else None
            )
            args.exclude_hint = exclude_hint
            args.protect = protect
            args.strict_review = strict_review
            args.no_provenance = no_provenance
            args.receipt, args.resume = receipt, resume
            args.fold = fold
            args.source_kind, args.hint = source_kind, hint
            args.processing = processing
            args.visual_reviewed = visual_reviewed
            args.hold_for_review = True
            from . import review

            args.border = border
            args.reviewer = reviewer
            args.region_gains = list(region_gains)
            args.compact = compact
            args.brief = True
            args.thorough = thorough
            if mode == "archival" and (colorize or glare or stains):
                raise ValueError("Use faithful for repairs")
            try:
                dest = run(args)
            except ReviewRequired as exc:
                return dict(
                    saved=False,
                    review=review.compact(exc.report) if compact else exc.report,
                )
            except SystemExit as exc:
                raise ValueError(output.getvalue().splitlines()[-1]) from exc
            return dict(
                file=dest.relative_to(root).as_posix(),
                saved=True,
                review=review.compact(args.review_report)
                if compact
                else args.review_report,
                assessment=output.getvalue(),
            )

    return service


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    create(p.parse_args().root).run(transport="stdio")


if __name__ == "__main__":
    main()
