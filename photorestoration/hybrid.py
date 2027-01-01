"""Reference-assisted restoration. No network operations or implicit providers."""

from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
import hashlib, io, os, tempfile
import cv2 as cv
import numpy as np
from PIL import Image, ImageCms, ImageOps
import pillow_heif
from . import archive, assess, quality, __version__

SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
ROUTES = ("cloud", "hybrid", "local")


def read(data):
    pillow_heif.register_heif_opener()
    with Image.open(io.BytesIO(data)) as im:
        if (
            getattr(im, "n_frames", 1) != 1
            or min(im.size) < 64
            or im.width * im.height > 45_000_000
        ):
            raise ValueError("Use one 64px minimum scan up to 45 MP")
        im = ImageOps.exif_transpose(im)
        if icc := im.info.get("icc_profile"):
            im = ImageCms.profileToProfile(
                im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), SRGB, outputMode="RGB"
            )
        return np.array(im.convert("RGB"))


def damage(y):
    # Impulses relative to the local median, paper fading and clipped highlights.
    residual = cv.absdiff(y, cv.medianBlur(y, 5))
    spots = np.clip((residual.astype("f") - 12) / 26, 0, 1)
    field = cv.dilate(spots, np.ones((5, 5), np.uint8))
    field = np.maximum(field, np.clip((y.astype("f") - 222) / 30, 0, 1))
    return cv.GaussianBlur(field, (0, 0), 3), float((residual > 18).mean())


def plan(rgb, route="hybrid", colorize=False):
    if route not in ROUTES:
        raise ValueError("Unknown route")
    a = assess.small(rgb, 1000)
    y = assess.gray(a)
    field, impulses = damage(y)
    reasons = []
    if np.ptp(np.percentile(y, [5, 95])) < 125:
        reasons.append("low contrast")
    if impulses > 0.009:
        reasons.append("possible surface damage")
    if (field > 0.6).mean() > 0.09:
        reasons.append("highlight or damage coverage")
    spread = np.mean(np.ptp(a.astype("f"), axis=2))
    if colorize and (spread < 12 or np.std(a[:, :, 0].astype("f") - a[:, :, 2]) < 15):
        reasons.append("estimated color on monochrome or toned print")
    selected = "local" if route == "hybrid" and not reasons else route
    return dict(route=selected, reasons=reasons, coverage=round(float(field.mean()), 4))


def schedule(jobs, provider, *, consent=False, workers=2, limit=5):
    """Yield (job key, reference bytes) as ready. Only submit authorized jobs."""
    if not consent or not 1 <= workers <= 3 or not 0 <= limit:
        raise ValueError("Explicit upload consent, budget and 1 to 3 workers required")
    jobs = list(jobs)
    if len(jobs) > limit or len({key for key, _ in jobs}) != len(jobs):
        raise ValueError("Cloud request budget exceeded or duplicate job")
    pending = {}
    queue = iter(jobs)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while True:
            while len(pending) < workers:
                item = next(queue, None)
                if item is None:
                    break
                key, request = item
                pending[pool.submit(provider, request)] = key
            if not pending:
                break
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                yield pending.pop(future), future.result()


def resize(a, size):
    return cv.resize(
        a,
        size,
        interpolation=cv.INTER_AREA if size[0] < a.shape[1] else cv.INTER_LINEAR,
    )


def corr(a, b):
    x = a.astype("f") - a.mean(dtype=np.float32)
    y = b.astype("f") - b.mean(dtype=np.float32)
    return float(np.mean(x * y) / max(1e-6, float(x.std() * y.std())))


def register(y, ref):
    h, w = y.shape
    if abs(ref.shape[1] * h / (ref.shape[0] * w) - 1) > 0.045:
        raise ValueError("Reference framing differs. Request the full original frame.")
    scale = min(1, 896 / max(w, h))
    size = round(w * scale), round(h * scale)
    a = resize(y, size)
    b = resize(assess.gray(ref), size)
    score = corr(a, b)
    if score < 0.55:
        raise ValueError("Unrelated or misaligned reference")

    def prep(z):
        return cv.createCLAHE(2, (12, 12)).apply(cv.GaussianBlur(z, (0, 0), 1.1))

    flow = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(
        prep(a), prep(b), None
    )
    flow = cv.GaussianBlur(np.clip(flow, -14, 14), (0, 0), 12)
    yy, xx = np.indices(a.shape, dtype="f")

    def warp(z, dx, dy):
        return cv.remap(z, dx, dy, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)

    aligned = warp(b, xx + flow[:, :, 0], yy + flow[:, :, 1])
    # Discard deformations that bend straight structures or fail to improve agreement.
    strain = max(float(np.abs(np.diff(flow, axis=k)).max()) for k in (0, 1))
    improved = corr(a, aligned) > score + 0.01 and strain < 0.25
    if not improved:
        return resize(ref, (w, h)), score, "scale"
    yy, xx = np.indices(y.shape, dtype="f")
    result = warp(
        ref,
        (xx + resize(flow[:, :, 0], (w, h)) / scale) * ref.shape[1] / w,
        (yy + resize(flow[:, :, 1], (w, h)) / scale) * ref.shape[0] / h,
    )
    return result, corr(a, aligned), "flow"


def regions(rgb, aligned, protect):
    h, w = rgb.shape[:2]
    mask = np.zeros((h, w), np.uint8)
    counts = []
    for image in (rgb, aligned):
        rows = assess.detect(image)
        if not counts:
            source_rows = rows
        counts.append(len(rows))
        for row in rows:
            x, y, b, t = row[:4]
            cv.ellipse(
                mask,
                (int(x + b / 2), int(y + t / 2)),
                (int(0.64 * b), int(0.61 * t)),
                0,
                0,
                360,
                255,
                -1,
            )
            for u, v in row[4:14].reshape(-1, 2):
                cv.circle(mask, (int(u), int(v)), int(0.18 * b), 255, -1)
    for x, y, r, b in protect:
        if not (0 <= x < r <= w and 0 <= y < b <= h):
            raise ValueError("Invalid protection bounds")
        mask[y:b, x:r] = 255
    return mask, counts, source_rows


def fade(mask):
    # Feather only outside the protected core.
    return np.clip(
        1
        - cv.distanceTransform(255 - mask, cv.DIST_L2, 3)
        / max(5, min(mask.shape) * 0.046),
        0,
        1,
    )


def blend(src, aligned, mask, strength, repair=1, extensive=False):
    y = assess.gray(src)
    field, _ = damage(y)
    light, u, v = cv.split(cv.cvtColor(aligned, cv.COLOR_RGB2YCrCb).astype("f"))
    median = cv.medianBlur(y, 5)
    y = y.astype("f")
    residual = y - median
    clean = median + residual * np.exp(-((residual / 15) ** 2))
    detail = clean - cv.GaussianBlur(clean, (0, 0), 2)
    spread = np.percentile(y, [90, 10])
    faded = np.clip((180 - (spread[0] - spread[1])) / 95, 0, 1).item()
    weight = np.clip(0.36 + 0.49 * field + 0.38 * faded, 0, 0.94) * repair
    # Keep edges from doubling if the two structures disagree locally.
    mismatch = cv.blur(np.abs(light - clean), (11, 11))
    weight *= 1 - 0.85 * np.clip((mismatch - 30) / 45, 0, 1) * (1 - field)
    if extensive:
        weight = np.maximum(weight, 0.91 * repair)
    lock = fade(mask)
    base = clean + 0.26 * detail
    luminance = (base + (light - base) * weight) * (1 - lock) + y * lock
    chroma = []
    for j, k in enumerate((u, v), 1):
        if not strength:
            k = cv.cvtColor(src, cv.COLOR_RGB2YCrCb)[:, :, j].astype("f")
        else:
            k = cv.GaussianBlur(k, (0, 0), 2)
            smooth = cv.GaussianBlur(k, (0, 0), max(4, min(y.shape) / 100))
            k = 128 + ((k - 128) * (1 - lock) + (smooth - 128) * lock) * (
                0.7 + 0.21 * strength
            )
            # Respect RGB headroom in near-black and near-white protected areas.
            limit = np.minimum(luminance, 255 - luminance) * 0.50
            k = 128 + np.clip(k - 128, -limit, limit)
        chroma.append(k)
    return cv.cvtColor(
        np.clip(cv.merge([luminance, *chroma]), 0, 255).astype("uint8"),
        cv.COLOR_YCrCb2RGB,
    )


def encode(rgb, route):
    im = Image.fromarray(rgb)
    buf = io.BytesIO()
    # LittleCMS inserts the wall clock in a new sRGB profile. Normalize only
    # its creation timestamp so separate preview and approval runs agree.
    profile = bytearray(SRGB.tobytes())
    profile[24:36] = bytes.fromhex("07eb00010001000000000000")
    im.save(
        buf,
        "JPEG",
        quality=100,
        subsampling=0,
        dpi=(300, 300),
        icc_profile=bytes(profile),
        comment=f"AI Photo Restoration {__version__} {route}. Estimated or reconstructed detail.".encode(),
    )
    buf.seek(0)
    with Image.open(buf) as check:
        archive.verify(check, im.size, 300)
        decoded = np.array(check)
        quality.jpeg(im, decoded, SimpleNamespace(stages={}))
    return buf.getvalue(), decoded


@dataclass
class Candidate:
    source: Path
    digest: bytes
    jpeg: bytes
    report: dict

    @property
    def token(self):
        return hashlib.sha256(self.digest + self.jpeg).hexdigest()

    def publish(self, destination, approval):
        if approval != self.token:
            raise ValueError("Individual preview approval required")
        dest = Path(destination)
        if dest.suffix.lower() != ".jpg":
            raise ValueError("Use .jpg")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
            name = Path(tmp.name)
        try:
            name.write_bytes(self.jpeg)
            if (
                name.read_bytes() != self.jpeg
                or hashlib.sha256(self.source.read_bytes()).digest() != self.digest
            ):
                raise ValueError("Source or output changed")
            os.link(name, dest)
        finally:
            name.unlink(missing_ok=True)
        return dest


def candidate(
    source,
    reference,
    *,
    route="hybrid",
    strength=2,
    protect=(),
    scratches=(),
    extensive=False,
    rapidretouch="auto",
    no_album=False,
):
    if route not in ("cloud", "hybrid") or not 0 <= strength <= 2.5:
        raise ValueError("Invalid route or color level")
    path = Path(source)
    raw = path.read_bytes()
    src = read(raw)
    ref = read(
        reference if isinstance(reference, bytes) else Path(reference).read_bytes()
    )
    aligned, similarity, method = register(assess.gray(src), ref)
    mask, counts, source_rows = regions(src, aligned, protect)
    if route == "cloud" and counts[0] != counts[1]:
        raise ValueError(
            "Face count disagreement. Request another cloud edit or use Hybrid."
        )
    if route == "cloud" and (protect or scratches or extensive):
        raise ValueError("Use Hybrid for local corrections")
    if scratches:
        marks = np.zeros(mask.shape, np.uint8)
        for line in scratches:
            if (
                len(line) < 4
                or len(line) % 2
                or any(not 0 <= v < mask.shape[1 - (j % 2)] for j, v in enumerate(line))
            ):
                raise ValueError("Trace scratch with valid x y pairs")
            cv.polylines(marks, [np.int32(line).reshape(-1, 2)], False, 255, 3)
        if np.mean(marks > 0) > 0.005:
            raise ValueError("Trace only narrow scratches")
        src = cv.inpaint(src, marks, 4, cv.INPAINT_NS)
    if extensive and np.any(mask):
        # Lift small dark flecks on pale paper without replacing faces with reference pixels.
        gray = assess.gray(src)
        median = cv.medianBlur(gray, 9)
        flecks = (
            (median > 196) & (mask > 0) & (gray.astype("f") < median.astype("f") - 7)
        ).astype("uint8")
        n, labels, stats, _ = cv.connectedComponentsWithStats(flecks)
        keep = (
            (stats[:, cv.CC_STAT_AREA] < 65)
            & (stats[:, cv.CC_STAT_WIDTH] < 11)
            & (stats[:, cv.CC_STAT_HEIGHT] < 11)
        )
        keep[0] = False
        spots = keep[labels]
        src[spots] = cv.medianBlur(src, 7)[spots]
    original = assess.gray(src)
    x, y, w, h = cv.boundingRect(mask)
    report = dict(
        focus=[x, y, x + w, y + h] if w else None,
        route=route,
        faces=counts,
        alignment=round(similarity, 4),
        transform=method,
        count_disagreement=counts[0] != counts[1],
        review=True,
    )
    for attempt in range(3):
        result = (
            ref
            if route == "cloud"
            else blend(src, aligned, mask, strength, 1 - 0.4 * attempt, extensive)
        )
        if route == "hybrid":
            from . import portrait

            locks = np.zeros_like(mask) if protect else None
            for left, top, right, bottom in protect:
                locks[top:bottom, left:right] = 255
            result, report["rapidretouch"] = portrait.apply(
                result,
                source_rows,
                mode=rapidretouch if not attempt else "off",
                color=bool(strength),
                locks=locks,
                uncertain=counts[0] != counts[1],
            )
        data, decoded = encode(result, route)
        actual = resize(assess.gray(decoded), original.shape[1::-1])
        delta = cv.absdiff(original, actual)
        # Check each connected protected region separately, including missed faces.
        errors = [
            float(cv.mean(delta[y : y + h, x : x + w], mask[y : y + h, x : x + w])[0])
            for x, y, w, h in map(
                cv.boundingRect,
                cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0],
            )
        ]
        worst = max(errors, default=0)
        if route == "cloud":
            for contour in cv.findContours(
                mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE
            )[0]:
                x, y, w, h = cv.boundingRect(contour)
                crop = original[y : y + h, x : x + w]
                if crop.std() > 10 and corr(crop, actual[y : y + h, x : x + w]) < 0.5:
                    raise ValueError(
                        "Cloud face structure changed. Hold for another edit or Hybrid."
                    )
        report.update(retries=attempt, protected_mae=round(worst, 2))
        if worst <= (48 if route == "cloud" else 3) and corr(original, actual) >= 0.55:
            if not no_album:
                from . import album

                history = (
                    f"AI restored ({route}). "
                    + ("Estimated colorization. " if strength else "")
                    + "Details may be reconstructed. Retain the original scan."
                )
                data = album.embed(data, album.fields(path, history))
                with Image.open(io.BytesIO(data)) as final:
                    archive.verify(final, (result.shape[1], result.shape[0]), 300)
            return Candidate(path, hashlib.sha256(raw).digest(), data, report)
        if route == "cloud":
            break
        mask = cv.dilate(mask, np.ones((15, 15), np.uint8))
        strength *= 0.5
    raise ValueError(
        "Structural check failed. Hold for another reference or local repair."
    )
