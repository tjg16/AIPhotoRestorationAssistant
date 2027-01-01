from concurrent.futures import CancelledError
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
import json, os
import numpy as np
from PIL import Image, JpegImagePlugin
from photorestoration import (
    runtime,
    quality,
    models,
    restore,
    tiles,
    workers,
    ReviewSession,
    ReviewRequired,
)


class Engineering(TestCase):
    def test_cancel_and_resume(self):
        with TemporaryDirectory() as tmp:
            src = Path(tmp).resolve() / "a.png"
            Image.linear_gradient("L").save(src)
            data = src.read_bytes()
            cancel = Event()
            cancel.set()
            with self.assertRaises(CancelledError):
                restore(src, mode="archival", resume=True, cancel=cancel)
            self.assertEqual(list(src.parent.iterdir()), [src])
            cancel.clear()
            report = {}
            path = restore(
                src, mode="archival", resume=True, cancel=cancel, report=report
            )
            self.assertIn("total", report["stages"]["timings"])
            self.assertLess(report["stages"]["jpeg_mae"], 2)
            self.assertEqual(restore(src, mode="archival", resume=True), path)
            self.assertEqual(set(src.parent.iterdir()), {src, path})
            self.assertEqual(src.read_bytes(), data)
            with Image.open(path) as im:
                self.assertEqual(JpegImagePlugin.get_sampling(im), 0)
                self.assertTrue(im.info.get("icc_profile"))

    def test_cancel_held(self):
        with TemporaryDirectory() as tmp:
            src = Path(tmp).resolve() / "a.png"
            Image.linear_gradient("L").save(src)
            event = Event()
            session = ReviewSession()
            with self.assertRaises(ReviewRequired) as held:
                restore(
                    src,
                    mode="archival",
                    processing="expert",
                    cancel=event,
                    session=session,
                )
            event.set()
            with self.assertRaises(CancelledError):
                session.approve(
                    held.exception.report["pending_id"], visual_reviewed=True
                )
            self.assertEqual(list(src.parent.iterdir()), [src])
            session.clear()
            self.assertEqual(session.retained(), 0)

    def test_late_disagreement_replays_whole_frame(self):
        gpu, cpu = Mock(), Mock()
        gpu.get_providers.return_value = ["CoreMLExecutionProvider"]
        gpu.run.side_effect = lambda _, d: [
            d["input"] + (0 if gpu.run.call_count == 1 else 0.4)
        ]
        cpu.run.side_effect = lambda _, d: [d["input"]]
        img = np.full((600, 600, 3), 80, np.uint8)
        with (
            patch.object(models, "session", return_value=gpu),
            patch.object(workers, "session", return_value=cpu),
            patch.dict(os.environ, PHOTO_OVERLAP="0"),
            patch.dict(tiles.costs, {}, clear=True),
        ):
            np.testing.assert_array_equal(tiles.deblur(img), img)
            self.assertEqual(gpu.run.call_count, 2)
            self.assertGreaterEqual(cpu.run.call_count, 11)

    def test_boxes_and_skin(self):
        field = np.zeros((120, 120, 3), np.float32)
        field[:, :, 0] = 55
        field[15:48, 26:57, 1:] = [26, -24]
        self.assertTrue(quality.rectangles(field))
        rgb = quality.scene.render(field)
        a = SimpleNamespace(stages={}, reasons=[], colorize=True)
        quality.inspect(rgb, rgb, [[0, 0, 100, 100]], a, 1)
        self.assertIn("uneven facial color", a.reasons)
        self.assertIn("rectangular color patch", a.reasons)
        with self.assertRaises(ValueError):
            quality.jpeg(Image.fromarray(rgb), np.zeros_like(rgb), a)

    def test_protect(self):
        a = np.full((80, 100, 3), 135, np.uint8)
        b = a.copy()
        b[:20] = 255
        b[-20:] = 0
        result = quality.protect_tones(b, a)
        self.assertLess(result[1].mean(), 254)
        self.assertGreater(result[-1].mean(), 1)
        np.testing.assert_array_equal(result[25:55], a[25:55])

    def test_grouping(self):
        jobs = [(i, i, {"colorize": bool(i % 2)}) for i in range(4)]
        self.assertEqual([j[0] for j in workers.ordered(jobs)], [0, 2, 1, 3])

    def test_tuning_and_windows(self):
        with patch.dict(os.environ, PHOTO_MEMORY_MIB="2"):
            with self.assertRaises(ValueError):
                runtime.Policy.read()
        with (
            patch("sys.platform", "win32"),
            patch.object(runtime, "windows_free", return_value=7012),
        ):
            self.assertEqual(workers.available(), 7012)
        with (
            TemporaryDirectory() as tmp,
            patch("platformdirs.user_cache_path", return_value=Path(tmp)),
            patch.dict(os.environ, PHOTO_CACHE="1", PHOTO_COMPILED="1"),
        ):
            self.assertNotEqual(
                runtime.compiled("naf", "a", "1"), runtime.compiled("naf", "b", "1")
            )
            self.assertNotEqual(
                runtime.compiled("naf", "b", "2"), runtime.compiled("naf", "b", "1")
            )

    def test_manifest(self):
        manifest = json.loads(Path(__file__).with_name("corpus.json").read_text())
        self.assertEqual(len(set(v[2] for v in manifest.values())), 50)
        self.assertTrue(
            all(
                len(v[2]) == 64 and k.startswith("https://tile.loc.gov/")
                for k, v in manifest.items()
            )
        )
        for url, sha in models.MODELS.values():
            self.assertTrue(url.startswith("https://"))
            self.assertRegex(sha, r"^[a-f0-9]{64}$")
