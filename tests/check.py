"""Run offline with the isolated interpreter. All test files are temporary."""

import subprocess, tempfile
from pathlib import Path
from PIL import Image, JpegImagePlugin
import pillow_heif
from photorestoration import models
import sys
import numpy as np

for name in models.MODELS:
    if name not in ("face", "scratch") and name not in models.EXTRA_COLORS:
        models.path(name)
runner = [sys.executable, "-m", "photorestoration", "restore"]


def run(*args, fail=False):
    r = subprocess.run([*runner, *args, "--no-colorize"], capture_output=True)
    assert bool(r.returncode) == fail, r.stderr
    return r.stdout


with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    src = d / "sample.jpg"
    pic = Image.linear_gradient("L").resize((320, 240)).convert("RGB")
    ex = Image.Exif()
    ex[274] = 6
    ex[270] = "private text"
    pic.save(src, exif=ex)
    original = src.read_bytes()
    run(src, "--preview")
    assert list(d.iterdir()) == [src]
    run(src, "--stroke", "10", "10", "45", "45", "3")
    dest = d / "sample-restored.jpg"
    assert set(d.iterdir()) == {src, dest}
    with Image.open(dest) as im:
        assert im.size == (240, 320) and im.info["icc_profile"] and not im.getexif()
        assert JpegImagePlugin.get_sampling(im) == 0
    data = dest.read_bytes()
    run(src, fail=True)
    run(src, "-o", src, fail=True)
    assert dest.read_bytes() == data and src.read_bytes() == original
    for ext, mode in [("heic", "archival"), ("tif", "enhanced"), ("png", "faithful")]:
        pillow_heif.register_heif_opener()
        f = d / ("test." + ext)
        pic.save(f)
        dst = d / (ext + ".jpg")
        run(f, "--mode", mode, "--print-size", "6", "4", "-o", dst)
        with Image.open(dst) as im:
            assert im.size == (1800, 1200) and im.getpixel((0, 0)) == (255, 255, 255)
    rgb = np.array(pic)
    mask = np.zeros(rgb.shape[:2], np.uint8)
    mask[50:150, 70:76] = 255
    damaged = rgb.copy()
    damaged[mask > 0] = 255
    fixed = models.repair(damaged, mask)
    assert np.array_equal(fixed[mask == 0], rgb[mask == 0])
    assert np.mean(abs(fixed[mask > 0].astype(float) - rgb[mask > 0])) < 30
print(
    "Model hashes, preview, source, single output, JPEG, orientation, metadata, collision, HEIC/TIFF/PNG, print fit and mask checks passed"
)

from photorestoration import assess, enhance
import cv2 as cv

sample = np.full((400, 500, 3), 135, np.uint8)
sample[40, 40] = 255
sample[60:220, 125] = 255
cv.putText(sample, "1925", (140, 340), cv.FONT_HERSHEY_SIMPLEX, 1, (10, 10, 10), 2)
mask = enhance.damage(sample, [])
assert mask[40, 40] and np.all(mask[60:220, 125]) and not mask[300:].any()
assert not enhance.damage(sample, [(20, 20, 70, 70)])[40, 40]
flat = np.full_like(sample, 23)
cv.fillConvexPoly(
    flat, np.int32([[35, 27], [470, 50], [446, 360], [25, 375]]), (210, 210, 210)
)
mat, size = assess.rectify(flat)
assert 420 < size[0] < 460 and 320 < size[1] < 370
assert assess.rectify(np.zeros_like(flat)) is None
sepia = np.full_like(sample, [170, 150, 120])
assert enhance.analyze(sepia)[-1]
dirty = np.full_like(sample, [145, 145, 145])
dirty[80:95, 70:90] = [170, 150, 90]
stain = enhance.analyze(dirty)[3]
assert stain.any() and enhance.balance(dirty, stain, False)[85, 80, 2] > 90
rng = np.random.default_rng(5)
noisy = np.clip(sample.astype(float) + rng.normal(0, 12, sample.shape), 0, 255).astype(
    "uint8"
)
assert enhance.analyze(noisy)[0] > 5
rank = assess.Ranking(noisy, assess.Guard(noisy))
rank.offer("safe", noisy)
rank.offer("smoothed", cv.GaussianBlur(noisy, (21, 21), 5), 999)
rank.offer("clipped", np.zeros_like(noisy), 999)
assert rank.label == "safe"
print(
    "Damage, face exclusion, captions, perspective, sepia, stain, grain and quality checks passed"
)
