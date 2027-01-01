import unittest.mock
import sys, unittest, tempfile, subprocess
from pathlib import Path
from PIL import Image, JpegImagePlugin
import numpy as np
from photorestoration import restore, film
from photorestoration.benchmark import benchmark
from photorestoration.genealogy import derivative
from photorestoration import models


class Test(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.src = self.root / "scan.png"
        self.pic = np.full((300, 500, 3), 255, np.uint8)
        self.pic[20:270, 30:230] = 85
        self.pic[25:285, 270:470] = 145
        Image.fromarray(self.pic).save(self.src)

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "photorestoration", *args],
            capture_output=True,
            text=True,
        )

    def test_output(self):
        original = self.src.read_bytes()
        out = restore(self.src, mode="archival")
        with Image.open(out) as im:
            self.assertEqual(im.format, "JPEG")
            self.assertEqual(JpegImagePlugin.get_sampling(im), 0)
            self.assertEqual(max(im.quantization[0]), 1)
            self.assertFalse(im.getexif())
        self.assertEqual(len(list(self.root.iterdir())), 2)
        self.assertEqual(self.src.read_bytes(), original)
        self.assertNotEqual(
            self.cli("restore", self.src, "--mode", "archival").returncode, 0
        )

    def test_multiple(self):
        batch = self.root / "originals"
        batch.mkdir()
        for i in range(2):
            (batch / f"{i}.png").write_bytes(self.src.read_bytes())
        for command, source in [("split", self.src), ("batch", batch)]:
            dest = self.root / command
            proc = self.cli(command, source, dest, "--mode", "archival")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(len(list(dest.glob("*.jpg"))), 2)

    def test_genealogy(self):
        photos = self.root / "04_Photographs"
        photos.mkdir()
        with self.assertRaises(ValueError):
            derivative(self.root, self.src, True)
        src = self.src.rename(photos / "print.png")
        with self.assertRaises(ValueError):
            derivative(self.root, src)
        self.assertIn(
            "source_sha256", derivative(self.root, src, True, ["--mode", "archival"])
        )
        self.assertEqual(len(list(photos.rglob("*.jpg"))), 1)

    def test_models(self):
        with self.assertRaises(ValueError):
            from photorestoration.setup import install

            install(["face"])
        with unittest.mock.patch.object(models, "ROOT", self.root):
            models.filename("sr").write_bytes(b"bad")
            with self.assertRaises(ValueError):
                models.path("sr")

    def test_scans(self):
        rng = np.random.default_rng(7)
        a = rng.integers(30, 210, (380, 500, 3), dtype="uint8")
        ref = self.root / "alternate.png"
        Image.fromarray(np.roll(a, 5, axis=1)).save(ref)
        damaged = a.copy()
        damaged[80:120, 40:90] = 255
        result = film.fuse(damaged, [ref])
        self.assertLess(np.mean(abs(result.astype(float) - a)), 2)
        with self.assertRaises(ValueError):
            film.fuse(damaged, [self.src])
        self.assertLess(film.develop(self.pic, "negative")[0, 0, 0], 10)
        self.assertEqual(film.develop(self.pic, "slide").shape, self.pic.shape)
        self.assertTrue(
            film.palette(self.pic, [(50, 50, 120, 120, 255, 0, 0)])[80, 80, 0] > 100
        )
        self.assertLess(
            film.clean(
                self.pic, [], np.zeros(self.pic.shape[:2], np.uint8), True, False
            )[0, 0, 0],
            255,
        )

    def test_benchmark(self):
        benchmark()


class TestUpdate(unittest.TestCase):
    def test_update_rejection(self):
        import io, json
        from photorestoration import setup

        for version in ("3.0.0", "2.99.0"):
            name = f"ai_photo_restoration_assistant-{version}-py3-none-any.whl"
            entry = {
                "tag_name": "v" + version,
                "assets": [{"name": name, "digest": "sha256:" + "0" * 64}],
            }
            with (
                unittest.mock.patch.object(
                    setup,
                    "fetch",
                    side_effect=[
                        io.BytesIO(json.dumps(entry).encode()),
                        io.BytesIO(b"corrupt"),
                    ],
                ),
                unittest.mock.patch("subprocess.run") as execute,
                unittest.mock.patch.object(sys, "prefix", "test-env"),
            ):
                with self.assertRaisesRegex(ValueError, "major|checksum"):
                    setup.updates(True)
                execute.assert_not_called()
