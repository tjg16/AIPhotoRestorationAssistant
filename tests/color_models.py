"""Optional real color model smoke tests. All fixtures stay in a temporary directory."""

from pathlib import Path
import tempfile, sys, subprocess
import numpy as np
from PIL import Image, JpegImagePlugin
from photorestoration import models

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    src = root / "in"
    src.mkdir()
    a = np.tile(np.arange(256, dtype="uint8"), (256, 1))
    for i in range(2):
        Image.fromarray(np.rot90(a, i)).save(src / f"{i}.png")
    for name in ("tiny", "ddcolor", "artistic", "deoldify"):
        if name != "tiny" and not models.filename(name).is_file():
            continue
        result = models.colorize(np.repeat(a[:, :, None], 3, 2), name)
        assert result.shape == (256, 256, 3)
        print(name, "passed")
    if all(models.filename(n).is_file() for n in ("ddcolor", "artistic")):
        assert models.colorize(np.repeat(a[:, :, None], 3, 2), "blend").shape == (
            256,
            256,
            3,
        )
        print("blend passed")
    for choice in ("Yes", "No"):
        dest = root / choice
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "photorestoration",
                "batch",
                str(src),
                str(dest),
                "--deblur",
                "off",
            ],
            input=choice + ("\nVivid\n" if choice == "Yes" else "\n"),
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr
        assert result.stderr.count("Yes/No") == 1
        assert ("Inferred color model" in result.stderr) == (choice == "Yes")
        assert len(list(dest.iterdir())) == 2
        for f in dest.iterdir():
            with Image.open(f) as im:
                assert (
                    im.format == "JPEG"
                    and JpegImagePlugin.get_sampling(im) == 0
                    and max(im.quantization[0]) == 1
                )
        print(choice, "passed")
