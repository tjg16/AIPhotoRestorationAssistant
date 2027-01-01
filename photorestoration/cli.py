import json
import argparse, sys, os, shutil
from pathlib import Path
from . import __version__, setup, models, ReviewRequired
from .engine import parser, run
from . import film, review
from PIL import Image, ImageOps
import pillow_heif, numpy as np

EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp", ".bmp"}


LEVELS = {"Vivid": 2.0, "Natural": 1.0, "Rich": 1.5, "Maximum": 2.5}
LEVEL_QUESTION = "What level of colorization would you like?"


def ask(question, legacy):
    if legacy and sys.stdin.isatty() and not sys.stderr.isatty():
        # Genealogy 5.1 captures both output streams, but inherits terminal input.
        with open("CONOUT$" if os.name == "nt" else "/dev/tty", "w") as terminal:
            print(question, file=terminal, end="", flush=True)
    else:
        print(question, file=sys.stderr, end="", flush=True)
    return sys.stdin.readline()


PROCESSING_QUESTION = (
    "Which processing option would you like?\n"
    "1. Fully Cloud AI Processing (requires individual visual review of every photo)\n"
    "2. Hybrid Intelligent (recommended default, selective cloud assistance)\n"
    "3. Local Processing Only (no external image processing)\n"
    "Choose 1, 2 or 3 [Enter for Hybrid Intelligent] "
)


def pick_route(legacy):
    answer = ask(PROCESSING_QUESTION, legacy)
    if not answer:
        parser.error("Missing processing choice")
    choice = answer.strip().casefold() or "2"
    for n, (route, title) in enumerate(
        zip(
            ("cloud", "hybrid", "local"),
            (
                "fully cloud ai processing",
                "hybrid intelligent",
                "local processing only",
            ),
        ),
        1,
    ):
        if choice in (str(n), route, title):
            return route
    parser.error("Choose 1, 2 or 3")


def choose_processing(opts, argv, legacy=False):
    if opts.inspect or opts.analyze or opts.mode == "archival" or opts.visual_reviewed:
        return
    if any(v == "--processing" or v.startswith("--processing=") for v in argv):
        return
    if not sys.stdin or not sys.stdin.isatty():
        return
    opts.route = pick_route(legacy)
    opts.processing = "intelligent"
    opts.hold_for_review = True


def route_request(opts, argv, source, output):
    route = getattr(opts, "route", "local")
    if route == "local":
        return None
    from . import workflow

    args = [str(source), "--route", route, "--rapidretouch", opts.rapidretouch]
    if output:
        args += ["-o", str(output)]
    else:
        args += ["-o", str(source.with_name(source.stem + "-restored.jpg"))]
    if opts.colorize is not None:
        args.append("--colorize" if opts.colorize else "--no-colorize")
    if opts.color_strength:
        args += ["--color-strength", str(opts.color_strength)]
    if opts.preview:
        args.append("--preview")
    if opts.no_album:
        args.append("--no-album")
    allowed = {
        "--no-album",
        "--rapidretouch",
        "--output",
        "-o",
        "--colorize",
        "--no-colorize",
        "--color-strength",
        "--preview",
        "--compact",
        "--thorough",
    }
    if any(x.startswith("-") and x.split("=")[0] not in allowed for x in argv):
        parser.error(
            "Use process with a reference or --processing intelligent for local-only options"
        )
    return workflow.main(args)


def choose_color(opts, legacy=False):
    """Resolve both choices before creating any output directory."""
    if opts.inspect or opts.analyze or opts.mode == "archival" or opts.bw:
        return
    if opts.colorize is None and (
        opts.tint or opts.hint or opts.palette or opts.color_model != "auto"
    ):
        opts.colorize = True
    prompted = opts.colorize is None
    if prompted:
        response = ask("Would you like the pictures colorized? (Yes/No) ", legacy)
        if legacy and not response and not sys.stdin.isatty():
            opts.colorize = False
            return
        answer = response.strip().casefold()
        if answer not in ("yes", "y", "no", "n"):
            parser.error("Answer Yes or No. No photo written.")
        opts.colorize = answer in ("yes", "y")
    if not opts.colorize or opts.color_strength is not None:
        return
    if not prompted and not (sys.stdin and sys.stdin.isatty()):
        # Preserve the behavior of scripts using --colorize without a terminal.
        return
    choices = ", ".join(f"{name} ({value:g})" for name, value in LEVELS.items())
    response = ask(
        f"{LEVEL_QUESTION} {choices}. Vivid recommended [Enter for Vivid] ", legacy
    )
    if not response:
        parser.error("Missing color level. No photo written.")
    answer = response.strip().casefold() or "vivid"
    for name, value in LEVELS.items():
        if answer in (name.casefold(), str(value), f"{value:g}"):
            opts.color_strength = value
            return
    parser.error("Choose Vivid, Natural, Rich or Maximum. No photo written.")


def group(command, args):
    p = argparse.ArgumentParser(prog="photo-restore " + command)
    p.add_argument("source", type=Path)
    p.add_argument("directory", type=Path)
    a, rest = p.parse_known_args(args)
    opts = parser.parse_args(["placeholder", *rest])
    if opts.visual_reviewed or opts.region is not None:
        p.error("Review each held image with restore and its own destination")
    if opts.output or opts.preview or opts.inspect or opts.focus_preview:
        p.error("Use --analyze or specify output directory only")
    if (
        opts.protect
        or opts.color_guide
        or opts.exclude_hint
        or opts.face_index
        or opts.hint
        or opts.tint
        or (command == "split" and opts.palette)
    ):
        p.error("Use individual color hints per photo or batch with a named palette")
    if opts.border or opts.patch or opts.fold or opts.stroke or opts.mask:
        p.error("Trace damage per photo")
    if opts.remove_mark:
        p.error("Use --remove-mark on individual photographs only")
    choose_processing(opts, rest)
    if getattr(opts, "route", "local") != "local":
        if command == "split":
            p.error("Split locally first with --processing intelligent")
        return route_request(opts, rest, a.source, a.directory)
    choose_color(opts)
    if command == "batch":
        if a.source.resolve() == a.directory.resolve():
            p.error("Choose a separate directory")
        jobs = [
            (f, None, a.directory / (f.name + "-restored.jpg"))
            for f in sorted(a.source.iterdir())
            if f.is_file()
            and not f.is_symlink()
            and f.suffix.lower() in EXT
            and not f.name.lower().endswith("-restored.jpg")
        ]
    else:
        if opts.scan:
            p.error("Cannot combine split and scan fusion")
        pillow_heif.register_heif_opener()
        with Image.open(a.source) as im:
            boxes = film.regions(np.array(ImageOps.exif_transpose(im).convert("RGB")))
        print("Detected boxes", boxes, file=sys.stderr)
        jobs = [
            (a.source, b, a.directory / f"{a.source.stem}-{i:02}-restored.jpg")
            for i, b in enumerate(boxes, 1)
        ]
    if not jobs:
        p.error("No input photos")
    if not opts.analyze:
        if opts.resume:
            if command == "batch":
                from .archive import digest

                if len({digest(f) for f, _, _ in jobs}) != len(jobs):
                    p.error("Resolve byte-identical inputs before verified resume")
            from .archive import receipt

            opts.receipts = {}
            opts.used_receipts = set()
            for f in a.directory.glob("*"):
                if f.suffix.lower() not in (".jpeg", ".jpg"):
                    continue
                record = receipt(f)
                if not record:
                    p.error(
                        "Unverified JPEG in resume folder. Preserve and reconcile existing edits first."
                    )
                if record:
                    if record[0] in opts.receipts:
                        p.error("Ambiguous duplicate receipts")
                    opts.receipts[record[0]] = f
        elif any(os.path.lexists(o) for _, _, o in jobs):
            p.error("Existing destination. Choose another directory.")
        a.directory.mkdir(exist_ok=True, parents=True)
    held = 0
    failures = 0
    colors = []
    import collections

    signals = collections.Counter()
    counts = dict(saved=0, verified=0, referred=0, screened=0)
    from .workers import prefetch

    for f, box, dest in prefetch(jobs):
        opts.visual_reviewed = False
        opts.source, opts.output = f, dest
        try:
            result = run(opts, box)
            if result:
                counts[
                    "verified" if opts.stages.get("verified_resume") else "saved"
                ] += 1
                counts["screened"] += int(bool(opts.review_report["screening"]))
                counts["referred"] += int(opts.review_report["visual_review"])
                if not opts.compact:
                    print(result)
                signals.update(opts.review_report["screening"])
                if opts.thorough and opts.colorize:
                    from .scene import lab, length

                    with Image.open(result) as im:
                        im.thumbnail((320, 320))
                        field = lab(np.asarray(im))
                    mid = (field[:, :, 0] > 20) & (field[:, :, 0] < 85)
                    if mid.any():
                        colors.append(
                            (dest.name, float(np.median(length(field[:, :, 1:])[mid])))
                        )

        except ReviewRequired as exc:
            print(
                json.dumps(review.compact(exc.report)) if opts.compact else exc,
                file=sys.stderr,
            )
            signals.update(exc.report["screening"])
            counts["screened"] += 1
            counts["referred"] += 1
            held += 1
        except (Exception, SystemExit) as exc:
            failures += 1
            print(f, "failed", exc, file=sys.stderr)
    if len(colors) >= 3:
        median = np.median([c for _, c in colors])
        for name, c in colors:
            if abs(c - median) > max(6, median * 0.65):
                print(
                    "Compare batch color intensity",
                    name,
                    round(c, 1),
                    "batch median",
                    round(float(median), 1),
                    file=sys.stderr,
                )
    if len(jobs) > 1 or opts.compact:
        print(
            json.dumps(
                dict(batch=counts, held=held, failed=failures, signals=dict(signals))
            ),
            file=sys.stderr,
        )
    return 1 if failures else (3 if held else 0)


def main():
    try:
        return dispatch()
    except KeyboardInterrupt:
        print(
            "Stopped. Completed JPEGs retained. Use --resume only with private receipts.",
            file=sys.stderr,
        )
        return 130
    except ReviewRequired as exc:
        print(
            json.dumps(review.compact(exc.report)) if "--compact" in sys.argv else exc,
            file=sys.stderr,
        )
        return 3


def dispatch():
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print(
            "photo-restore {album,rapidretouch,process,tune,reviewer,pilot,inventory,verify,restore,batch,split,genealogy,preflight,models,doctor,updates,benchmark,install-skill} ..."
        )
        print("Run photo-restore restore --help for image options.")
        return
    cmd = argv.pop(0)
    if cmd == "album":
        from . import album

        return album.main(argv)
    if cmd == "rapidretouch":
        from . import portrait

        p = argparse.ArgumentParser(prog="photo-restore rapidretouch")
        p.add_argument("action", choices=["status", "install"])
        args = p.parse_args(argv)
        if args.action == "install":
            portrait.install()
        print(portrait.revision() or "not installed")
        return
    if cmd == "process":
        from . import workflow

        return workflow.main(argv)
    if cmd == "tune":
        from . import workers

        p = argparse.ArgumentParser(prog="photo-restore tune")
        p.add_argument(
            "models",
            nargs="+",
            choices=["ddcolor", "artistic", "color", "deoldify", "naf", "scratch"],
        )
        p.add_argument("--profile", action="store_true")
        args = p.parse_args(argv)
        return workers.tune(args.models, args.profile)
    if cmd == "pilot":
        from . import pilot

        return pilot.run(argv)
    if cmd == "reviewer":
        from . import localvision

        p = argparse.ArgumentParser(prog="photo-restore reviewer")
        p.add_argument("action", choices=["install", "benchmark"])
        p.add_argument("names", choices=list(localvision.PACKS), nargs="+")
        args = p.parse_args(argv)
        return getattr(localvision, args.action)(args.names)
    if cmd == "--version":
        print(__version__)
        return
    if cmd in ("inventory", "verify"):
        from . import archive

        p = argparse.ArgumentParser(prog="photo-restore " + cmd)
        p.add_argument("files", type=Path, nargs="+")
        if cmd == "verify":
            p.add_argument("--sha256", required=True)
            args = p.parse_args(argv)
            if len(args.files) != 1:
                p.error("Choose one file")
            ok = archive.digest(args.files[0]) == args.sha256.lower()
            print(json.dumps({"match": ok}))
            return 0 if ok else 1
        pillow_heif.register_heif_opener()
        print(json.dumps(archive.inventory(p.parse_args(argv).files)))
        return
    if cmd == "preflight":
        p = argparse.ArgumentParser(prog="photo-restore preflight")
        p.add_argument(
            "names",
            nargs="*",
            help="Requested model keys. Default covers thorough processing, LaMa and full DDColor.",
        )
        names = p.parse_args(argv).names or [
            "yunet",
            "sface",
            "naf",
            "dbcnn_model",
            "lama",
            "ddcolor",
        ]
        if set(names) - models.MODELS.keys():
            p.error("Unknown model")
        print(json.dumps(setup.preflight(names), indent=2))
        return
    if cmd == "doctor":
        setup.doctor()
        return
    if cmd == "updates":
        p = argparse.ArgumentParser(prog="photo-restore updates")
        p.add_argument("--install", action="store_true")
        setup.updates(p.parse_args(argv).install)
        return
    if cmd == "benchmark":
        from .benchmark import benchmark

        from .benchmark import color_benchmark

        p = argparse.ArgumentParser(prog="photo-restore benchmark")
        p.add_argument(
            "--ratings",
            action="store_true",
            help="Compare adjudicated review routes from a JSON array on stdin",
        )
        p.add_argument("--color", nargs="+", type=Path)
        p.add_argument("--color-strength", type=float, default=1.0)
        args = p.parse_args(argv)
        if not 0.5 <= args.color_strength <= 2.5:
            p.error("Choose a strength from 0.5 to 2.5")
        if args.ratings:
            from .benchmark import evaluate

            print(json.dumps(evaluate(json.load(sys.stdin))))
        elif args.color:
            color_benchmark(args.color, args.color_strength)
        else:
            benchmark()
        return
    if cmd == "install-skill":
        p = argparse.ArgumentParser()
        p.add_argument("parent", type=Path)
        a = p.parse_args(argv)
        shutil.copytree(
            Path(__file__).parent / "ai-photo-restoration-assistant",
            a.parent / "ai-photo-restoration-assistant",
        )
        return
    if cmd == "models":
        p = argparse.ArgumentParser()
        p.add_argument("--accept-noncommercial", action="store_true")
        p.add_argument("--verify", action="store_true")
        p.add_argument("names", nargs="*")
        a = p.parse_args(argv)
        names = a.names or [
            n
            for n in models.MODELS
            if n != "scratch"
            and n not in models.EXTRA_COLORS
            and (n != "face" or a.accept_noncommercial)
        ]
        if set(names) - models.MODELS.keys():
            p.error("Available models: " + ", ".join(models.MODELS))
        setup.install(names, a.accept_noncommercial, a.verify)
        return
    if cmd in ("batch", "split"):
        return group(cmd, argv)
    if cmd == "genealogy":
        p = argparse.ArgumentParser()
        p.add_argument("project", type=Path)
        p.add_argument("source", type=Path)
        p.add_argument("--reviewed", required=True, action="store_true")
        a, extra = p.parse_known_args(argv)
        from .genealogy import derivative

        opts = parser.parse_args([str(a.source), *extra])
        choose_processing(opts, extra, legacy=True)
        if getattr(opts, "route", "local") != "local":
            p.error(
                "Genealogy requires local processing. Use --processing intelligent or process a separate authorized copy."
            )
        if opts.processing != "intelligent":
            extra.extend(["--processing", opts.processing])
        if opts.hold_for_review:
            extra.append("--hold-for-review")
        choose_color(opts, legacy=True)
        if opts.colorize is not None:
            extra.append("--colorize" if opts.colorize else "--no-colorize")
        if opts.colorize and opts.color_strength is not None:
            extra.extend(["--color-strength", str(opts.color_strength)])
        print(derivative(a.project, a.source, a.reviewed, extra))
        return
    if cmd != "restore":
        parser.error("Unknown command " + cmd)
    options = parser.parse_args(argv)
    choose_processing(options, argv)
    if getattr(options, "route", "local") != "local":
        return route_request(options, argv, options.source, options.output)
    choose_color(options)
    dest = run(options)
    if dest:
        print(dest)
        if options.compact:
            print(json.dumps(review.compact(options.review_report)), file=sys.stderr)
