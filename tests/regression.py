"""Explicit developer evaluation. All derivative test images are temporary."""

import argparse, subprocess, hashlib, io, json, sys, time, tempfile
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image
from photorestoration import (
    quality,
    assess,
    benchmark,
    enhance,
    scene,
    archive,
    restore,
    ReviewSession,
    ReviewRequired,
)

ROOT = Path(__file__).parent


def compare(truth, result, perceptual=None, landmarks=False):
    from skimage.metrics import structural_similarity

    if truth.shape != result.shape:
        raise ValueError("Mismatched frames")
    mse = float(np.mean((truth.astype(float) - result) ** 2))
    row = dict(
        ssim=float(
            structural_similarity(truth, result, channel_axis=2, data_range=255)
        ),
        psnr=float(10 * np.log10(255**2 / mse)) if mse else None,
        delta00=float(benchmark.delta00(scene.lab(truth), scene.lab(result)).mean()),
    )
    if landmarks:
        original = assess.detect(truth)
        candidates = assess.detect(result)
        moves = []
        for face in original:
            if not candidates:
                break
            i = int(np.argmin([np.linalg.norm(f[:2] - face[:2]) for f in candidates]))
            if np.linalg.norm(candidates[i][:2] - face[:2]) > face[2] * 0.5:
                continue
            distance = np.linalg.norm(
                (face[4:14] - candidates.pop(i)[4:14]).reshape(5, 2), axis=1
            )
            moves.append(float(distance.mean() / face[2]))
        row.update(
            missed=len(original) - len(moves),
            landmark_fraction=max(moves, default=None),
        )
    if perceptual is not None:
        import torch

        with torch.inference_mode():

            def tensor(a):
                return (
                    torch.from_numpy(a.copy()).permute(2, 0, 1)[None].float() / 127.5
                    - 1
                )

            row["lpips"] = float(perceptual(tensor(truth), tensor(result)).item())
    return row


def examples(public):
    if public:
        for url, (topic, item, digest) in json.loads(
            (ROOT / "corpus.json").read_text()
        ).items():
            if not url.startswith(
                "https://tile.loc.gov/storage-services/service/pnp/fsac/"
            ):
                raise ValueError("Unexpected host")
            data = subprocess.check_output(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--max-filesize",
                    "4194304",
                    "--max-time",
                    "30",
                    url,
                ]
            )
            time.sleep(0.3)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Public fixture changed " + item)
            yield item, data
    else:
        for name in ("camera.png", "migrant-mother.jpg"):
            yield name, (ROOT.parent / "docs" / "examples" / name).read_bytes()


def defects(rgb):
    img = rgb.copy()
    h, w = img.shape[:2]
    cv.putText(img, "1943", (20, h - 24), cv.FONT_HERSHEY_SIMPLEX, 0.6, (12, 12, 12), 1)
    img[:32] = 128
    truth = img.copy()
    img[14:16, 15:55] = 255
    img[17:19, 74:76] = 0
    img[h // 5 : h * 3 // 5, w // 3 : w // 3 + 2] = 255
    img[h // 2, h // 8 : w // 2] = 0
    mask = enhance.damage(img, []) > 0
    target = (img != truth).any(2)
    hits = int((target & mask).sum())
    screen = mask | (quality.streaks(img) > 0)
    repaired = cv.inpaint(img, mask.astype("uint8"), 3, cv.INPAINT_TELEA)
    return (
        truth,
        repaired,
        {
            "screen_recall": int((target & screen).sum()) / max(1, int(target.sum())),
            "screen_precision": int((target & screen).sum())
            / max(1, int(screen.sum())),
            "precision": hits / max(1, int(mask.sum())),
            "recall": hits / max(1, int(target.sum())),
        },
    )


def run():
    p = argparse.ArgumentParser()
    p.add_argument("--public", action="store_true")
    p.add_argument("--real", action="store_true")
    p.add_argument("--lpips", action="store_true")
    p.add_argument("--baseline", type=Path)
    opts = p.parse_args()
    model = None
    if opts.lpips:
        import lpips

        model = lpips.LPIPS(net="alex").eval()
    records = {}
    session = ReviewSession()
    failures = errors = 0
    start = time.monotonic()
    swap = archive.swap()
    for key, data in examples(opts.public):
        try:
            with Image.open(io.BytesIO(data)) as im:
                truth = np.array(im.convert("RGB"))
            gray = cv.cvtColor(assess.gray(truth), cv.COLOR_GRAY2RGB)
            t = time.monotonic()
            clean, synthetic, row = defects(truth)
            result = synthetic
            held = False
            if opts.real:
                # A short-lived grayscale input exercises the real JPEG and hold contract.
                with tempfile.TemporaryDirectory() as d:
                    source = Path(d).resolve() / "scan.png"
                    Image.fromarray(gray).save(source)
                    fingerprint = archive.digest(source)
                    try:
                        path = restore(
                            source,
                            session=session,
                            compact=True,
                            processing="intelligent",
                            thorough=True,
                            source_kind="mono",
                            colorize=True,
                            color_strength=2,
                            reviewer="off",
                        )
                        assert list(Path(d).resolve().glob("*.jpg")) == [path]
                        candidate = path.read_bytes()
                    except ReviewRequired as exc:
                        held = True
                        candidate = session.pending[exc.report["pending_id"]][2]
                        assert not list(Path(d).resolve().glob("*.jpg"))
                    assert archive.digest(source) == fingerprint
                    session.clear()
                    result = np.array(Image.open(io.BytesIO(candidate)))
            row.update(seconds=time.monotonic() - t, held=held)
            row.update(compare(truth if opts.real else clean, result, model, opts.real))
            records[key] = row
        except Exception as exc:
            session.clear()
            print(key, type(exc).__name__, str(exc), file=sys.stderr)
            errors += 1
    if not records:
        raise RuntimeError("No successful cases")
    if opts.baseline:
        ref = json.loads(opts.baseline.read_text())
        if ref["real"] != opts.real or records.keys() != ref["cases"].keys():
            raise ValueError("Use matching benchmark modes and inputs")
        for key, row in records.items():
            old = ref["cases"][key]
            for name, limit in dict(
                ssim=-0.02,
                delta00=2.0,
                precision=-0.05,
                recall=-0.05,
                screen_recall=-0.05,
                screen_precision=-0.05,
                lpips=0.03,
                missed=0.5,
                landmark_fraction=0.03,
                psnr=-1.0,
            ).items():
                if name == "lpips" and (name in old) != (name in row):
                    raise ValueError("Match LPIPS settings")
                if old.get(name) is None or row.get(name) is None:
                    continue
                if (row[name] - old[name]) / limit > 1:
                    failures += 1
                    print(key, name, "regression", file=sys.stderr)
    durations = [v["seconds"] for v in records.values()]
    print(
        json.dumps(
            dict(
                real=opts.real,
                cases=records,
                resources=archive.resources(start, swap),
                cold=durations[0],
                median_p95=np.percentile(durations, [50, 95]).tolist(),
                held_rate=sum(v["held"] for v in records.values()) / len(records),
                failure_rate=errors / (len(records) + errors),
                regressions=failures,
            ),
            allow_nan=False,
        )
    )
    return int(failures > 0 or errors > 0)


if __name__ == "__main__":
    sys.exit(run())
