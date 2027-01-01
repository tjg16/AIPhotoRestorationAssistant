import contextlib, io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from photorestoration import (
    restore,
    ReviewRequired,
    cli,
    inspection,
    localvision,
    archive,
    engine,
    workers,
    models,
)


class Offline(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.photo = self.root / "first.png"
        Image.linear_gradient("L").save(self.photo)

    def test_compact_and_private(self):
        out = self.root / "out"
        error = io.StringIO()
        stdout = io.StringIO()
        with contextlib.redirect_stderr(error), contextlib.redirect_stdout(stdout):
            status = cli.group(
                "batch", [str(self.root), str(out), "--compact", "--mode", "archival"]
            )
        self.assertEqual(status, 0)
        self.assertEqual(len(list(out.iterdir())), 1)
        self.assertNotIn("first", error.getvalue() + stdout.getvalue())
        self.assertEqual(json.loads(error.getvalue())["batch"]["saved"], 1)

    def test_window(self):
        with patch("photorestoration.desk.decide", return_value=False):
            with self.assertRaises(ReviewRequired):
                restore(
                    self.photo,
                    mode="archival",
                    processing="expert",
                    window=True,
                    brief=True,
                )
        self.assertFalse(list(self.root.glob("*.jpg")))
        with patch("photorestoration.desk.decide", return_value=True):
            report = {}
            out = restore(
                self.photo,
                mode="archival",
                processing="expert",
                window=True,
                receipt=True,
                brief=True,
                report=report,
            )
            self.assertTrue(archive.receipt(out)[1])
            self.assertTrue(report["visual_reviewed"])
            self.assertEqual(set(self.root.iterdir()), {self.photo, out})

    def test_pilot_no_save(self):
        import sys

        buf = io.StringIO()
        with (
            contextlib.redirect_stdout(buf),
            patch.object(
                sys, "argv", ["tool", "pilot", str(self.photo), "--mode", "archival"]
            ),
        ):
            self.assertEqual(cli.dispatch(), 0)
        self.assertEqual(json.loads(buf.getvalue())["saved"], 0)
        self.assertEqual(list(self.root.iterdir()), [self.photo])

    def test_reviewer_no_override(self):
        a = engine.parser.parse_args(["photo", "--reviewer", "qwen"])
        a.reasons = ["small face"]
        a.stages = {}
        a.advisories = []
        with (
            patch.object(localvision, "assess_pair", return_value="clean"),
            patch.object(Path, "exists", return_value=True),
            patch("photorestoration.workers.available", return_value=15000),
        ):
            localvision.advise(None, None, a)
        self.assertEqual(a.reasons, ["small face"])
        with patch.object(localvision, "ROOT", self.root):
            localvision.advise(None, None, a)
        self.assertIn("requested reviewer unavailable", a.reasons)

    def test_fold(self):
        y = np.full((260, 220), 140, np.uint8)
        y[18:224, 90:94] = 193
        y[18:224, 94:98] = 81
        blocked = np.zeros_like(y)
        self.assertFalse(inspection.folds(y, blocked)[0][2])
        blocked[:, 80:120] = 255
        self.assertTrue(inspection.folds(y, blocked)[0][2])
        a = engine.parser.parse_args(["photo"])
        a.advisories = []
        a.stages = {}
        a.reasons = []
        pic = np.repeat(y[:, :, None], 3, axis=2)
        self.assertTrue(np.array_equal(inspection.surface(pic, [], blocked, a), pic))
        fixed = inspection.surface(pic, [], blocked * 0, a)
        self.assertLess(fixed.std(), pic.std())
        self.assertIn("automatic fold correction", a.reasons)

    def test_border(self):
        src = np.full((300, 400, 3), 180, np.uint8)
        src[10:20, ::4] = 20
        damaged = src.copy()
        damaged[12:19, 140:165] = 255
        mask = np.zeros(src.shape[:2], np.uint8)
        mask[12:19, 140:165] = 255
        self.assertTrue(np.array_equal(src, inspection.border(damaged, mask)))
        with self.assertRaises(ValueError):
            inspection.border(np.full_like(src, 155), mask)

    def test_material(self):
        img = np.full((140, 160, 3), 120, np.uint8)
        img[:, 90:] = 200
        result = inspection.objects(img, [("clothing", 70, 60, 55, 160, 55, 88)])
        self.assertGreater(np.ptp(result[60, 70]), 45)
        self.assertLess(np.ptp(result[60, 104]), 3)
        with self.assertRaises(ValueError):
            inspection.objects(img, [("unknown", 70, 60, 55, 160, 55, 88)])

    def test_cache(self):
        with (
            patch.object(models, "filename", return_value=self.photo),
            patch.object(workers, "available", return_value=10000),
            patch.object(models, "open_session", return_value=object()) as opened,
            patch.dict("os.environ", {"PHOTO_CACHE": "1"}),
        ):
            workers.pool.clear()
            models.session("scratch")
            models.session("scratch")
            self.assertEqual(opened.call_count, 1)
            self.photo.write_bytes(b"changed")
            models.session("scratch")
            self.assertEqual(opened.call_count, 2)
            workers.pool.clear()

    def test_bounded(self):
        src = np.full((96, 96, 3), 60, np.uint8)
        src[:, 50:] = [230, 70, 230]
        report = {}
        inspection.corrections(src, [[15, 20, 60, 62]], report)
        self.assertLessEqual(len(report["regional_trials"]), 3)
        for trial in report["regional_trials"]:
            if trial["accepted"]:
                self.assertLessEqual(trial["after"], trial["before"])

    def test_pair_no_files(self):
        import base64

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            engine.run(
                engine.parser.parse_args(
                    [str(self.photo), "--mode", "archival", "--focus-preview"]
                )
            )
        with Image.open(io.BytesIO(base64.b64decode(buf.getvalue()))) as frame:
            self.assertEqual(frame.size, (768, 384))
        self.assertEqual(list(self.root.iterdir()), [self.photo])

    def test_compact_holds(self):
        a = engine.parser.parse_args(
            [str(self.photo), "--compact", "--no-colorize", "--reviewer", "off"]
        )
        with (
            patch.object(engine.assess, "Guard") as g,
            patch.object(engine.enhance, "restore", side_effect=lambda p, *_: p),
            patch.object(
                inspection,
                "paired",
                side_effect=lambda src, out, rows, opt: opt.reasons.append(
                    "small face"
                ),
            ),
        ):
            g.return_value.all_rows = g.return_value.rows = []
            with self.assertRaises(ReviewRequired):
                engine.run(a)
        self.assertFalse(list(self.root.glob("*.jpg")))
