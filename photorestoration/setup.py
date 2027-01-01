"""Explicit network operations only. Never send image bytes."""

import hashlib, json, os, shutil, ssl, tempfile, urllib.request, platform
import certifi
from packaging.version import Version
from . import __version__, models


def fetch(url):
    return urllib.request.urlopen(
        url, timeout=90, context=ssl.create_default_context(cafile=certifi.where())
    )


def updates(install=False):
    with fetch(
        "https://api.github.com/repos/tjg16/AIPhotoRestorationAssistant/releases/latest"
    ) as r:
        release = json.load(r)
    latest = Version(release["tag_name"].removeprefix("v"))
    if latest.is_prerelease or latest.is_devrelease:
        raise ValueError("Expected stable release")
    print(
        "Installed",
        __version__,
        "latest",
        latest,
        "update available" if latest > Version(__version__) else "current",
    )

    if not install or latest <= Version(__version__):
        return
    if latest.major != Version(__version__).major:
        raise ValueError("Review a major upgrade manually")
    import subprocess, sys

    if sys.prefix == sys.base_prefix:
        raise ValueError("Use a dedicated virtual environment")
    wheel = f"ai_photo_restoration_assistant-{latest}-py3-none-any.whl"
    assets = {a["name"]: a for a in release["assets"]}
    expected = assets[wheel].get("digest") or ""
    if not expected.startswith("sha256:"):
        raise ValueError("Missing GitHub asset digest")
    url = f"https://github.com/tjg16/AIPhotoRestorationAssistant/releases/download/v{latest}/{wheel}"
    with tempfile.TemporaryDirectory() as temporary:
        target = type(models.ROOT)(temporary) / wheel
        with fetch(url) as src, target.open("wb") as dest:
            shutil.copyfileobj(src, dest)
        with target.open("rb") as stream:
            if (
                "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()
                != expected
            ):
                raise ValueError("Release checksum mismatch")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--upgrade", str(target)],
            check=True,
        )


def install(names, accept=False, verify=False):
    if "face" in names and not accept and not verify:
        raise ValueError(
            "Read S-Lab terms and specify --accept-noncommercial for CodeFormer"
        )
    if "dbcnn_model" in names and "dbcnn_data" not in names:
        names = [*names, "dbcnn_data"]
    for name in sorted(set(names)):
        url, digest = models.MODELS[name]
        dest = models.filename(name)
        if dest.exists() or verify:
            models.path(name)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
                tmp = type(dest)(f.name)
            try:
                with fetch(url) as src, tmp.open("wb") as out:
                    shutil.copyfileobj(src, out)
                with tmp.open("rb") as file:
                    if hashlib.file_digest(file, "sha256").hexdigest() != digest:
                        raise ValueError("Digest mismatch " + name)
                os.link(tmp, dest)
            finally:
                tmp.unlink(missing_ok=True)
        print(name, "verified")


def doctor():
    print("Version", __version__, platform.system(), platform.machine())
    print("Available ONNX providers", models.ort.get_available_providers())
    print(
        "NVIDIA utility", shutil.which("nvidia-smi"), "OCR", shutil.which("tesseract")
    )
    from . import localvision

    print("Weights", models.ROOT)
    for k in localvision.PACKS:
        ready = (localvision.ROOT / "b13885" / "llama-server").is_file() and all(
            (localvision.ROOT / url.split("/")[-1]).is_file()
            for url, _ in localvision.artifacts(k)
        )
        print("Local visual reviewer", k, "present" if ready else "not installed")
    for k in models.MODELS:
        print(k, "present" if models.filename(k).is_file() else "missing")


WEIGHT_BYTES = dict(
    scratch=75378775,
    yunet=232589,
    sface=38696353,
    naf=272006531,
    dbcnn_model=102172,
    dbcnn_data=61276160,
    lama=208044816,
    face=376821950,
    sr=67160311,
    color=135602344,
    ddcolor=980103562,
    artistic=980103562,
    deoldify=873387235,
)


def preflight(names):
    """Inventory requested weights without touching the network or photos."""
    selected = set(names)
    if "dbcnn_model" in selected:
        selected.add("dbcnn_data")
    report = {
        "folder": str(models.ROOT),
        "verified": [],
        "damaged": [],
        "missing": [],
        "replacement_bytes": 0,
        "download_bytes": 0,
        "ocr_available": bool(shutil.which("tesseract")),
    }
    for name in sorted(selected):
        url, digest = models.MODELS[name]
        file = models.filename(name)
        if not file.exists():
            report["missing"].append(
                dict(model=name, url=url, bytes=WEIGHT_BYTES[name])
            )
            report["download_bytes"] += WEIGHT_BYTES[name]
        else:
            with file.open("rb") as f:
                valid = hashlib.file_digest(f, "sha256").hexdigest() == digest
            if not valid:
                report["replacement_bytes"] += WEIGHT_BYTES[name]
            report["verified" if valid else "damaged"].append(name)
    return report
