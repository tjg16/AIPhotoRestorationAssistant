"""Repeatable synthetic comparison. No stored test images."""

import cv2 as cv, numpy as np
from .enhance import damage
from .film import clean


def benchmark():
    y, x = np.indices((480, 640))
    base = np.repeat(
        (60 + 125 * x / 640 + 12 * np.sin(y / 60)).astype("uint8")[:, :, None],
        3,
        axis=2,
    )
    cv.putText(base, "1937", (210, 370), cv.FONT_HERSHEY_SIMPLEX, 1, (15, 15, 15), 2)
    scratched = base.copy()
    scratched[120:280, 190:192] = 255
    scratched[50:52, 480:482] = 0
    stained = base.copy()
    stained[120:160, 200:240] += np.array([12, 6, -40], np.int16).astype("uint8")
    from .retouch import flatten

    bent = base.copy()
    bent[90:250, 295:300] += 40
    bent[90:250, 300:305] -= 40
    truth = np.any(scratched != base, axis=2)
    found = damage(scratched, []) > 0
    print(
        "mask precision",
        round(float(truth[found].mean()), 3),
        "recall",
        round(float(found[truth].mean()), 3),
        "false positives",
        int((found & ~truth).sum()),
    )
    for name, damaged, restored in [
        ("fold", bent, flatten(bent, [(300, 90, 300, 250, 18)])),
        (
            "scratch",
            scratched,
            cv.inpaint(scratched, damage(scratched, []), 3, cv.INPAINT_TELEA),
        ),
        (
            "discoloration",
            stained,
            clean(stained, [], np.zeros(base.shape[:2], np.uint8), False, True),
        ),
    ]:
        before, after = cv.PSNR(base, damaged), cv.PSNR(base, restored)
        print(name, "PSNR dB", round(before, 2), "to", round(after, 2))
        if after <= before:
            raise RuntimeError(name + " benchmark regression")


def color_benchmark(paths, strength=1.0):
    """Compare grayscale round trips to authorized color originals without saving."""
    from . import scene, assess, models
    from PIL import Image, ImageOps, ImageCms
    import io, pillow_heif

    pillow_heif.register_heif_opener()
    for index, path in enumerate(paths, 1):
        with Image.open(path) as raw:
            if raw.width * raw.height > 80000000:
                raise ValueError("Oversized benchmark original")
            im = ImageOps.exif_transpose(raw)
            if im.info.get("icc_profile"):
                im = ImageCms.profileToProfile(
                    im,
                    ImageCms.ImageCmsProfile(io.BytesIO(im.info["icc_profile"])),
                    ImageCms.createProfile("sRGB"),
                    outputMode="RGB",
                )
            src = np.array(im.convert("RGB"))
        truth = scene.lab(src)
        gray = truth.copy()
        gray[:, :, 1:] = 0
        gray = scene.render(gray)
        rows = assess.detect(gray)
        face = scene.masks_for_faces(gray.shape[:2], rows)

        def measure(name, rgb):
            candidate = scene.lab(rgb)
            error = np.linalg.norm(truth - candidate, axis=2)
            delta = abs(truth[:, :, 0] - candidate[:, :, 0])
            edge = cv.Canny(assess.gray(src), 60, 130) > 0
            boundary = cv.dilate(edge.astype("uint8"), np.ones((5, 5), np.uint8)) > 0

            def avg(m):
                return round(float(error[m].mean()), 3) if m.any() else None

            step = max(1, int(np.ceil(max(truth.shape[:2]) / 1000)))
            sample = np.s_[::step, ::step]
            de = delta00(truth[sample], candidate[sample])

            def pct(mask):
                v = de[mask[sample]]
                return np.percentile(v, [50, 95]).round(3).tolist() if v.size else None

            print(
                index,
                name,
                dict(
                    deltaE00_median_p95=np.percentile(de, [50, 95]).round(3).tolist(),
                    neutral00=pct(scene.length(truth[:, :, 1:]) < 5),
                    face00=pct(face),
                    edge00=pct(boundary),
                    clipped_fraction=round(
                        float(((rgb == 0) | (rgb == 255)).any(axis=2).mean()), 5
                    ),
                    deltaE76=round(float(error.mean()), 3),
                    lightness_MAE=round(float(delta.mean()), 3),
                    face_deltaE=avg(face),
                    edge_deltaE=avg(boundary),
                    face_lightness_MAE=round(float(delta[face].mean()), 3)
                    if face.any()
                    else None,
                ),
            )

        measure("gray", gray)
        for name in ("ddcolor", "artistic", "color", "deoldify"):
            if models.filename(name).is_file():
                measure(name, models.colorize(gray, name))
        measure("thorough", scene.restore(gray, rows, "mono", "auto", strength))


def delta00(first, second):
    """CIEDE2000, unit weighting factors, Lab last axis."""
    l1, a1, b1 = np.moveaxis(first.astype(float), -1, 0)
    l2, a2, b2 = np.moveaxis(second.astype(float), -1, 0)
    c = (np.hypot(a1, b1) + np.hypot(a2, b2)) / 2
    g = 1 + 0.5 * (1 - np.sqrt(c**7 / (c**7 + 25.0**7)))
    c1, c2 = np.hypot(a1 * g, b1), np.hypot(a2 * g, b2)
    h1 = np.degrees(np.arctan2(b1, a1 * g)) % 360
    h2 = np.degrees(np.arctan2(b2, a2 * g)) % 360
    c = (c1 + c2) / 2
    dl = l2 - l1
    dc = c2 - c1
    arc = h2 - h1
    arc = np.where(abs(arc) > 180, arc - np.sign(arc) * 360, arc)
    dh = 2 * np.sqrt(c1 * c2) * np.sin(np.radians(arc / 2))
    h = (h1 + h2) / 2
    h = np.where(abs(h1 - h2) > 180, (h + 180) % 360, h)
    h = np.where(c1 * c2 == 0, h1 + h2, h)

    def cos(d):
        return np.cos(np.radians(d))

    t = (
        1
        - 0.17 * cos(h - 30)
        + 0.24 * cos(2 * h)
        + 0.32 * cos(3 * h + 6)
        - 0.2 * cos(4 * h - 63)
    )
    x = ((l1 + l2) / 2 - 50) ** 2
    dl /= 1 + 0.015 * x / np.sqrt(20 + x)
    dc /= 1 + 0.045 * c
    dh /= 1 + 0.015 * c * t
    rt = (
        -2
        * np.sqrt(c**7 / (c**7 + 25.0**7))
        * np.sin(np.radians(60 * np.exp(-(((h - 275) / 25) ** 2))))
    )
    return np.sqrt(dl * dl + dc * dc + dh * dh + rt * dc * dh)


def evaluate(records):
    """Offline evaluation against adjudicated labels, keeping events separate."""
    seen = {}
    result = {}
    for row in records:
        event = row["event"]
        split = row["split"]
        if seen.setdefault(event, split) != split:
            raise ValueError("Event spans evaluation splits")
        if split != "test":
            continue
        for name in ("strict", "selective"):
            totals = result.setdefault(
                name, dict(referred=0, missed=0, unnecessary=0, n=0)
            )
            need = row["needs_review"]
            held = row[name]
            if type(need) != bool or type(held) != bool:
                raise ValueError("Use boolean ratings")
            totals["n"] += 1
            totals["referred"] += int(held)
            totals["missed"] += int(need and not held)
            totals["unnecessary"] += int(held and not need)
    if not result:
        raise ValueError("Missing test sample")
    return result
