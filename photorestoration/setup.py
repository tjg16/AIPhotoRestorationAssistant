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
    print("Weights", models.ROOT)
    for k in models.MODELS:
        print(k, "present" if models.filename(k).is_file() else "missing")
