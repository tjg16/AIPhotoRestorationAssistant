"""Private job identity and single-file disclosure. No disk catalog."""

import hashlib, io, json, re, time, sys, subprocess
from pathlib import Path
from PIL import Image, JpegImagePlugin, ImageCms
from . import __version__, models


def digest(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def identity(a, region):
    from .engine import parser

    def value(v):
        if isinstance(v, Path):
            return digest(v)
        if isinstance(v, (list, tuple)):
            return [value(x) for x in v]
        return v

    omit = {
        "source",
        "output",
        "brief",
        "window",
        "compact",
        "resume",
        "preview",
        "focus_preview",
        "analyze",
        "inspect",
        "visual_reviewed",
        "region",
    }
    opts = {
        k: value(getattr(a, k))
        for k in vars(parser.parse_args(["scan"]))
        if k not in omit and (k != "color_guide" or a.color_guide)
    }
    if a.palette:
        plan = json.loads(a.palette)
        opts["palette"] = [
            plan["colors"],
            plan.get("photos", {}).get(a.source.name, []),
            plan.get("evidence", {}),
            plan.get("objects", {}).get(a.source.name, []),
        ]
    available = (
        {n: v[1] for n, v in models.MODELS.items() if models.filename(n).is_file()}
        if a.mode != "archival"
        else {}
    )
    if a.mode != "archival" and a.rapidretouch != "off":
        from . import portrait

        opts["portrait_revision"] = portrait.revision()
    payload = [__version__, digest(a.source), region, opts, available]
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=int).encode()
    ).hexdigest()


def metadata(a):
    if a.no_provenance:
        return b""
    what = "Digitally converted" if a.mode == "archival" else "Digitally restored"
    if a.stages.get("rapidretouch", {}).get("applied"):
        what += ". RapidRetouch portrait adjustment"
    if a.colorize:
        what += (
            ". Estimated colorization"
            if a.stages.get("inference")
            else ". Existing color adjusted"
        )
    if a.stages.get("guided_seeds") or a.tint or getattr(a, "color_guide", None):
        what += ". Guided color treatment"
    if any(x["selected"].startswith("LaMa") for x in a.stages.get("repairs", [])):
        what += ". AI damage reconstruction"
    if "face blend" in a.stages.get("selected", ""):
        what += ". AI facial reconstruction"
    attrs = ""
    if a.receipt:
        attrs = f' pr:Job="{a.job}" pr:Reviewed="{int(a.visual_reviewed)}" pr:Integrity="{"0" * 64}"'
    if a.mode != "archival" and not a.no_album:
        from .album import fields

        return fields(a.source, what + ". Retain the original scan.", attrs)
    return f"""<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:pr="https://github.com/tjg16/AIPhotoRestorationAssistant/ns/1/" xmp:CreatorTool="AI Photo Restoration Assistant {__version__}"{attrs}><dc:description><rdf:Alt><rdf:li xml:lang="x-default">{what}. Retain the original scan.</rdf:li></rdf:Alt></dc:description></rdf:Description></rdf:RDF></x:xmpmeta>""".encode()


def mark_reviewed(data):
    data = data.replace(b'pr:Reviewed="0"', b'pr:Reviewed="1"', 1)
    return seal(
        re.sub(
            rb'pr:Integrity="[0-9a-f]{64}', b'pr:Integrity="' + b"0" * 64, data, count=1
        )
    )


def seal(data):
    blank = b'pr:Integrity="' + b"0" * 64
    if data.count(blank) != 1:
        raise ValueError("Missing private receipt")
    return data.replace(
        blank, b'pr:Integrity="' + hashlib.sha256(data).hexdigest().encode(), 1
    )


def receipt(p):
    if p.is_symlink() or not p.is_file():
        return
    data = p.read_bytes()
    m = re.search(
        rb'pr:Job="([a-f0-9]{64})" pr:Reviewed="([01])" pr:Integrity="([a-f0-9]{64})"',
        data[:65536],
    )
    if not m:
        return
    blank = data[: m.start(3)] + b"0" * 64 + data[m.end(3) :]
    if hashlib.sha256(blank).hexdigest().encode() != m[3]:
        raise ValueError("Edited derivative, refusing resume")
    with Image.open(io.BytesIO(data)) as im:
        verify(im, im.size, im.info.get("dpi", (0,))[0])
    return m[1].decode(), m[2] == b"1"


def allowed_exif(im):
    ex = im.getexif()
    if not ex:
        return True
    if set(ex) - {270, 34665}:
        return False
    if 34665 not in ex:
        return True
    sub = ex.get_ifd(34665)
    return set(sub) == {36867} and bool(
        re.fullmatch(r"\d{4}:\d{2}:\d{2} 12:00:00", str(sub[36867]))
    )


def verify(im, size, dpi):
    im.load()
    if not (
        im.format == "JPEG"
        and im.size == size
        and im.mode == "RGB"
        and allowed_exif(im)
        and im.info.get("dpi") == (dpi, dpi)
        and JpegImagePlugin.get_sampling(im) == 0
        and all(max(q) == 1 for q in im.quantization.values())
        and "srgb"
        in ImageCms.getProfileName(
            ImageCms.ImageCmsProfile(io.BytesIO(im.info["icc_profile"]))
        ).lower()
    ):
        raise ValueError("Failed final JPEG integrity check")


def swap():
    """Machine-wide usage, not an attribution to this process."""
    try:
        if sys.platform == "darwin":
            data = subprocess.check_output(
                ["/usr/sbin/sysctl", "-n", "vm.swapusage"], timeout=2, text=True
            )
            m = re.search(r"used\s*=\s*([0-9.]+)M", data)
            if m:
                return float(m[1])
        if sys.platform.startswith("linux"):
            fields = dict(
                re.findall(
                    r"(SwapTotal|SwapFree):\s+(\d+)", Path("/proc/meminfo").read_text()
                )
            )
            return (int(fields["SwapTotal"]) - int(fields["SwapFree"])) / 1024
    except (OSError, KeyError, ValueError, TimeoutError, subprocess.SubprocessError):
        pass
    return None


def resources(start, initial=None):
    info = {"seconds": round(time.monotonic() - start, 3)}
    try:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        info["process_peak_mib"] = round(
            peak / (1048576 if sys.platform == "darwin" else 1024), 1
        )
    except (ImportError, AttributeError):
        pass
    current = swap()
    if current is not None and initial is not None:
        info["system_swap_delta_mib"] = round(current - initial, 2)
    return info


def inventory(files):
    """Read only. Rank explicitly supplied alternate scans by usable detail."""
    import numpy as np, cv2 as cv
    from . import assess
    from PIL import ImageOps

    items = []
    for i, p in enumerate(files):
        with Image.open(p) as im:
            if im.width * im.height > 80000000:
                raise ValueError("Oversized scan")
            y = assess.gray(
                assess.small(np.array(ImageOps.exif_transpose(im).convert("RGB")))
            )
            clipped = float(((y < 2) | (y > 253)).mean())
            focus = float(cv.Laplacian(cv.GaussianBlur(y, (3, 3), 0), cv.CV_32F).var())
            items.append(
                dict(
                    index=i,
                    sha256=digest(p),
                    size=im.size,
                    icc=bool(im.info.get("icc_profile")),
                    focus=round(focus, 2),
                    clipped=round(clipped, 4),
                    score=round(float(np.log1p(focus) - 4 * clipped), 3),
                )
            )
    return sorted(items, key=lambda item: -item["score"])
