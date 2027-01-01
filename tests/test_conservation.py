import unittest, tempfile, io, contextlib
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from photorestoration import (
    archive,
    cli,
    restore,
    ReviewSession,
    ReviewRequired,
    conservation,
    benchmark,
    review,
    scene,
    engine,
    assess,
)


class Release(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.src = self.root / "private-name.png"
        Image.linear_gradient("L").save(self.src)
        self.log = io.StringIO()
        quiet = contextlib.redirect_stderr(self.log)
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    def test_embedded(self):
        report = {}
        out = restore(self.src, mode="archival", report=report)
        self.assertTrue(report["stages"]["jpeg_verified"])
        with Image.open(out) as im:
            data = im.info["xmp"]
            self.assertIn(b"CreatorTool", data)
            for secret in [
                b"private-name",
                b"pr:Job",
                archive.digest(self.src).encode(),
            ]:
                self.assertNotIn(secret, data)
        self.assertEqual(set(self.root.iterdir()), {self.src, out})
        with Image.open(
            restore(
                self.src, self.root / "bare.jpg", mode="archival", no_provenance=True
            )
        ) as im:
            self.assertFalse(im.info.get("xmp"))

    def test_resume(self):
        out = restore(self.src, mode="archival", receipt=True)
        original = out.read_bytes()
        self.assertEqual(out, restore(self.src, mode="archival", resume=True))
        with self.assertRaises(ValueError):
            restore(self.src, mode="archival", resume=True, dpi=400)
        out.write_bytes(original + b"edited")
        with self.assertRaises(ValueError):
            restore(self.src, mode="archival", resume=True)
        self.assertEqual(out.read_bytes(), original + b"edited")

    def test_batch_rename(self):
        out = self.root / "out"
        args = [str(self.root), str(out), "--mode", "archival", "--resume"]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.group("batch", args), 0)
            self.src.rename(self.root / "changed.png")
            next(out.iterdir()).rename(out / "revised.jpg")
            self.assertEqual(cli.group("batch", args), 0)
        self.assertEqual(list(out.iterdir()), [out / "revised.jpg"])

    def test_private_cache(self):
        q = ReviewSession()
        with self.assertRaises(ReviewRequired) as ctx:
            restore(
                self.src, mode="archival", processing="expert", session=q, receipt=True
            )
        key = ctx.exception.report["pending_id"]
        self.assertEqual(q.preview(key, (1, 2, 20, 20), True).size, (19, 18))
        with self.assertRaises(ValueError):
            q.approve(key, visual_reviewed=False)
        self.assertEqual(list(self.root.iterdir()), [self.src])
        out = q.approve(key, visual_reviewed=True)
        self.assertTrue(archive.receipt(out)[1])
        self.assertFalse(q.pending)

    def test_changed_source(self):
        q = ReviewSession()
        with self.assertRaises(ReviewRequired) as ctx:
            restore(self.src, mode="archival", processing="expert", session=q)
        self.src.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            q.approve(ctx.exception.report["pending_id"], visual_reviewed=True)
        self.assertFalse(list(self.root.glob("*.jpg")))

    def test_early_and_late_checks(self):
        with (
            patch.object(assess, "Guard") as g,
            patch.object(engine.enhance, "restore", side_effect=lambda img, *_: img),
            patch.object(
                conservation, "face_test", side_effect=[(False, 0), (True, 0)]
            ),
        ):
            g.return_value.rows = g.return_value.all_rows = [[60, 60, 80, 80]]
            report = {}
            restore(self.src, ocr="off", report=report)
            self.assertEqual(report["stages"]["face_retries"], 1)
            self.assertIn("face treatment reduced", report["reasons"])
        with (
            patch.object(assess, "Guard") as g,
            patch.object(engine.enhance, "restore", side_effect=lambda img, *_: img),
            patch.object(conservation, "face_test", return_value=(False, 0)),
        ):
            g.return_value.rows = g.return_value.all_rows = [[60, 60, 80, 80]]
            with self.assertRaises(ValueError):
                restore(
                    self.src, self.root / "fail.jpg", visual_reviewed=True, ocr="off"
                )
        self.assertFalse((self.root / "fail.jpg").exists())

    def test_triage(self):
        a = engine.parser.parse_args(["test", "--hold-for-review"])
        review.start(a)
        a.reasons = ["color cast"]
        review.finish(a)
        self.assertIn("color cast", a.review_report["advisories"])
        a.strict_review = True
        with self.assertRaises(ReviewRequired):
            review.finish(a)
        a.strict_review = False
        a.reasons = ["small face"]
        with self.assertRaises(ReviewRequired):
            review.finish(a)

    def test_print_and_exclusion(self):
        y = np.tile(np.linspace(20, 180, 240), (160, 1))
        rgb = np.stack([y * 1.26, y * 1.10, y * 0.85], axis=2).astype(np.uint8)
        self.assertEqual(scene.classify(rgb), "sepia")
        rgb[:, :100] = rgb[:, :100, ::-1]
        self.assertNotIn(scene.classify(rgb), ("mono", "sepia"))
        gray = np.full_like(rgb, 110)
        result = scene.hint_colors(gray, [(80, 60, 39, 250, 50, 40)], [(93, 60, 7)])
        self.assertLess(np.ptp(result[60, 93]), 3)
        self.assertGreater(np.ptp(result[60, 80]), 35)

    def test_metric(self):
        self.assertAlmostEqual(
            float(
                benchmark.delta00(
                    np.array([50, 2.6772, -79.7751]), np.array([50, 0, -82.7485])
                )
            ),
            2.0425,
            places=4,
        )
        row = dict(
            event="event",
            split="test",
            strict=True,
            selective=False,
            needs_review=False,
        )
        self.assertEqual(benchmark.evaluate([row])["strict"]["unnecessary"], 1)
        with self.assertRaises(ValueError):
            benchmark.evaluate([row, dict(row, split="train")])

    def test_guarded_repair(self):
        a = engine.parser.parse_args(["scan"])
        review.start(a)
        src = np.zeros((64, 64, 3), np.uint8)
        mask = np.zeros(src.shape[:2], np.uint8)
        mask[10:20, 20:22] = 255
        with self.assertRaises(ValueError):
            conservation.repair(src, src + 1, mask, a, "local")
        self.assertTrue(
            np.array_equal(
                src,
                conservation.repair(src, src.copy(), mask, a, "local", automatic=True),
            )
        )

    def test_resume_never_carries_expert_approval(self):
        out = self.root / "out"
        out.mkdir()
        dest = out / (self.src.name + "-restored.jpg")
        restore(
            self.src,
            dest,
            mode="archival",
            processing="expert",
            receipt=True,
            visual_reviewed=True,
        )
        Image.new("RGB", (33, 25)).save(self.root / "second.png")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = cli.group(
                "batch",
                [
                    str(self.root),
                    str(out),
                    "--processing",
                    "expert",
                    "--mode",
                    "archival",
                    "--resume",
                ],
            )
        self.assertEqual(rc, 3)
        self.assertEqual(list(out.iterdir()), [dest])

    def test_protected_and_hints(self):
        with (
            patch.object(assess, "Guard") as guard,
            patch.object(engine.enhance, "restore", side_effect=lambda img, *_: img),
        ):
            guard.return_value.rows = guard.return_value.all_rows = []
            report = {}
            dest = restore(
                self.src,
                ocr="off",
                colorize=True,
                source_kind="color",
                protect=[(90, 90, 160, 160)],
                palette={
                    "colors": {"item": [212, 36, 44]},
                    "evidence": {"item": "reported"},
                    "photos": {self.src.name: [["item", 120, 120, 20]]},
                },
                report=report,
            )
            self.assertEqual(report["stages"]["palette_evidence"], ["reported"])
            with Image.open(dest) as im:
                self.assertLess(np.ptp(im.getpixel((120, 120))), 3)
                self.assertNotIn(b"item", im.info["xmp"])

    def test_high_depth_and_patch(self):
        raw = np.linspace(20000, 40000, 256 * 256).reshape((256, 256)).astype(np.uint16)
        gray = conservation.prepare16(raw)
        self.assertGreater(np.ptp(gray), np.ptp(raw) / 257)
        src = np.full((64, 64, 3), 100, np.uint8)
        src[15:20, 20:25] = 235
        mask = (src[:, :, 0] > 150).astype(np.uint8) * 255
        donor = conservation.donor(src, mask, 10, 10)
        self.assertTrue(np.all(donor == 100))
        with self.assertRaises(ValueError):
            conservation.donor(src, mask, 1, 1)

    def test_private_inventory(self):
        rows = archive.inventory([self.src])
        self.assertEqual(rows[0]["sha256"], archive.digest(self.src))
        self.assertNotIn("private-name", str(rows))
        self.assertEqual(list(self.root.iterdir()), [self.src])

    def test_feature_loss(self):
        src = np.zeros((120, 120, 3), np.uint8)
        src[:, 50:] = 170
        g = unittest.mock.Mock(all_rows=[[15, 15, 80, 80, 50, 45]], rows=[])
        with patch.object(assess, "detect", return_value=g.all_rows):
            self.assertFalse(conservation.face_test(src, np.zeros_like(src), g)[0])
            self.assertTrue(conservation.face_test(src, src, g)[0])
