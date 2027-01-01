import contextlib, io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from photorestoration import restore, ReviewRequired, cli, review, assess, enhance, film
from photorestoration.engine import parser
from photorestoration.server import create
import numpy as np


class Processing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.src = self.root / "scan.png"
        Image.new("RGB", (100, 100), "gray").save(self.src)

    def test_picker(self):
        for answer, choice in [
            ("", "intelligent"),
            ("2", "automatic"),
            ("3", "expert"),
        ]:
            args = parser.parse_args([str(self.src)])
            with (
                patch("sys.stdin", io.StringIO(answer + "\n")) as stdin,
                patch.object(stdin, "isatty", return_value=True),
                contextlib.redirect_stderr(io.StringIO()) as out,
            ):
                cli.choose_processing(args, [])
                self.assertIn(
                    "requires individual visual review of every photo", out.getvalue()
                )
                self.assertEqual(args.processing, choice)
                self.assertEqual(args.hold_for_review, choice == "intelligent")
                cli.choose_processing(args, ["--processing", choice])
                self.assertEqual(out.getvalue().count("Which processing"), 1)

    def test_default_clean_then_flagged(self):
        args = parser.parse_args([str(self.src), "--hold-for-review", "--colorize"])
        self.assertEqual(args.processing, "intelligent")
        review.start(args)
        guard = unittest.mock.Mock(rows=[], all_rows=[])
        review.signals(args, guard, 2, 110, 90, np.zeros((5, 5)))
        review.finish(args)
        self.assertFalse(args.review_report["visual_review"])
        review.signals(args, guard, 4, 30, 90, np.zeros((5, 5)))
        with self.assertRaises(ReviewRequired) as caught:
            review.finish(args)
        self.assertEqual(caught.exception.report["reasons"], ["low contrast"])
        review.start(args)
        self.assertFalse(args.reasons)

    def test_automatic_flags_stay_local(self):
        args = parser.parse_args(
            [str(self.src), "--processing", "automatic", "--hold-for-review"]
        )
        review.start(args)
        args.reasons.append("low contrast")
        review.finish(args)
        self.assertFalse(args.review_report["held"])
        self.assertFalse(args.review_report["visual_review"])
        self.assertTrue(args.review_report["reasons"])

    def test_expert_then_reviewed(self):
        with self.assertRaises(ReviewRequired) as caught:
            restore(self.src, processing="expert", mode="archival")
        self.assertTrue(caught.exception.report["held"])
        self.assertEqual(list(self.root.iterdir()), [self.src])
        output = restore(
            self.src, processing="expert", mode="archival", visual_reviewed=True
        )
        self.assertEqual(list(self.root.glob("*.jpg")), [output])
        with self.assertRaises(ValueError):
            restore(
                self.src, processing="expert", mode="archival", visual_reviewed=True
            )

    def test_batch_withholds_individually(self):
        dest = self.root / "out"
        with contextlib.redirect_stderr(io.StringIO()) as log:
            rc = cli.group(
                "batch",
                [
                    str(self.root),
                    str(dest),
                    "--processing",
                    "expert",
                    "--mode",
                    "archival",
                    "--brief",
                ],
            )
        self.assertEqual(rc, 3)
        message = json.loads(log.getvalue())
        self.assertTrue(message["held"])
        self.assertFalse(list(dest.iterdir()))
        with self.assertRaises(SystemExit):
            cli.group("batch", [str(self.root), str(dest), "--visual-reviewed"])

    def test_color_review_before_commit(self):
        with (
            patch.object(assess, "Guard") as guard,
            patch.object(enhance, "restore", side_effect=lambda rgb, *_: rgb),
            patch.object(
                film, "text_mask", return_value=np.zeros((100, 100), np.uint8)
            ),
            patch("photorestoration.models.colorize", side_effect=lambda rgb, *_: rgb),
        ):
            guard.return_value.rows = guard.return_value.all_rows = []
            with self.assertRaises(ReviewRequired) as caught:
                restore(self.src, hold_for_review=True, colorize=True)
            self.assertIn("color weak", caught.exception.report["reasons"])
            self.assertFalse(list(self.root.glob("*.jpg")))


class MCP(unittest.IsolatedAsyncioTestCase):
    async def test_expert_gate(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            Image.new("RGB", (60, 70)).save(root / "test.png")
            server = create(root)
            args = dict(photo="test.png", processing="expert", mode="archival")
            response = await server.call_tool("restore_photo", args)
            self.assertIn("individual expert review", str(response))
            self.assertFalse(list(root.glob("*.jpg")))
            await server.call_tool("restore_photo", dict(args, visual_reviewed=True))
            self.assertEqual(len(list(root.glob("*.jpg"))), 1)
