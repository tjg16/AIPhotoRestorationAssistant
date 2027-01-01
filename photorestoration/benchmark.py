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
    for name, damaged, restored in [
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

            print(
                index,
                name,
                dict(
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
