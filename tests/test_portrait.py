"""Private-photo free RapidRetouch contract checks."""

import io
from pathlib import Path
import tempfile, unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from photorestoration import portrait as p, hybrid, archive, engine


class Portrait(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.im = np.tile(np.arange(200, dtype="uint8")[None, :, None], (200, 1, 3))
        self.row = np.array(
            [30, 30, 120, 130, 65, 70, 115, 70, 90, 90, 70, 120, 110, 120, 0.96],
            dtype="f",
        )

    def test_absent_and_off(self):
        with (
            patch.object(p.models, "ROOT", self.root),
            patch.object(p.subprocess, "run") as run,
        ):
            self.assertEqual(p.apply(self.im, [self.row])[1]["status"], "not installed")
            self.assertEqual(
                p.apply(self.im, [self.row], mode="off")[1]["status"], "off"
            )
            with self.assertRaisesRegex(ValueError, "install"):
                p.apply(self.im, [self.row], mode="on")
            run.assert_not_called()

    def test_invalid_bundle(self):
        with patch.object(p.models, "ROOT", self.root):
            p.location().parent.mkdir()
            p.location().write_bytes(b"not the approved source")
            with self.assertRaisesRegex(ValueError, "checksum"):
                p.revision()

    def test_receipt(self):
        src = self.root / "p.jpg"
        src.write_bytes(b"s")
        args = engine.parser.parse_args([str(src)])
        with patch.object(p, "revision", return_value=None):
            a = archive.identity(args, None)
        with patch.object(p, "revision", return_value=p.REV):
            self.assertNotEqual(a, archive.identity(args, None))

    def test_skip(self):
        with (
            patch.object(p, "revision", return_value=p.REV),
            patch.object(p.subprocess, "run") as run,
        ):
            for img, rows, uncertain in [
                (self.im, [], False),
                (self.im, [self.row[:4]], False),
                (self.im, [self.row], True),
                (self.im * 0, [self.row], False),
                (self.im, [self.row * 0.3], False),
            ]:
                self.assertIs(p.apply(img, rows, uncertain=uncertain)[0], img)
            run.assert_not_called()

    def test_locks_and_limits(self):
        for delta in (1, 5, 20):
            output = io.BytesIO()
            np.savez(output, **{"0": self.im[30:160, 30:150] + delta})
            locks = np.zeros(self.im.shape[:2], np.uint8)
            locks[30:60] = 255
            with (
                patch.object(p, "revision", return_value=p.REV),
                patch.object(
                    p.subprocess,
                    "run",
                    return_value=SimpleNamespace(stdout=output.getvalue()),
                ) as run,
            ):
                img, report = p.apply(self.im, [self.row], locks=locks)
                self.assertEqual(report["applied"], int(delta == 1))
                self.assertTrue(np.array_equal(img[:60], self.im[:60]))
                self.assertTrue(np.array_equal(img[:, 150:], self.im[:, 150:]))
                with np.load(io.BytesIO(run.call_args.kwargs["input"])) as images:
                    self.assertEqual(images["0"].shape, (130, 120, 3))

    def test_worker_failure(self):
        with (
            patch.object(p, "revision", return_value=p.REV),
            patch.object(p.subprocess, "run", side_effect=OSError),
        ):
            self.assertEqual(p.apply(self.im, [self.row])[1]["status"], "worker failed")
            with self.assertRaises(RuntimeError):
                p.apply(self.im, [self.row], mode="on")

    def test_cloud_bypass(self):
        from PIL import Image

        path = self.root / "source.png"
        Image.fromarray(self.im).save(path)
        with (
            patch.object(hybrid.assess, "detect", return_value=[self.row]),
            patch.object(p, "apply") as run,
        ):
            hybrid.candidate(path, path, route="cloud")
            run.assert_not_called()

    def test_real_engine_if_present(self):
        if not p.revision():
            self.skipTest("optional offline engine absent")
        out, report = p.apply(self.im, [self.row], mode="on")
        self.assertEqual(report["applied"], 1)
        self.assertTrue(np.array_equal(out[70, 65], self.im[70, 65]))
        self.assertTrue(np.array_equal(out[120, 90], self.im[120, 90]))
        self.assertLessEqual(report["peak"], 9)
