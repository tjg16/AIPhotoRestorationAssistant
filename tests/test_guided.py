import unittest

import numpy as np
from photorestoration import guided


class ColorChecks(unittest.TestCase):
    def test_ocr_rectangle_does_not_restore_sepia(self):
        source = np.full((120, 120, 3), [190, 130, 82], np.uint8)
        source[50:55, 45:75] = 30
        restored = np.full_like(source, [115, 149, 185])
        mask = np.zeros(source.shape[:2], np.float32)
        mask[20:100, 20:100] = 1
        out = guided.detail(source, restored, mask)
        self.assertGreater(int(out[35, 65, 2]) - int(out[35, 65, 0]), 40)
        self.assertLess(out[52, 55].mean(), 60)
        self.assertLess(np.abs(np.diff(out[35].astype(float), axis=0)).max(), 4)

    def test_specks_and_strokes(self):
        pic = np.full((100, 100), 229, np.uint8)
        pic[20:23, 20:23] = 145
        pic[60:62, 10:85] = 65
        clean = guided.clean_dust(pic)
        self.assertEqual(clean[21, 21], 229)
        self.assertEqual(clean[61, 30], 65)

    def test_guidance(self):
        pic = np.full((100, 100, 3), 138, np.uint8)
        plan = dict(size=[100, 100], regions=[[6, 23, 1, 4, [45, 45, 25, 28]]])
        out = guided.apply(pic, plan)
        self.assertGreater(int(out[45, 45, 0]) - int(out[45, 45, 2]), 30)
        self.assertLess(np.ptp(out[0, 0]), 3)
        with self.assertRaises(ValueError):
            guided.apply(pic[:50], plan)

    def test_fabric_dust_is_local(self):
        layer = np.full((100, 100), 20, dtype=np.float32)
        layer[40:44, 20:24] = layer[40:44, 75:79] = 88
        guided.fabric_dust(layer, [0, 0, 49, 0, 49, 99, 0, 99])
        self.assertLess(layer[42, 22], 30)
        self.assertEqual(layer[42, 77], 88)

    def test_skin_spill_requires_reference(self):
        rgb = np.full((100, 100, 3), [201, 151, 126], np.uint8)
        rgb[40:60, 40:60] = [120, 140, 189]
        reasons = []
        rows = [[10, 10, 80, 80]]
        out = guided.skin_spill(rgb, rows, reasons)
        self.assertIn("cool face color", reasons)
        self.assertLess(out[50, 50, 2], out[50, 50, 0])
        rgb[:] = [120, 140, 189]
        np.testing.assert_array_equal(rgb, guided.skin_spill(rgb, rows, []))

    def test_invalid_region(self):
        for bad in (
            [20, 101, 1, 1],
            [0, 0, 10, 0],
            [10, 10, -1, 1],
            [0, 0, 1, 1, 2, 2],
        ):
            with self.assertRaises(ValueError):
                guided.validate(
                    dict(size=[200, 100], regions=[[6, 23, 1, 4, bad]]), (200, 100)
                )

    def test_guided_single_jpeg(self):
        from unittest.mock import patch
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from PIL import Image, JpegImagePlugin
        from photorestoration import (
            restore,
            ReviewRequired,
            ReviewSession,
            assess,
            engine,
        )

        with (
            TemporaryDirectory() as td,
            patch.object(assess, "Guard") as guard,
            patch.object(engine.enhance, "restore", side_effect=lambda pic, *_: pic),
            patch("photorestoration.scene.restore", side_effect=lambda pic, *_: pic),
        ):
            guard.return_value.rows = guard.return_value.all_rows = []
            src = Path(td) / "source.png"
            Image.linear_gradient("L").save(src)
            original = src.read_bytes()
            session = ReviewSession()
            plan = dict(size=[256, 256], regions=[[6, 23, 1, 4, [128, 128, 40, 40]]])
            with self.assertRaises(ReviewRequired) as exc:
                restore(
                    src,
                    session=session,
                    colorize=True,
                    color_guide=plan,
                    source_kind="mono",
                    ocr="off",
                    reviewer="off",
                    compact=True,
                )
            self.assertEqual(list(Path(td).iterdir()), [src])
            key = exc.exception.report["pending_id"]
            sample = session.preview(key)
            self.assertGreater(
                int(sample.getpixel((128, 128))[0])
                - int(sample.getpixel((128, 128))[2]),
                20,
            )
            path = session.approve(key, visual_reviewed=True)
            self.assertEqual(
                {p.resolve() for p in Path(td).iterdir()},
                {src.resolve(), path.resolve()},
            )
            self.assertEqual(src.read_bytes(), original)
            with Image.open(path) as im:
                self.assertEqual(JpegImagePlugin.get_sampling(im), 0)
                self.assertEqual(max(map(max, im.quantization.values())), 1)
                self.assertIn(b"Guided color", im.info["xmp"])
