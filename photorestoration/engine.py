import argparse, io, os, base64, tempfile
from pathlib import Path

from PIL import Image, ImageOps, ImageCms
import pillow_heif
import cv2 as cv
import numpy as np
from . import models, assess, enhance, film, finish, scene, retouch, review

p = argparse.ArgumentParser(description="One local JPEG per photo. No overwrite.")
p.add_argument("source", type=Path)
p.add_argument("-o", "--output", type=Path)
p.add_argument(
    "--mode",
    choices=["archival", "faithful", "enhanced", "reconstructed"],
    default="faithful",
)
p.add_argument(
    "--stroke",
    action="append",
    nargs=5,
    type=int,
    metavar=("X1", "Y1", "X2", "Y2", "WIDTH"),
)
p.add_argument(
    "--remove-mark",
    nargs=5,
    action="append",
    type=int,
    metavar=("X1", "Y1", "X2", "Y2", "WIDTH"),
    help="Remove an approved later annotation, overriding OCR only inside the selection",
)
p.add_argument(
    "--color-strength",
    type=float,
    help="Color strength, 0.5 to 2.5 (1 Natural, 1.5 Rich, 2 Vivid recommended, 2.5 Maximum)",
)
p.add_argument(
    "--raw-color", action="store_true", help="Skip normalization of estimated colors"
)
p.add_argument("--mask", type=Path, help="White marks damage in the oriented source")
p.add_argument("--faces", type=float, default=0, help="CodeFormer blend, 0 to 0.5")
p.add_argument("--scale", type=int, choices=[1, 2, 4], default=1)
p.add_argument("--denoise", action="store_true")
color = p.add_mutually_exclusive_group()
color.add_argument(
    "--colorize",
    action="store_true",
    default=None,
    help="Yes, infer color for the entire job",
)
color.add_argument(
    "--no-colorize",
    action="store_false",
    dest="colorize",
    default=None,
    help="No, retain original coloring",
)
p.add_argument(
    "--color-model",
    choices=("auto", "blend", "ddcolor", "artistic", "deoldify", "tiny"),
    default="auto",
)
p.add_argument(
    "--thorough",
    action="store_true",
    help="Check multiple damage scales and compare extra treatments",
)
p.add_argument("--bw", action="store_true")
p.add_argument("--rotate", type=float, default=0, help="Degrees counterclockwise")
p.add_argument("--crop", nargs=4, type=int, metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"))
p.add_argument(
    "--print-size",
    nargs=2,
    type=float,
    metavar=("WIDTH", "HEIGHT"),
    help="Inches, white padding",
)
p.add_argument("--dpi", type=int, default=300)
p.add_argument("--preview", action="store_true", help="Emit base64 JPEG to stdout only")
p.add_argument(
    "--inspect", action="store_true", help="Show source dimensions without writing"
)
p.add_argument("--reference", type=Path)
p.add_argument(
    "--perspective",
    choices=["auto", "on", "off"],
    default="off",
    help="auto detects a photographed print boundary, on requires one",
)
p.add_argument("--deblur", choices=["auto", "on", "off"], default="auto")
p.add_argument("--balance", choices=["auto", "on", "off"], default="auto")
p.add_argument("--no-auto-repair", action="store_true")
p.add_argument("--analyze", action="store_true")
p.add_argument("--face-index", type=int, action="append")
p.add_argument("--scan", type=Path, action="append", default=[])
p.add_argument("--film", choices=["positive", "negative", "slide"], default="positive")
p.add_argument("--orient", action="store_true")
p.add_argument("--ocr", choices=["off", "auto", "on"], default="auto")
p.add_argument("--glare", action="store_true")
p.add_argument("--stains", action="store_true")
p.add_argument(
    "--tint",
    action="append",
    nargs=7,
    type=int,
    metavar=("L", "T", "R", "B", "RED", "GREEN", "BLUE"),
)
p.add_argument(
    "--source-kind",
    choices=["auto", "mono", "sepia", "faded", "color", "hand"],
    default="auto",
)
p.add_argument(
    "--hint",
    nargs=6,
    type=int,
    action="append",
    metavar=("X", "Y", "RADIUS", "R", "G", "B"),
)
p.add_argument("--palette", help="Private JSON string of colors and per-photo seeds")
p.add_argument(
    "--color-reference", type=Path, help="Authorized photo for palette swatches"
)
p.add_argument(
    "--fold",
    nargs=5,
    action="append",
    type=int,
    metavar=("X1", "Y1", "X2", "Y2", "WIDTH"),
    help="Trace a paper bend with surviving detail",
)
p.add_argument("--scratch-detector", choices=("auto", "on", "off"), default="auto")
p.add_argument(
    "--processing",
    choices=("automatic", "intelligent", "expert"),
    default="intelligent",
    help="Local Automatic, Local Intelligent (recommended default), or Expert Restoration (requires individual visual review of every photo)",
)
p.add_argument(
    "--hold-for-review",
    action="store_true",
    help="Withhold flagged intelligent results for individual review",
)
p.add_argument(
    "--visual-reviewed",
    action="store_true",
    help="Confirm individual visual review of this photo before saving",
)
p.add_argument(
    "--brief",
    action="store_true",
    help="Limit successful restoration diagnostics to review decisions",
)
p.add_argument(
    "--region",
    nargs=4,
    type=int,
    metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"),
    help="Resume one split print using its reported rectangle",
)
parser = p


def run(a, region=None):
    import contextlib, sys

    review.start(a)
    if a.region is not None:
        if region is not None or a.output is None and not (a.preview or a.analyze):
            raise ValueError("Use --region with an individual output path")
        region = a.region
    if not a.brief or a.analyze or a.inspect:
        return render(a, region)
    original_stderr = sys.stderr
    with contextlib.redirect_stderr(io.StringIO()) as diagnostics:
        try:
            result = render(a, region)
        except review.ReviewRequired:
            raise
        except BaseException:
            print(diagnostics.getvalue(), file=original_stderr, end="")
            raise
    if a.review_report and (a.reasons or a.visual_reviewed or a.processing == "expert"):
        import json

        print(json.dumps(a.review_report), file=sys.stderr)
    return result


def render(a, region=None):
    if a.faces and not os.environ.get("PHOTO_NONCOMMERCIAL") == "1":
        raise ValueError(
            "CodeFormer requires PHOTO_NONCOMMERCIAL=1 after reviewing S-Lab terms"
        )
    if a.face_index and not a.faces:
        raise ValueError("Specify --faces for individual restoration")
    if a.color_strength is None:
        a.color_strength = 1.0
    if not 0.5 <= a.color_strength <= 2.5 or (a.color_strength != 1 and not a.colorize):
        raise ValueError("Use --colorize with strength between 0.5 and 2.5")
    if a.palette == "env":
        a.palette = os.environ.get("PHOTO_PALETTE")
        if not a.palette:
            raise ValueError("Missing PHOTO_PALETTE JSON")
    if a.color_reference and not a.palette:
        raise ValueError("Color reference requires a palette")
    if (a.hint or a.palette) and not a.colorize:
        raise ValueError("Color hints require --colorize")
    if a.tint and not a.colorize:
        raise ValueError("Use --colorize with --tint")
    if a.mode == "archival" and (
        a.glare or a.stains or a.scan or a.remove_mark or a.fold
    ):
        raise ValueError("Choose faithful for repairs")
    dest = a.output or a.source.with_name(a.source.stem + "-restored.jpg")
    if dest.suffix.lower() != ".jpg" or (
        os.path.lexists(dest) and not (a.preview or a.inspect or a.analyze)
    ):
        p.error("Choose a new .jpg path. Existing files are protected.")
    if a.bw and a.colorize:
        p.error("Choose one color treatment")
    if not 0 <= a.faces <= 0.5 or (a.faces and a.mode != "reconstructed"):
        p.error("Face synthesis requires reconstructed mode, blend <= 0.5")
    if a.mode == "archival" and (
        a.reference
        or a.balance == "on"
        or a.deblur == "on"
        or a.mask
        or a.stroke
        or a.denoise
        or a.scale != 1
        or a.colorize
        or a.bw
    ):
        p.error("Archival mode excludes restoration effects")
    if not 72 <= a.dpi <= 1200:
        p.error("Invalid DPI")
    pillow_heif.register_heif_opener()
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
    with Image.open(a.source) as raw:
        if raw.width * raw.height > 80000000:
            p.error("Use a smaller working scan under 80 MP")
        if getattr(raw, "n_frames", 1) > 1 and raw.format not in ("HEIF", "MPO"):
            p.error("Select one frame first")
        im = ImageOps.exif_transpose(raw)
        if region:
            l, t, r, b = region
            if not (0 <= l < r <= im.width and 0 <= t < b <= im.height):
                raise ValueError("Invalid split rectangle")
            im = im.crop(region)
        if a.inspect:
            print(im.size, im.mode, "ICC", bool(im.info.get("icc_profile")))
            return
        icc = im.info.get("icc_profile")
        if im.has_transparency_data:
            rgba = im.convert("RGBA")
            im = Image.new("RGB", rgba.size, "white")
            im.paste(rgba, mask=rgba.getchannel("A"))
        if icc:
            im = ImageCms.profileToProfile(
                im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), profile, outputMode="RGB"
            )
        elif im.mode.startswith("I;16"):
            im = Image.fromarray(
                (np.asarray(im) / 257).round().astype("uint8")
            ).convert("RGB")
        else:
            im = im.convert("RGB")
    rgb = film.develop(np.array(im), a.film)
    if a.scan:
        rgb = film.fuse(rgb, a.scan)
    mono = np.array_equal(rgb[:, :, 0], rgb[:, :, 1]) and np.array_equal(
        rgb[:, :, 1], rgb[:, :, 2]
    )
    w, h = im.size
    original = rgb
    if a.fold:
        rgb = retouch.flatten(rgb, a.fold)
    marks = None
    if a.remove_mark:
        marks = np.zeros((h, w), np.uint8)
        for x, y, u, v, t in a.remove_mark:
            if not (
                0 <= x < w
                and 0 <= u < w
                and 0 <= y < h
                and 0 <= v < h
                and 1 <= t <= max(w, h)
            ):
                p.error("Invalid removal coordinates")
            cv.line(marks, (x, y), (u, v), 255, t)
        if marks.mean() > 255 * 0.1:
            p.error("Use precise selections for added marks")
    if a.mask or a.stroke or a.remove_mark:
        rgb = rgb.copy()
        mask = np.zeros((h, w), np.uint8)
        if a.mask:
            with Image.open(a.mask) as m:
                if m.size != im.size:
                    p.error("Mask size mismatch")
                mask = (np.array(m.convert("L")) > 127).astype("uint8") * 255
        for x, y, u, v, t in a.stroke or []:
            if not (
                0 <= x < w
                and 0 <= u < w
                and 0 <= y < h
                and 0 <= v < h
                and 1 <= t <= max(w, h)
            ):
                p.error("Invalid stroke")
            cv.line(mask, (x, y), (u, v), 255, t)
        if marks is not None:
            mask = cv.bitwise_or(mask, marks)
        if not np.any(mask) or mask.mean() > 255 * 0.4:
            p.error("Check damage selection")
        if a.mode == "reconstructed":
            rgb = (
                retouch.reconstruct(rgb, mask)
                if a.thorough
                else finish.repair_regions(rgb, mask, models.repair)
            )
        else:
            rgb = cv.inpaint(rgb, mask, 3, cv.INPAINT_TELEA)
    turns = film.orient(original) if a.orient else 0
    transform = (
        assess.rectify(original, a.perspective == "on")
        if a.perspective != "off"
        else None
    )

    def geometry(arr):
        if transform:
            arr = cv.warpPerspective(arr, *transform, flags=cv.INTER_CUBIC)
        if turns:
            arr = np.ascontiguousarray(np.rot90(arr, turns))
        if a.rotate:
            arr = np.array(
                Image.fromarray(arr).rotate(
                    a.rotate, Image.Resampling.BICUBIC, expand=True, fillcolor="white"
                )
            )
        if a.crop:
            l, t, r, b = a.crop
            if not (0 <= l < r <= arr.shape[1] and 0 <= t < b <= arr.shape[0]):
                p.error("Invalid crop")
            arr = arr[t:b, l:r].copy()
        return arr

    source = geometry(original)
    rgb = source if rgb is original else geometry(rgb)
    guard = None
    protected = None
    if a.mode != "archival" or a.analyze:
        guard = assess.Guard(source, a.reference)
        if a.face_index and any(i < 1 or i > len(guard.rows) for i in a.face_index):
            raise ValueError("Face index outside detected range")
        if a.analyze:
            assess.log("Face boxes", [r[:4].astype(int).tolist() for r in guard.rows])
        protected = film.text_mask(source, a.ocr)
        if marks is not None:
            selected = geometry(cv.cvtColor(marks, cv.COLOR_GRAY2RGB))[:, :, 0] > 127
            if a.rotate:
                # White padding from the RGB rotation is outside the original.
                selected &= (
                    geometry(cv.cvtColor(255 - marks, cv.COLOR_GRAY2RGB))[:, :, 0] < 128
                )
            protected[selected] = 0
            assess.log("Approved annotation pixels", int(selected.sum()))
        if a.glare or a.stains:
            rgb = film.clean(rgb, guard.all_rows, protected, a.glare, a.stains)
        kind = scene.classify(source) if a.source_kind == "auto" else a.source_kind
        assess.log("Print type estimate", kind)
        if not a.no_auto_repair and (
            a.scratch_detector == "on"
            or (
                a.thorough
                and a.scratch_detector == "auto"
                and models.filename("scratch").is_file()
            )
        ):
            extra = retouch.scratch_mask(rgb, guard.all_rows, protected, a.reasons)
            if extra.any() and not a.analyze:
                rgb = retouch.mend(rgb, extra)
        rgb = enhance.restore(rgb, a, guard)
        if a.analyze:
            review.finish(a, region)
            return
    if a.colorize and not a.raw_color and (a.thorough or a.source_kind != "auto"):
        rgb = scene.restore(rgb, guard.all_rows, kind, a.color_model, a.color_strength)
    elif a.colorize:
        light = None
        if not a.raw_color:
            light = cv.cvtColor(rgb.astype("float32") / 255, cv.COLOR_RGB2Lab)[
                :, :, 0
            ].copy()
        rgb = models.colorize(rgb, a.color_model)
        if not a.raw_color:
            rgb = finish.normalize(rgb, guard.all_rows, light)
            assess.log("Normalized inferred color using original lightness")
        rgb = finish.vibrance(rgb, guard.all_rows, a.color_strength)
    hints = list(a.hint or [])
    if a.palette:
        reference = None
        if a.color_reference:
            with Image.open(a.color_reference) as raw:
                if raw.width * raw.height > 80000000:
                    raise ValueError("Oversized reference")
                ref = ImageOps.exif_transpose(raw)
                if ref.info.get("icc_profile"):
                    ref = ImageCms.profileToProfile(
                        ref,
                        ImageCms.ImageCmsProfile(io.BytesIO(ref.info["icc_profile"])),
                        profile,
                        outputMode="RGB",
                    )
                reference = np.array(ref.convert("RGB"))
        hints.extend(scene.palette_hints(a.palette, a.source.name, reference))
    if hints:
        rgb = scene.hint_colors(rgb, hints)
    if a.tint:
        rgb = film.palette(rgb, a.tint)
    if protected is not None and protected.any():
        rgb = rgb.copy()
        rgb[protected > 0] = source[protected > 0]
    if a.scale > 1:
        scaled = models.enlarge(rgb, a.scale)
        if protected is not None and protected.any():
            keep = (
                cv.resize(
                    protected, scaled.shape[1::-1], interpolation=cv.INTER_NEAREST
                )
                > 0
            )
            scaled[keep] = cv.resize(
                source, scaled.shape[1::-1], interpolation=cv.INTER_LANCZOS4
            )[keep]
        rgb = scaled
    if a.bw or (mono and not a.colorize):
        rgb = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
    out = Image.fromarray(rgb).convert("RGB")
    if a.print_size:
        size = tuple(round(v * a.dpi) for v in a.print_size)
        if min(size) < 1 or max(size) > 65000 or size[0] * size[1] > 80000000:
            p.error("Invalid print size")
        out = ImageOps.pad(out, size, method=Image.Resampling.LANCZOS, color="white")
    if a.preview:
        out.thumbnail((900, 900), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    out.save(
        buf,
        "JPEG",
        quality=100,
        subsampling=0,
        dpi=(a.dpi, a.dpi),
        icc_profile=profile.tobytes(),
    )
    buf.seek(0)
    with Image.open(buf) as check:
        check.load()
        if a.colorize:
            decoded = np.asarray(check)
            if a.print_size:
                fw, fh = ImageOps.contain(
                    Image.new("L", rgb.shape[1::-1]), check.size
                ).size
                left, top = (check.width - fw) // 2, (check.height - fh) // 2
                decoded = decoded[top : top + fh, left : left + fw]
            flags = scene.audit(
                decoded,
                [
                    np.asarray(row[:4]) * decoded.shape[1] / source.shape[1]
                    for row in guard.all_rows
                ],
            )
            a.reasons.extend("color " + flag for flag in flags)
        if guard and guard.rows and not a.preview:
            checked = np.array(check)
            if a.print_size:
                fitted = ImageOps.contain(
                    Image.new("L", rgb.shape[1::-1]), check.size
                ).size
                x, y = ((check.width - fitted[0]) // 2, (check.height - fitted[1]) // 2)
                checked = checked[y : y + fitted[1], x : x + fitted[0]]
            if not guard.compare(checked)[0]:
                p.error("Final JPEG face check failed. Retry with gentler settings.")
        if check.size != out.size or check.format != "JPEG":
            raise ValueError("JPEG verification failed")
    review.finish(a, region)
    if a.preview:
        print(base64.b64encode(buf.getvalue()).decode())
    else:
        # Link only the completely written file, refusing collisions atomically.
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            with tmp_path.open("wb") as tmp:
                tmp.write(buf.getbuffer())
                tmp.flush()
                os.fsync(tmp.fileno())
            os.link(tmp_path, dest)
        finally:
            tmp_path.unlink(missing_ok=True)
        return dest.resolve()
