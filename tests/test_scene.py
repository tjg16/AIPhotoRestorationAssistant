import unittest, tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from photorestoration import models, scene, retouch, restore, assess, enhance, film


class Scene(unittest.TestCase):
    def test_seed_boundary_and_reference(self):
        a = np.full((70, 90, 3), 90, np.uint8)
        a[:, 45:] = 200
        supplied = np.full((5, 5, 3), [190, 100, 65], np.uint8)
        plan = {
            "colors": {"coat": {"sample": [0, 0, 5, 5]}},
            "photos": {"a.png": [["coat", 40, 33, 20]], "b.png": [["coat", 14, 10, 7]]},
        }
        hints = scene.palette_hints(plan, "a.png", supplied)
        result = scene.hint_colors(a, hints)
        self.assertGreater(int(result[33, 40, 0]) - int(result[33, 40, 2]), 35)
        self.assertLess(np.ptp(result[33, 48]), 3)
        self.assertEqual(
            scene.palette_hints(plan, "b.png", supplied)[0][3:], hints[0][3:]
        )
        self.assertEqual(scene.palette_hints(plan, "unrelated.png", supplied), [])
        with self.assertRaises(ValueError):
            scene.palette_hints(plan, "a.png")

    def test_kinds(self):
        a = np.full((70, 90, 3), 100, np.uint8)
        self.assertEqual(scene.classify(a), "mono")
        a[:] = [160, 135, 110]
        self.assertEqual(scene.classify(a), "sepia")
        a[5:14] = [14, 40, 180]
        self.assertEqual(scene.classify(a), "hand")
        with patch.object(models, "colorize", side_effect=AssertionError):
            for kind in ("faded", "color", "hand"):
                self.assertEqual(scene.restore(a, [], kind, "auto", 1.0).shape, a.shape)

    def test_guided_bands(self):
        import cv2 as cv

        rng = np.random.default_rng(5)
        light = rng.uniform(0, 100, (1070, 110)).astype(np.float32)
        colors = rng.uniform(-15, 15, (350, 50, 2)).astype(np.float32)
        self.assertTrue(
            np.allclose(
                scene.refine(light, colors),
                scene.guided(
                    light,
                    cv.resize(colors, (110, 1070), interpolation=cv.INTER_CUBIC),
                    2,
                ),
                atol=0.001,
            )
        )

    def test_fold(self):
        a = np.full((180, 210, 3), 135, np.uint8)
        a[20:161, 90:95] = 195
        a[20:161, 95:100] = 85
        result = retouch.flatten(a, [(95, 16, 95, 165, 18)])
        self.assertTrue(np.array_equal(a[:, :80], result[:, :80]))
        self.assertLess(result[50:140, 90:100].std(), a[50:140, 90:100].std())

    def test_scratch_protection(self):
        a = np.full((210, 210, 3), 145, np.uint8)
        a[50:110, [30, 90, 150]] = 250
        score = np.zeros((1, 1, 224, 224), np.float32)
        for x in (30, 90, 150):
            score[0, 0, 50:110, x] = 0.97
        text = np.zeros((210, 210), np.uint8)
        text[:, 90] = 255
        with patch.object(models, "session") as net:
            net.return_value.run.side_effect = [[score], [np.rot90(score, axes=(2, 3))]]
            mask = retouch.scratch_mask(a, [(20, 40, 20, 80)], text)
            self.assertFalse(mask[:, :100].any())
            self.assertTrue(mask[:, 150].any())

    def test_thorough_one_jpeg(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(assess, "Guard") as guard,
            patch.object(
                film, "text_mask", return_value=np.zeros((280, 910), np.uint8)
            ),
            patch.object(enhance, "restore", side_effect=lambda a, *_: a),
            patch.object(scene, "subjects", return_value=[]),
            patch.object(models, "filename", return_value=Path(__file__)),
            patch.object(models, "session"),
            patch.object(
                models,
                "colorize",
                side_effect=lambda a, name, *_: np.full_like(a, [135, 113, 102]),
            ) as predict,
        ):
            guard.return_value.rows = guard.return_value.all_rows = []
            source = Path(d).resolve() / "a.png"
            Image.new("L", (910, 280), 110).save(source)
            before = source.read_bytes()
            dest = restore(
                source,
                colorize=True,
                thorough=True,
                color_strength=2,
                scratch_detector="off",
                hint=[(32, 32, 9, 70, 110, 140)],
            )
            self.assertEqual(predict.call_count, 8)
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual(set(Path(d).resolve().iterdir()), {source, dest})
            with Image.open(dest) as im:
                self.assertEqual(im.size, (910, 280))
                self.assertTrue(im.info.get("icc_profile"))
                self.assertEqual(max(im.quantization[0]), 1)
