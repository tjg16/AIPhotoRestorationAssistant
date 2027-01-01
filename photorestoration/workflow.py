"""User-facing processing routes. External providers are opt-in per invocation."""

import hashlib, argparse, base64, io, json, subprocess, sys
from pathlib import Path
from PIL import Image
from . import hybrid as h


def request(rgb, route, strength):
    """Strip metadata. Hybrid uses a reduced full-frame reference."""
    if route == "hybrid":
        rgb = h.assess.small(rgb, 1800)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, "PNG")
    color = (
        f"Estimate realistic color at intensity {strength}/2.5."
        if strength
        else "Preserve original tones."
    )
    return buf.getvalue(), (
        "Repair dust, creases and fading in this family photograph. "
        + color
        + " Return only the same full frame. Preserve every person, facial feature, expression, age, gender presentation, pose, garment, object and inscription. Leave uncertain faces soft. Do not invent detail."
    )


def external(executable, job):
    data, prompt = job
    return subprocess.run(
        [str(executable.resolve()), prompt],
        input=data,
        stdout=subprocess.PIPE,
        check=True,
        timeout=600,
    ).stdout


def main(argv):
    from . import cli

    p = argparse.ArgumentParser(prog="photo-restore process")
    p.add_argument("source", type=Path)
    p.add_argument("-o", "--output", type=Path)
    p.add_argument("--route", choices=h.ROUTES)
    p.add_argument(
        "--rapidretouch",
        choices=("auto", "off", "on"),
        default="auto",
        help="Optional local portrait finishing. On requires a verified engine.",
    )
    p.add_argument("--plan", action="store_true")
    p.add_argument("--window", action="store_true")
    p.add_argument("--no-album", action="store_true")
    p.add_argument("--preview", action="store_true")
    p.add_argument("--approve", help="Exact token after reviewing one preview")
    provider = p.add_mutually_exclusive_group()
    provider.add_argument("--reference", type=Path)
    provider.add_argument(
        "--provider", type=Path, help="Trusted image editor executable"
    )
    p.add_argument("--allow-upload", action="store_true")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--workers", type=int, choices=(1, 2, 3), default=2)
    color = p.add_mutually_exclusive_group()
    color.add_argument("--colorize", action="store_true", default=None)
    color.add_argument("--no-colorize", dest="colorize", action="store_false")
    p.add_argument("--color-strength", type=float, choices=[1, 1.5, 2, 2.5])
    p.add_argument("--lock", action="append", nargs=4, type=int, default=[])
    p.add_argument("--scratch", action="append", nargs="+", type=int, default=[])
    p.add_argument("--extensive", action="store_true")
    a = p.parse_args(argv)
    if a.route is None:
        a.route = cli.pick_route(False) if sys.stdin.isatty() else "hybrid"
    if a.colorize is None and not sys.stdin.isatty() and not a.plan:
        p.error("Specify --colorize or --no-colorize")
    if not a.plan:
        opts = cli.parser.parse_args([str(a.source)])
        opts.colorize = a.colorize
        opts.color_strength = a.color_strength
        cli.choose_color(opts)
        a.colorize = opts.colorize
        a.color_strength = opts.color_strength
    if a.color_strength and not a.colorize:
        p.error("Use --colorize with strength")
    strength = (a.color_strength or 2) if a.colorize else 0
    group = a.source.is_dir()
    if group and (
        a.approve
        or a.lock
        or a.scratch
        or a.extensive
        or a.reference
        and not a.reference.is_dir()
    ):
        p.error("Review and guide one image at a time")
    if a.window and (a.preview or a.approve or a.plan):
        p.error("Choose a review window or a non-interactive operation")
    if a.approve and (a.preview or a.plan or a.provider or not a.reference):
        p.error("Approve one reviewed reference only")
    if a.route == "local" and (a.provider or a.reference or a.allow_upload):
        p.error("Local Processing Only cannot use a cloud provider or reference")
    if a.allow_upload and not a.provider:
        p.error("Specify a provider")
    if a.provider and not a.plan and not (a.allow_upload and (a.preview or a.window)):
        p.error("Provider needs --allow-upload and --window or --preview")
    if not a.plan and not a.preview and not a.output:
        p.error("Specify -o")
    files = (
        sorted(
            x
            for x in a.source.iterdir()
            if x.is_file()
            and not x.is_symlink()
            and x.suffix.lower() in cli.EXT
            and not x.name.lower().endswith("-restored.jpg")
        )
        if group
        else [a.source]
    )
    if not files:
        p.error("No source images")
    if group and a.output and a.output.resolve() == a.source.resolve():
        p.error("Choose a separate destination")
    hashes = {}
    if (
        a.reference
        and a.reference.is_dir()
        and len({f.stem.casefold() for f in files}) != len(files)
    ):
        p.error("Duplicate stems require individual reference matching")
    jobs = []
    for src in files:
        data = src.read_bytes()
        hashes[src] = hashlib.sha256(data).digest()
        decision = (
            h.plan(h.read(data), a.route, a.colorize)
            if a.route != "local"
            else dict(route="local", reasons=[])
        )
        if a.reference:
            decision["route"] = a.route
        jobs.append((src, decision))
    if a.plan:
        for src, d in jobs:
            print(json.dumps(dict(source=str(src), **d)))
        return
    cloud = [src for src, d in jobs if d["route"] != "local"]
    if cloud and not (a.reference or a.provider):
        print(
            json.dumps(dict(reference_required=list(map(str, cloud)))), file=sys.stderr
        )
        return 3

    held = False

    def review(src, ref):
        nonlocal held
        if isinstance(ref, Path) and ref.is_dir():
            ref = ref / (src.stem + "-cloud.jpg")
        item = h.candidate(
            src,
            ref,
            route=a.route,
            strength=strength,
            protect=a.lock,
            scratches=a.scratch,
            extensive=a.extensive,
            rapidretouch=a.rapidretouch,
            no_album=a.no_album,
        )
        if item.digest != hashes[src]:
            raise ValueError("Input changed since planning")
        if a.window:
            from .desk import decide

            review_report = dict(
                stages={"focus": item.report["focus"]},
                source=src.name,
                reasons=["Check every person and inscription", str(item.report)],
            )
            if decide(h.read(src.read_bytes()), h.read(item.jpeg), review_report):
                dest = a.output / (src.name + "-restored.jpg") if group else a.output
                print(item.publish(dest, item.token))
            else:
                held = True
        elif a.approve:
            print(item.publish(a.output, a.approve))
        else:
            held = True
            print(
                json.dumps(
                    dict(
                        source=str(src),
                        report=item.report,
                        token=item.token,
                        jpeg=base64.b64encode(item.jpeg).decode(),
                    )
                ),
                flush=True,
            )

    if a.provider:

        def submit(src):
            data = src.read_bytes()
            if hashlib.sha256(data).digest() != hashes[src]:
                raise ValueError("Source changed before upload")
            return external(a.provider, request(h.read(data), a.route, strength))

        for src, ref in h.schedule(
            [(s, s) for s in cloud],
            submit,
            consent=a.allow_upload,
            workers=a.workers,
            limit=a.limit,
        ):
            review(src, ref)
    else:
        for src in cloud:
            review(src, a.reference)
    for src, d in jobs:
        if d["route"] != "local":
            continue
        if a.lock or a.scratch or a.extensive:
            p.error("Local edits use restore --protect or --stroke")
        dest = (
            a.output / (src.name + "-restored.jpg") if group and a.output else a.output
        )
        args = [
            str(src),
            "--processing",
            "intelligent",
            "--hold-for-review",
            "--thorough",
            "--rapidretouch",
            a.rapidretouch,
            "--compact",
        ]
        args += (
            ["--colorize", "--color-strength", str(strength)]
            if strength
            else ["--no-colorize"]
        )
        if a.no_album:
            args.append("--no-album")
        args += ["--preview"] if a.preview else ["-o", str(dest)]
        if a.window:
            args.append("--window")
        try:
            result = cli.run(cli.parser.parse_args(args))
        except cli.ReviewRequired as exc:
            print(json.dumps(cli.review.compact(exc.report)), file=sys.stderr)
            held = True
            continue
        if result:
            print(result)
    return 3 if held else 0
