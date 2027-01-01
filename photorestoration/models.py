"""Offline inference. Model locations and SHA-256 values for reproducible setup."""

from pathlib import Path
from . import runtime
from contextvars import ContextVar

audit = ContextVar("model_audit", default=None)
import hashlib
import numpy as np
import cv2 as cv
import onnxruntime as ort

import os
from platformdirs import user_data_path

ROOT = Path(
    os.environ.get(
        "PHOTO_MODELS", user_data_path("AI Photo Restoration", appauthor=False)
    )
)
HF = "https://huggingface.co/"
IQA = HF + "86Cao/IQA-ONNX-Models/resolve/2e32ab1ad40c592da9d199f4c7fb8a2383bbae94/"
COLOR_BASE = (
    HF + "facefusion/models-3.0.0/resolve/728b9659bd9691bf32cbf7f61af478d94b7ba81e/"
)
EXTRA_COLORS = {
    "ddcolor": (
        COLOR_BASE + "ddcolor.onnx",
        "dd6156f056d0690891ef35f9ee87176d4d976ab19bbd36e57d18e841e064d797",
    ),
    "artistic": (
        COLOR_BASE + "ddcolor_artistic.onnx",
        "adad4b897990d627e139e858e8a6552c1f99e39e49e811d21e8f591803c877f1",
    ),
    "deoldify": (
        COLOR_BASE + "deoldify_stable.onnx",
        "b1623cecd1bace5966d0364b86920e9a1421a7fd0f55d63604e359e9ab9c4824",
    ),
}
MODELS = {
    "scratch": (
        HF
        + "Saimon8420/old-photo-scratch-detection-web/resolve/fdaf4799eaeb7f0ad50ea9e88ac86505486ce3be/scratch_detection_fp16w.onnx",
        "842a7bb191664c3746a635f5a0b9734098d2558712d047e902ef8d39abb96541",
    ),
    **EXTRA_COLORS,
    "sface": (
        "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    ),
    "naf": (
        HF
        + "kurzemnieks/nafnet-gopro-onnx/resolve/9ddf8caa4837053be3fe86a5c282d64f12aaaab0/nafnet_gopro_width64.onnx",
        "86d9f6a652d1172c7930bd94c90e9dd43bb12aa8d65fbb38cd722443e69532fb",
    ),
    "dbcnn_model": (
        IQA + "dbcnn_model.onnx",
        "2a679a6264bfc188e623e9a937ad214dd761f7deb9469442a37107560557bc3f",
    ),
    "dbcnn_data": (
        IQA + "dbcnn_model.onnx.data",
        "ed3e6df9109aa30323bcd2006a098023aa57fbcb98bfe1d2767227fc71c5382f",
    ),
    "sr": (
        HF
        + "bukuroo/RealESRGAN-ONNX/resolve/e45e9be5844c286aefee70aeabf99917cef1c9f2/real-esrgan-x4plus-128.onnx",
        "6a6f4a3d58553d40fdd443d9e5f4b2deb9b52bef1ec2947700fc2167ac876c7d",
    ),
    "lama": (
        HF
        + "Carve/LaMa-ONNX/resolve/c3c0c9e468934d62e79c329e35d82dd09ff8c444/lama_fp32.onnx",
        "1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6",
    ),
    "face": (
        HF
        + "bluefoxcreation/Codeformer-ONNX/resolve/aa81668829090e732168d3fba735f3eb91e10386/codeformer.onnx",
        "91e7e881c5001fea4a535e8f96eaeaa672d30c963a678a3e27f0429a6620f57a",
    ),
    "yunet": (
        "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    ),
    "color": (
        HF
        + "animateoldphotosai/ddcolor-tiny-onnx/resolve/cf914c7c2c213a270e3a7f723cb827cec941c296/model.onnx",
        "5ca87ea29b3ee557ee8aaf33cddb75f9c2f924d7ad09a592136ac70a0265d5d7",
    ),
}


def filename(name):
    return ROOT / ("dbcnn_model.onnx.data" if name == "dbcnn_data" else name + ".onnx")


def path(name):
    if name == "dbcnn_model":
        path("dbcnn_data")
    p = filename(name)
    with p.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != MODELS[name][1]:
            raise ValueError("Unexpected model checksum for " + name)
    stage = audit.get()
    if stage is not None:
        stage.setdefault("model_revisions", {})[name] = MODELS[name][1][:12]
    return str(p)


def session(name):
    from . import workers
    import sys

    return workers.session(name, sys.modules[__name__])


def open_session(name, *, cpu_only=False, profile=None):
    opt = ort.SessionOptions()
    if profile:
        opt.enable_profiling = True
        opt.profile_file_prefix = str(Path(profile) / "probe")
    from .workers import thread_limit

    opt.intra_op_num_threads = thread_limit()
    opt.add_session_config_entry("session.intra_op.allow_spinning", "0")
    opt.enable_cpu_mem_arena = False
    import sys

    file = path(name)
    if cpu_only:
        return ort.InferenceSession(file, opt, providers=["CPUExecutionProvider"])
    import platform

    if (
        os.getenv("RESTORE_CPU") != "1"
        and "CUDAExecutionProvider" in ort.get_available_providers()
    ):
        try:
            return ort.InferenceSession(
                file, opt, providers=["CUDAExecutionProvider", "CPUExecutionProvider"]
            )
        except Exception as e:
            print("CUDA fallback", e, file=sys.stderr)
    if (
        (
            name == "sr"
            or (
                name == "naf"
                and platform.machine() == "arm64"
                and sys.platform == "darwin"
                and "PHOTO_COREML" not in os.environ
            )
            or (
                name in {"ddcolor", "artistic", "color", "deoldify", "scratch", "naf"}
                and name in os.getenv("PHOTO_COREML", "").split(",")
            )
        )
        and os.getenv("RESTORE_CPU") != "1"
        and "CoreMLExecutionProvider" in ort.get_available_providers()
    ):
        try:
            if name == "naf":
                # Deblur always pads a 288px step with two 48px halos.
                for dim in ("height", "width"):
                    opt.add_free_dimension_override_by_name(dim, 384)
            return ort.InferenceSession(
                file,
                opt,
                providers=[
                    (
                        "CoreMLExecutionProvider",
                        {
                            "MLComputeUnits": "CPUAndGPU",
                            "ModelFormat": "MLProgram",
                            **runtime.compiled(name, MODELS[name][1], ort.__version__),
                        },
                    ),
                    "CPUExecutionProvider",
                ],
            )
        except Exception as e:
            print("Core ML unavailable, using CPU", e, file=sys.stderr)
    return ort.InferenceSession(file, opt, providers=["CPUExecutionProvider"])


def tensor(rgb):
    return rgb.transpose(2, 0, 1)[None].astype(np.float32) / 255


def pixels(a):
    if not np.isfinite(a).all():
        raise ValueError("Invalid model output")
    return np.clip(np.rint(a), 0, 255).astype(np.uint8)


def repair(rgb, mask, net=None):
    x, y, w, h = cv.boundingRect(mask)
    side = max(128, int(1.45 * max(w, h)))
    # Process the selected area in a square context window.
    left, top = x + (w - side) // 2, y + (h - side) // 2
    H, W = mask.shape
    x0, y0 = max(0, left), max(0, top)
    x1, y1 = min(W, left + side), min(H, top + side)

    def patch(a, border):
        section = cv.copyMakeBorder(
            a[y0:y1, x0:x1],
            y0 - top,
            top + side - y1,
            x0 - left,
            left + side - x1,
            border,
        )
        return cv.resize(section, (512, 512), interpolation=cv.INTER_AREA)

    m = patch(mask, cv.BORDER_CONSTANT) > 0
    data = {
        "image": tensor(patch(rgb, cv.BORDER_REFLECT)),
        "mask": m[None, None].astype("float32"),
    }
    if net is None:
        net = session("lama")
    fill = net.run(None, data)[0][0].transpose(1, 2, 0)
    # Warp only the visible rectangle back to full resolution.
    scale = side / 512
    mat = np.array(
        [
            [scale, 0, left - x0 + (scale - 1) / 2],
            [0, scale, top - y0 + (scale - 1) / 2],
        ]
    )
    restored = cv.warpAffine(
        fill, mat, (x1 - x0, y1 - y0), borderMode=cv.BORDER_REPLICATE
    )
    selected = mask[y0:y1, x0:x1] > 0
    rgb[y0:y1, x0:x1][selected] = pixels(restored[selected])
    return rgb


def colorize(rgb, model="auto", net=None):
    """Predict only chroma. Keep the full-resolution lightness of the restoration."""
    import sys

    if model == "auto":
        model = next(
            (
                k
                for k in ("ddcolor", "artistic", "color", "deoldify")
                if filename(k).is_file()
            ),
            "color",
        )
    if model == "tiny":
        model = "color"
    blend = model == "blend"
    if blend:
        model = "ddcolor"
        if not filename("artistic").is_file():
            raise ValueError("Blend requires both ddcolor and artistic")
    if model not in (*EXTRA_COLORS, "color"):
        raise ValueError("Unknown color model")
    if not filename(model).is_file():
        raise ValueError(f"Install the color model with photo-restore models {model}")
    print("Inferred color model", model, file=sys.stderr)
    lab = cv.cvtColor(rgb.astype("float32") / 255, cv.COLOR_RGB2Lab)
    gray = cv.resize(lab, (512, 512), interpolation=cv.INTER_AREA)
    gray[:, :, 1:] = 0
    data = cv.cvtColor(gray, cv.COLOR_Lab2RGB).transpose(2, 0, 1)[None]
    if net is None:
        net = session(model)
    if model == "deoldify":
        data = data * 255
    prediction = net.run(None, {net.get_inputs()[0].name: data})[0][0].transpose(
        1, 2, 0
    )
    if blend:
        print("Blending with DDColor Artistic", file=sys.stderr)
        alternate = session("artistic")
        other = alternate.run(None, {alternate.get_inputs()[0].name: data})[0][
            0
        ].transpose(1, 2, 0)
        prediction = 0.55 * prediction + 0.45 * other
    if not np.isfinite(prediction).all():
        raise ValueError("Invalid color prediction")
    if model == "deoldify":
        prediction = cv.cvtColor(np.clip(prediction / 255, 0, 1), cv.COLOR_RGB2Lab)[
            :, :, 1:
        ]
    if prediction.shape[2] != 2:
        raise ValueError("Expected two color channels")
    lab[:, :, 1:] = cv.resize(
        prediction, rgb.shape[1::-1], interpolation=cv.INTER_CUBIC
    )
    return pixels(255 * cv.cvtColor(lab, cv.COLOR_Lab2RGB))


def faces(rgb, strength, rows, indices, guard):
    h, w = rgb.shape[:2]
    scale = min(1, 1600 / max(h, w))
    small = cv.resize(rgb, None, fx=scale, fy=scale)
    detector = cv.FaceDetectorYN.create(path("yunet"), "", small.shape[1::-1], 0.85)
    found = detector.detect(cv.cvtColor(small, cv.COLOR_RGB2BGR))[1]
    if found is None:
        raise ValueError("No confident face detection. Retry without --faces.")
    net = session("face")
    target = np.float32(
        [
            [192.98, 239.95],
            [318.90, 240.19],
            [256.63, 314.02],
            [201.26, 371.41],
            [313.09, 371.15],
        ]
    )
    alpha = cv.ellipse(
        np.zeros((512, 512), np.float32), (256, 290), (152, 180), 0, 0, 360, 1, -1
    )
    alpha = cv.GaussianBlur(alpha, (0, 0), 18) * strength
    result = rgb.copy()
    count = 0
    for index, original in enumerate(rows, 1):
        if indices and index not in indices:
            continue
        distance = np.linalg.norm(found[:, 4:14] / scale - original[4:14], axis=1)
        if distance.min() > 0.45 * original[2]:
            continue
        row = found[distance.argmin()]
        if row[2] / scale < 42:
            continue
        pts = row[4:14].reshape(5, 2) / scale
        mat, _ = cv.estimateAffinePartial2D(pts, target, method=cv.LMEDS)
        if (
            mat is None
            or np.max(np.linalg.norm(cv.transform(pts[None], mat)[0] - target, axis=1))
            > 38
        ):
            continue
        crop = cv.warpAffine(rgb, mat, (512, 512), borderMode=cv.BORDER_REFLECT)
        out = net.run(
            ["y"], {"x": tensor(crop) * 2 - 1, "w": np.array(0.95, np.float64)}
        )[0]
        face = pixels((out[0].transpose(1, 2, 0) + 1) * 127.5)
        back = cv.invertAffineTransform(mat)
        weight = cv.warpAffine(alpha, back, (w, h))[:, :, None]
        generated = cv.warpAffine(face, back, (w, h))
        for fraction in (1, 0.5):
            blend = weight * fraction
            trial = pixels(result * (1 - blend) + generated * blend)
            if guard.compare(trial)[0]:
                result = trial
                count += 1
                break
    if not count:
        raise ValueError("No suitable aligned faces")
    return result, count


def enlarge(rgb, factor):
    h, w = rgb.shape[:2]
    if h * w * factor**2 > 48000000:
        raise ValueError("Reduce enlargement to stay under 48 MP")
    net = session("sr")
    pad = 16
    step = 128 - 2 * pad
    source = cv.copyMakeBorder(rgb, pad, pad + step, pad, pad + step, cv.BORDER_REFLECT)
    result = np.empty((h * factor, w * factor, 3), np.uint8)
    for y in range(0, h, step):
        for x in range(0, w, step):
            runtime.checkpoint()
            tile = source[y : y + 128, x : x + 128]
            pred = net.run(None, {"image": tensor(tile)})[0][0].transpose(1, 2, 0)
            size = (128 * factor,) * 2
            sr = cv.resize(pred, size, interpolation=cv.INTER_AREA)
            base = cv.resize(tile, size, interpolation=cv.INTER_LANCZOS4)
            mixed = pixels(sr * 153 + base * 0.4)
            dest = result[
                y * factor : (y + step) * factor, x * factor : (x + step) * factor
            ]
            i = pad * factor
            dest[:] = mixed[i : i + dest.shape[0], i : i + dest.shape[1]]
    return result
