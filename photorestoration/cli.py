import argparse, sys, os, shutil
from pathlib import Path
from . import __version__, setup, models
from .engine import parser, run
from . import film
from PIL import Image, ImageOps
import pillow_heif, numpy as np

EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp", ".bmp"}


def group(command, args):
    p = argparse.ArgumentParser(prog="photo-restore " + command)
    p.add_argument("source", type=Path)
    p.add_argument("directory", type=Path)
    a, rest = p.parse_known_args(args)
    opts = parser.parse_args(["placeholder", *rest])
    if opts.output or opts.preview or opts.inspect:
        p.error("Use --analyze or specify output directory only")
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
        if any(os.path.lexists(o) for _, _, o in jobs):
            p.error("Existing destination. Choose another directory.")
        a.directory.mkdir(exist_ok=True, parents=True)
    failures = 0
    for f, box, dest in jobs:
        opts.source, opts.output = f, dest
        try:
            result = run(opts, box)
            if result:
                print(result)
        except (Exception, SystemExit) as exc:
            failures += 1
            print(f, "failed", exc, file=sys.stderr)
    return int(bool(failures))


def main():
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print(
            "photo-restore {restore,batch,split,genealogy,models,doctor,updates,benchmark,install-skill} ..."
        )
        print("Run photo-restore restore --help for image options.")
        return
    cmd = argv.pop(0)
    if cmd == "--version":
        print(__version__)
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
            n for n in models.MODELS if n != "face" or a.accept_noncommercial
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

        print(derivative(a.project, a.source, a.reviewed, extra))
        return
    if cmd != "restore":
        parser.error("Unknown command " + cmd)
    options = parser.parse_args(argv)
    dest = run(options)
    if dest:
        print(dest)
