from pathlib import Path
import tempfile, unittest
from unittest.mock import patch
import numpy as np
from PIL import Image
from photorestoration import restore, models, setup, finish, assess, enhance, film


class Review(unittest.TestCase):
    def test_preflight(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(models, "ROOT", Path(tmp)),
            patch.object(setup, "fetch", side_effect=AssertionError),
        ):
            self.assertEqual(set(models.MODELS), set(setup.WEIGHT_BYTES))
            models.filename("lama").write_bytes(b"bad")
            report = setup.preflight(["ddcolor", "lama", "ddcolor", "dbcnn_model"])
            self.assertEqual(report["damaged"], ["lama"])
            self.assertEqual(report["replacement_bytes"], setup.WEIGHT_BYTES["lama"])
            self.assertEqual(
                report["download_bytes"],
                sum(
                    setup.WEIGHT_BYTES[k]
                    for k in ("ddcolor", "dbcnn_model", "dbcnn_data")
                ),
            )

    def test_separate_regions(self):
        a = np.zeros((100, 600, 3), np.uint8)
        m = np.zeros(a.shape[:2], np.uint8)
        m[50, [20, 560]] = 255
        calls = []

        def fill(crop, mask):
            calls.append(crop.shape[1])
            return np.full_like(crop, 200)

        result = finish.repair_regions(a, m, fill)
        self.assertEqual(len(calls), 2)
        self.assertTrue(np.all(result[m == 0] == 0))
        self.assertTrue(np.all(result[m > 0] == 200))

    def test_annotation(self):
        a = np.full((100, 100, 3), 100, np.uint8)
        a[20:80, [30, 70]] = 255
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(assess, "Guard") as guard,
            patch.object(
                film, "text_mask", return_value=np.full((100, 100), 255, np.uint8)
            ),
            patch.object(enhance, "restore", side_effect=lambda a, *_: a),
        ):
            guard.return_value.rows = guard.return_value.all_rows = []
            p = Path(tmp) / "scan.png"
            Image.fromarray(a).save(p)
            dest = restore(p, remove_mark=[(30, 19, 30, 81, 5)], rotate=90)
            with Image.open(dest) as im:
                out = np.rot90(np.asarray(im), -1)
                self.assertLess(out[50, 30, 0], 120)
                self.assertGreater(out[50, 70, 0], 248)
            self.assertEqual(len(list(p.parent.glob("*.jpg"))), 1)
            with self.assertRaises(ValueError):
                restore(p, output=p.parent / "bad.jpg", colorize=True, color_strength=4)

    def test_color(self):
        a = np.full((100, 100, 3), [255, 20, 20], np.uint8)
        normalized = finish.normalize(a, [], np.full((100, 100), 55, np.float32))
        self.assertLess(np.ptp(normalized[0, 0]), 120)
        mild = np.full_like(a, [146, 126, 114])
        vivid = finish.vibrance(mild, [(25, 25, 50, 50)], 2)
        self.assertGreater(np.ptp(vivid[0, 0]), np.ptp(vivid[50, 50]))
        self.assertGreater(np.ptp(vivid[50, 50]), np.ptp(mild[0, 0]))
