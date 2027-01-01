import argparse, io, os, base64, tempfile
from pathlib import Path

from PIL import Image, ImageOps, ImageCms
import pillow_heif
import cv2 as cv
import numpy as np
from . import runtime, models, assess, enhance, film, finish, scene, retouch, review

p = argparse.ArgumentParser(description="One local JPEG per photo. No overwrite.")
p.add_argument("source", type=Path)
p.add_argument("-o", "--output", type=Path)
p.add_argument(
    "--mode",
    choices=["archival", "faithful", "enhanced", "reconstructed"],
    default="faithful",
)
p.add_argument("--color-guide", help="Single photo Lab region guide (JSON)")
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
p.add_argument(
    "--rapidretouch",
    choices=("auto", "off", "on"),
    default="auto",
    help="Optional local portrait finishing. On requires a verified engine.",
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
    choices=("auto", "adaptive", "blend", "ddcolor", "artistic", "deoldify", "tiny"),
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
p.add_argument(
    "--strict-review", action="store_true", help="Escalate advisory warnings too"
)
p.add_argument(
    "--no-album",
    action="store_true",
    help="Exclude filename, date and keyword metadata",
)
p.add_argument(
    "--no-provenance", action="store_true", help="Omit the restoration disclosure"
)
p.add_argument(
    "--receipt",
    action="store_true",
    help="Include private job fingerprint and integrity check in JPEG",
)
p.add_argument(
    "--resume",
    action="store_true",
    help="Verify previous receipts and continue without overwriting",
)
p.add_argument(
    "--exclude-hint", action="append", type=int, nargs=3, metavar=("X", "Y", "R")
)
p.add_argument(
    "--protect", action="append", type=int, nargs=4, metavar=("L", "T", "R", "B")
)
p.add_argument("--proof-profile", type=Path, help="Local printer ICC for preview only")
p.add_argument(
    "--patch",
    nargs=2,
    type=int,
    metavar=("DX", "DY"),
    help="Compare a trusted offset from the original inside a damage mask",
)
p.add_argument(
    "--reviewer",
    choices=("auto", "off", "small", "qwen"),
    default="auto",
    help="Offline visual second opinion, no downloads",
)
p.add_argument(
    "--region-gains",
    nargs=3,
    type=float,
    metavar=("FACE", "CLOTHING", "SCENE"),
    default=[1, 1, 1],
)
p.add_argument(
    "--window",
    action="store_true",
    help="Review held results in a local before/after window",
)
p.add_argument(
    "--compact",
    action="store_true",
    help="Summarize agent responses and avoid per-photo logs",
)
p.add_argument(
    "--border",
    action="store_true",
    help="Match an explicitly selected gap to a repeating decorative print border",
)
p.add_argument(
    "--focus-preview",
    action="store_true",
    help="Only output an in-memory before/after pair centered on the suspected issue",
)
parser = p


def run(a, region=None):
    if a.focus_preview:
        if a.analyze or a.inspect or a.proof_profile:
            raise ValueError("Use focus preview by itself")
        a.preview = True
    if a.window:
        if (
            a.processing == "automatic"
            or a.preview
            or a.analyze
            or a.inspect
            or a.visual_reviewed
        ):
            raise ValueError(
                "Local window requires pending Intelligent or Expert processing"
            )
        a.hold_for_review = True
    if a.compact:
        a.brief = True
        if a.processing == "intelligent":
            a.hold_for_review = True
    if not all(0.5 <= n <= 1.5 for n in a.region_gains) or (
        list(a.region_gains) != [1, 1, 1] and not a.colorize
    ):
        raise ValueError("Region gains require color and values from 0.5 to 1.5")
    review.start(a)
    if a.region is not None:
        if region is not None or a.output is None and not (a.preview or a.analyze):
            raise ValueError("Use --region with an individual output path")
        region = a.region
    token = models.audit.set(a.stages)
    cancel_token = runtime.cancel.set(getattr(a, "cancel", None))
    try:
        runtime.checkpoint()
        with runtime.thread_budget(), runtime.phase("total"):
            return execute(a, region)
    finally:
        models.audit.reset(token)
        runtime.cancel.reset(cancel_token)


def execute(a, region):
    import contextlib, sys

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
    if a.compact:
        return result
    if a.review_report and (a.reasons or a.visual_reviewed or a.processing == "expert"):
        import json

        print(json.dumps(a.review_report), file=sys.stderr)
    return result


def render(a, region=None):
    from . import archive, conservation, inspection

    if a.border and (a.patch or a.remove_mark or not (a.stroke or a.mask)):
        raise ValueError("Border repair requires its own selection")
    if a.patch and not (a.mask or a.stroke or a.remove_mark):
        raise ValueError("Patch requires selected damage")
    if a.proof_profile and not a.preview:
        raise ValueError("Use --proof-profile only with --preview")
    if a.faces and not a.face_index:
        raise ValueError("Select each consenting subject using --face-index")
    if a.resume:
        a.receipt = True
    if a.no_provenance and a.receipt:
        raise ValueError("Resume requires embedded metadata")
    if a.exclude_hint and not (a.hint or a.palette):
        raise ValueError("Exclusions require color seeds")
    if a.protect and a.mode == "archival":
        raise ValueError("Protected rectangles require restoration mode")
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
    if a.color_guide is not None and (
        not a.color_guide or not a.colorize or a.mode == "archival" or a.raw_color
    ):
        raise ValueError("Use a single-photo guide with inferred color")
    if a.color_model == "adaptive" and (
        not a.thorough or a.raw_color or not a.colorize
    ):
        raise ValueError("Adaptive comparison requires Thorough colorization")
    if a.tint and not a.colorize:
        raise ValueError("Use --colorize with --tint")
    if a.mode == "archival" and (
        a.glare or a.stains or a.scan or a.remove_mark or a.fold
    ):
        raise ValueError("Choose faithful for repairs")
    dest = a.output or a.source.with_name(a.source.stem + "-restored.jpg")
    if not a.inspect:
        a.job = archive.identity(a, region)
    a.protected = None
    a.stages.update(
        mode=a.mode,
        version=archive.__version__,
        thorough=a.thorough,
        processing=a.processing,
        requested_color_strength=a.color_strength if a.colorize else None,
    )
    if a.resume and not (a.preview or a.analyze or a.inspect):
        existing = getattr(a, "receipts", {}).get(a.job, dest)
        if os.path.lexists(existing):
            if hasattr(a, "used_receipts"):
                if existing in a.used_receipts:
                    raise ValueError("Ambiguous identical input")
                a.used_receipts.add(existing)
            record = archive.receipt(existing)
            if (
                not record
                or record[0] != a.job
                or (not record[1] and (a.processing == "expert" or a.visual_reviewed))
            ):
                raise ValueError("Cannot verify existing derivative or required review")
            if existing != dest and os.path.lexists(dest):
                raise ValueError("Destination conflict")
            a.stages["verified_resume"] = True
            a.visual_reviewed = record[1]
            a.output = existing
            review.finish(a, region)
            a.review_report["destination"] = existing.name
            return existing.resolve()
    if dest.suffix.lower() != ".jpg" or (
        os.path.lexists(dest)
        and not (a.preview or a.inspect or a.analyze or getattr(a, "trial", False))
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
    from . import workers

    cache_key = workers.retry_key(a, region)
    if cache_key is None and getattr(a, "session", None) is not None:
        a.session.base = None
    if cache_key is not None and a.session.base is not None:
        import copy

        key, report, state, fields = a.session.base
        if (
            key == cache_key
            and workers.available() > 2500
            and os.getenv("PHOTO_CACHE") != "0"
        ):
            stages, a.reasons, a.advisories = copy.deepcopy(report)
            stages.pop("timings", None)
            a.stages.update(stages)
            a.stages["reused_restoration"] = True
            return finalize(a, region, dest, profile, *state, fields)
        a.session.base = None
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
        elif (
            im.mode.startswith("I;16")
            and a.thorough
            and a.mode != "archival"
            and a.film == "positive"
        ):
            im = Image.fromarray(conservation.prepare16(np.asarray(im))).convert("RGB")
            a.stages["high_precision_input"] = "16-bit monochrome tone preparation"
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
        a.stages["fold_changed_pixels"] = int(np.any(rgb != original, axis=2).sum())
    a.manual_mask = None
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
        a.manual_mask = mask
        prior = rgb
        if a.border:
            rgb = inspection.border(prior, mask)
            a.reasons.append("decorative border repair")
        elif a.mode == "reconstructed":
            rgb = (
                retouch.reconstruct(rgb, mask)
                if a.thorough
                else finish.repair_regions(rgb, mask, models.repair)
            )
        else:
            rgb = cv.inpaint(rgb, mask, 3, cv.INPAINT_TELEA)
        alt = None
        if a.thorough and not a.border:
            alt = cv.inpaint(prior, mask, 4, cv.INPAINT_NS)
        if a.patch:
            alt = conservation.donor(prior, mask, *a.patch)
        rgb = conservation.repair(
            prior,
            rgb,
            mask,
            a,
            "border"
            if a.border
            else "LaMa"
            if a.mode == "reconstructed"
            else "manual fill",
            alt,
        )
        if a.patch:
            a.reasons.append("texture transfer")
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

    a.stages.update(
        orientation_turns=int(turns),
        rotation=a.rotate,
        perspective_applied=transform is not None,
        scan_fusion=len(a.scan),
    )
    source = geometry(original)
    a.stages["before"] = conservation.measure(source)
    rgb = source if rgb is original else geometry(rgb)
    guard = None
    kind = None
    protected = None
    if a.mode != "archival" or a.analyze:
        with runtime.phase("faces"):
            guard = assess.Guard(source, a.reference)
        if a.face_index and any(i < 1 or i > len(guard.rows) for i in a.face_index):
            raise ValueError("Face index outside detected range")
        if a.analyze:
            assess.log("Face boxes", [r[:4].astype(int).tolist() for r in guard.rows])
        a.stages["ocr"] = "off" if a.ocr == "off" else "ran"
        with runtime.phase("text"):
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
        for l, t, r, b in a.protect or []:
            if not (0 <= l < r <= source.shape[1] and 0 <= t < b <= source.shape[0]):
                raise ValueError("Invalid protection rectangle")
            protected[t:b, l:r] = 255
        a.protected = protected
        a.stages.update(
            protected_pixels=int(cv.countNonZero(protected)),
            faces=len(guard.all_rows),
            small_faces=len(guard.all_rows) - len(guard.rows),
            stains=a.stains,
            glare=a.glare,
        )
        if a.manual_mask is not None:
            affected = (
                geometry(cv.cvtColor(a.manual_mask, cv.COLOR_GRAY2RGB))[:, :, 0] > 127
            )
            for x, y, w, h, *_ in guard.all_rows:
                if affected[
                    max(0, int(y)) : int(y + h), max(0, int(x)) : int(x + w)
                ].any():
                    a.reasons.append("selection overlaps face")
                    break
            if (affected & (protected > 0)).any():
                a.reasons.append("selection overlaps protected detail")
        if a.glare or a.stains:
            rgb = film.clean(rgb, guard.all_rows, protected, a.glare, a.stains)
        kind, confidence = (
            conservation.print_type(source, protected)
            if a.source_kind == "auto"
            else (a.source_kind, "specified")
        )
        a.stages.update(
            print_type=kind,
            confidence=confidence,
            scratch="disabled"
            if a.no_auto_repair or a.scratch_detector == "off"
            else "not installed"
            if a.thorough
            else "requires thorough",
        )
        if kind == "uncertain" and a.colorize:
            a.reasons.append("uncertain print type")
        if a.thorough and a.colorize and kind in ("sepia", "mono") and not a.analyze:
            rgb, count = conservation.recover(rgb, protected)
            a.stages["recovered_detail_pixels"] = count
        if a.thorough and not a.analyze:
            with runtime.phase("surface"):
                rgb = inspection.surface(rgb, guard.all_rows, protected, a)
        assess.log("Print type estimate", kind)
        if not a.no_auto_repair and (
            a.scratch_detector == "on"
            or (
                a.thorough
                and a.scratch_detector == "auto"
                and models.filename("scratch").is_file()
            )
        ):
            with runtime.phase("scratch"):
                extra = retouch.scratch_mask(
                    rgb, guard.all_rows, protected, a.reasons, a.advisories
                )
            a.stages["scratch"] = int(cv.countNonZero(extra))
            if extra.any() and not a.analyze:
                rgb = conservation.repair(
                    rgb,
                    retouch.mend(rgb, extra),
                    extra,
                    a,
                    "learned scratch",
                    automatic=True,
                )
        with runtime.phase("restoration"):
            rgb = enhance.restore(rgb, a, guard)
        if a.analyze:
            review.finish(a, region)
            return
    with runtime.phase("color"):
        rgb, hints = color_stage(a, kind, rgb, guard, profile)
    fields = None
    if cache_key is not None:
        workers.remember_base(a, cache_key, source, rgb, protected, guard, mono, hints)
        if a.session.base is not None:
            fields = a.session.base[-1]
    return finalize(
        a, region, dest, profile, source, rgb, protected, guard, mono, hints, fields
    )


def finalize(
    a, region, dest, profile, source, rgb, protected, guard, mono, hints, fields
):
    from . import archive, conservation, inspection, guided

    if a.color_guide:
        import json as guide_json

        if not a.colorize or not a.stages["inference"]:
            raise ValueError("Regional guide requires inferred color")
        plan = guide_json.loads(a.color_guide)
        with runtime.phase("guided"):
            rgb = guided.apply(rgb, plan, fields, a.stages)
        a.reasons.append("guided color review")
    if guard is not None and a.mode != "archival" and not a.faces:
        from . import portrait

        rgb, a.stages["rapidretouch"] = portrait.apply(
            rgb,
            guard.all_rows,
            mode=a.rapidretouch,
            color=bool(a.colorize and not a.bw),
            locks=protected,
        )
        if a.stages["rapidretouch"]["status"] == "worker failed":
            a.reasons.append("RapidRetouch failed")
    if a.tint:
        rgb = film.palette(rgb, a.tint)
    if protected is not None and protected.any():
        rgb = rgb.copy()
        if a.stages["inference"]:
            detail_source = source
            if a.color_guide and plan.get("dust"):
                detail_source = cv.cvtColor(
                    guided.clean_dust(cv.cvtColor(source, cv.COLOR_RGB2GRAY)),
                    cv.COLOR_GRAY2RGB,
                )
            rgb = guided.detail(detail_source, rgb, protected / 255)
            protected = np.zeros_like(protected)
            for l, t, r, b in a.protect or []:
                protected[t:b, l:r] = 255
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
    with runtime.phase("encode_and_check"):
        buf, decoded = encode_stage(a, source, rgb, guard, profile)
    from . import workers

    a.review_task = None
    if guard is not None and (not a.preview or a.focus_preview):
        a.review_task = workers.start_review(source, decoded, a)
    if a.colorize:
        flags = scene.audit(
            decoded,
            [
                np.asarray(row[:4]) * decoded.shape[1] / source.shape[1]
                for row in guard.all_rows
            ],
            a.stages,
        )
        for flag in flags:
            if (
                flag == "bleed"
                and a.stages.get("unaligned_spill", 1) < 0.006
                and not a.stages.get("face_spill", True)
            ):
                a.advisories.append("color edge aligned with detail")
            else:
                a.reasons.append("color " + flag)
    if hints:
        drift = []
        for x, y, r, red, green, blue in hints:
            u = min(decoded.shape[1] - 1, round(x * decoded.shape[1] / source.shape[1]))
            v = min(decoded.shape[0] - 1, round(y * decoded.shape[0] / source.shape[0]))
            patch = decoded[max(0, v - 1) : v + 2, max(0, u - 1) : u + 2]
            target = scene.lab(np.uint8([[[red, green, blue]]]))[0, 0, 1:]
            difference = np.median(scene.lab(patch)[:, :, 1:], axis=(0, 1)) - target
            drift.append(round(float(np.linalg.norm(difference)), 2))
        a.stages["seed_chroma_difference"] = drift
        labels = a.stages.get("palette_evidence", [])
        if labels and any(
            label in ("documented", "reported") and value > 10
            for label, value in zip(labels, drift[-len(labels) :])
        ):
            a.reasons.append("confirmed color drift")
        if max(drift) > 20:
            a.reasons.append("color hint mismatch")
    a.stages["after"] = conservation.measure(decoded)
    if guard is not None and (not a.preview or a.focus_preview):
        with runtime.phase("inspection"):
            inspection.paired(source, decoded, guard.all_rows, a)
    a.stages["jpeg_verified"] = True
    if (
        a.stages["after"]["clipped"]
        > a.stages["before"]["clipped"] + runtime.Policy.clip
    ):
        a.reasons.append("increased clipping")
    if archive.identity(a, region) != a.job:
        raise ValueError("Source or settings changed during processing")
    try:
        review.finish(a, region)
    except review.ReviewRequired as exc:
        if a.window:
            from .desk import decide

            if decide(source, decoded, a.review_report):
                a.visual_reviewed = True
                review.finish(a, region)
                if a.receipt:
                    buf = io.BytesIO(archive.mark_reviewed(buf.getvalue()))
                return publish(a, region, buf, dest)
        if getattr(a, "session", None) is not None:
            a.session.remember(a, region, dest, buf)
            raise review.ReviewRequired(a.review_report) from None
        raise exc
    if getattr(a, "trial", False):
        return
    if a.focus_preview:
        from .desk import pair

        preview = pair(source, decoded, a.stages.get("focus"))
        buf = io.BytesIO()
        preview.save(buf, "JPEG", quality=90)
    if a.preview:
        print(base64.b64encode(buf.getvalue()).decode())
    else:
        return publish(a, region, buf, dest)


def publish(a, region, buf, dest):
    from . import archive
    import hashlib

    # Link only the completely written file, refusing collisions atomically.
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        with tmp_path.open("wb") as tmp:
            tmp.write(buf.getbuffer())
            tmp.flush()
            os.fsync(tmp.fileno())
        if archive.digest(tmp_path) != hashlib.sha256(buf.getbuffer()).hexdigest():
            raise ValueError("Write verification failed")
        if archive.identity(a, region) != a.job:
            raise ValueError("Source changed before commit")
        runtime.checkpoint()
        if getattr(a, "cancel", None) is not None and a.cancel.is_set():
            raise runtime.CancelledError("Publication cancelled")
        os.link(tmp_path, dest)
    finally:
        tmp_path.unlink(missing_ok=True)
    return dest.resolve()


def color_stage(a, kind, rgb, guard, profile):
    from . import inspection

    a.stages["inference"] = bool(
        a.colorize and (a.raw_color or kind in ("mono", "sepia"))
    )
    if (
        a.colorize
        and not a.raw_color
        and (a.thorough or a.source_kind != "auto" or kind not in ("mono", "sepia"))
    ):
        rgb = scene.restore(
            rgb, guard.all_rows, kind, a.color_model, a.color_strength, a.stages
        )
        if a.stages.get("subject_disagreement"):
            a.reasons.append("subject color disagreement")
    elif a.colorize:
        light = None
        if not a.raw_color:
            light = cv.cvtColor(rgb.astype("float32") / 255, cv.COLOR_RGB2Lab)[
                :, :, 0
            ].copy()
        rgb = models.colorize(rgb, a.color_model)
        a.stages["selected_color"] = a.color_model
        if not a.raw_color:
            rgb = finish.normalize(rgb, guard.all_rows, light)
            assess.log("Normalized inferred color using original lightness")
        rgb = finish.vibrance(rgb, guard.all_rows, a.color_strength)
    if a.stages["inference"] and not a.raw_color:
        if list(a.region_gains) != [1, 1, 1]:
            rgb = inspection.regional(rgb, guard.all_rows, a.region_gains, a.stages)
        if a.thorough:
            rgb = inspection.corrections(rgb, guard.all_rows, a.stages)
    elif list(a.region_gains) != [1, 1, 1]:
        a.advisories.append("region gains skipped for retained or raw color")
    from . import guided

    if a.stages["inference"] and a.thorough and not (a.raw_color or a.color_guide):
        rgb = guided.skin_spill(rgb, guard.all_rows, a.reasons)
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
        import json

        plan = json.loads(a.palette)
        labels = plan.get("evidence", {})
        evidence = [
            labels.get(key, "unspecified")
            for key, *_ in plan.get("photos", {}).get(a.source.name, [])
        ]
        if any(
            v not in ("documented", "reported", "plausible", "estimated", "unspecified")
            for v in evidence
        ):
            raise ValueError("Invalid evidence label")
        a.stages["palette_evidence"] = evidence
    a.stages["guided_seeds"] = len(hints)
    if hints:
        rgb = scene.hint_colors(rgb, hints, a.exclude_hint)
    if a.palette:
        material = []
        for key, category, x, y, r in plan.get("objects", {}).get(a.source.name, []):
            sample = scene.palette_hints(
                {"colors": plan["colors"], "photos": {"one": [[key, x, y, r]]}},
                "one",
                reference,
            )[0]
            label = labels.get(key, "unspecified")
            if label not in (
                "documented",
                "reported",
                "plausible",
                "estimated",
                "unspecified",
            ):
                raise ValueError("Invalid evidence label")
            evidence.append(label)
            material.append((category, *sample))
        if material:
            rgb = inspection.objects(rgb, material)
            a.stages["guided_seeds"] += len(material)
            hints.extend(item[1:] for item in material)
    return rgb, hints


def encode_stage(a, source, rgb, guard, profile):
    from . import archive, conservation, quality

    unscaled = Image.fromarray(rgb).convert("RGB")
    steps = (0, 0.55, 1, 1, 1) if a.stages["inference"] else (0, 0.55, 1)
    for attempt, amount in enumerate(steps):
        out = unscaled
        if attempt:
            adjusted = conservation.soften(
                source, np.array(unscaled), guard.all_rows, amount
            )
            if a.stages["inference"] and attempt < 3:
                # Match scan luma directly without restoring its color cast.
                color = np.array(unscaled).astype(np.float32)
                shift = assess.gray(adjusted).astype(np.float32) - assess.gray(
                    np.array(unscaled)
                )
                adjusted = np.clip(color + shift[:, :, None], 0, 255).astype(np.uint8)
            elif attempt == 3:
                # Retain a fraction of original chroma on very faded faces.
                anchored = cv.cvtColor(adjusted, cv.COLOR_RGB2YCrCb)
                tint = cv.cvtColor(np.array(unscaled), cv.COLOR_RGB2YCrCb)
                anchored[:, :, 1:] = cv.addWeighted(
                    anchored[:, :, 1:], 0.42, tint[:, :, 1:], 0.58, 0
                )
                adjusted = cv.cvtColor(anchored, cv.COLOR_YCrCb2RGB)
            elif attempt == 4:
                a.reasons.append("source face color fallback")
            if a.bw:
                adjusted = cv.cvtColor(adjusted, cv.COLOR_RGB2GRAY)
            out = Image.fromarray(adjusted).convert("RGB")
        if a.print_size:
            size = tuple(round(v * a.dpi) for v in a.print_size)
            if min(size) < 1 or max(size) > 65000 or size[0] * size[1] > 80000000:
                p.error("Invalid print size")
            out = ImageOps.pad(
                out, size, method=Image.Resampling.LANCZOS, color="white"
            )
        if a.proof_profile:
            transform = ImageCms.buildProofTransform(
                profile, profile, str(a.proof_profile), "RGB", "RGB"
            )
            out = ImageCms.applyTransform(out, transform)
        if a.preview and not a.focus_preview:
            out.thumbnail((900, 900), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        from . import album

        meta = archive.metadata(a)
        include_album = not a.no_album and not a.no_provenance and a.mode != "archival"
        out.save(
            buf,
            "JPEG",
            quality=100,
            subsampling=0,
            dpi=(a.dpi, a.dpi),
            icc_profile=profile.tobytes(),
            xmp=b"" if include_album else meta,
        )
        if include_album:
            buf = io.BytesIO(album.embed(buf.getvalue(), meta))
        if a.receipt:
            buf = io.BytesIO(archive.seal(buf.getvalue()))
        buf.seek(0)
        with Image.open(buf) as check:
            archive.verify(check, out.size, a.dpi)
            decoded = np.array(check)
            if not a.preview:
                quality.jpeg(out, decoded, a)
            if a.print_size:
                fw, fh = ImageOps.contain(
                    Image.new("L", unscaled.size), check.size
                ).size
                x, y = (check.width - fw) // 2, (check.height - fh) // 2
                decoded = decoded[y : y + fh, x : x + fw]
        if guard and guard.all_rows and not a.preview:
            valid, missed = conservation.face_test(source, decoded, guard)
            if not valid or (missed and attempt < 2):
                continue
            if missed:
                a.reasons.append("face no longer detected")
            if attempt:
                a.reasons.append("face treatment reduced")
            a.stages.update(face_retries=attempt, missed_faces=missed)
        break
    else:
        p.error("Final JPEG face check failed after gentler retries")
    return buf, decoded
