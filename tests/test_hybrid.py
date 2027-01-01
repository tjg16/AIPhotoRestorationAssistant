"""Synthetic fixtures only. Tests never send an image."""

import io, unittest, tempfile, contextlib, json
from pathlib import Path
from unittest.mock import patch, Mock
import numpy as np
from PIL import Image
from photorestoration import hybrid as h, workflow as w


def face(x):
    return np.float32(
        [
            x,
            80,
            40,
            50,
            x + 10,
            92,
            x + 30,
            92,
            x + 20,
            103,
            x + 12,
            115,
            x + 28,
            115,
            1,
        ]
    )


class Hybrid(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.source = Path(d.name) / "scan.png"
        self.dest = self.source.with_suffix(".jpg")
        self.a = np.tile(np.arange(256, dtype=np.uint8)[None, :, None], (256, 1, 3))
        Image.fromarray(self.a).save(self.source)
        self.b = self.a.copy()
        self.b[80:130, 105:145] = [55, 25, 20]
        self.ref = self.source.with_name("edit.png")
        Image.fromarray(self.b).save(self.ref)

    def test_missing_center_subject(self):
        rows = [face(15), face(184)]
        with patch.object(h.assess, "detect", side_effect=[rows, rows + [face(105)]]):
            item = h.candidate(self.source, self.ref, extensive=True)
        self.assertTrue(item.report["count_disagreement"])
        y = h.assess.gray(h.read(item.jpeg))
        self.assertLess(
            np.abs(y[85:125, 110:140].astype("f") - self.a[85:125, 110:140, 0]).mean(),
            2,
        )
        with patch.object(h.assess, "detect", side_effect=[rows, rows + [face(105)]]):
            with self.assertRaisesRegex(ValueError, "count"):
                h.candidate(self.source, self.ref, route="cloud")

    def test_approval(self):
        with patch.object(h.assess, "detect", return_value=[]):
            item = h.candidate(self.source, self.ref, route="cloud")
        with self.assertRaises(ValueError):
            item.publish(self.dest, "other")
        self.assertFalse(self.dest.exists())
        item.publish(self.dest, item.token)
        with self.assertRaises(FileExistsError):
            item.publish(self.dest, item.token)
        self.source.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            item.publish(self.dest, item.token)
        self.assertEqual(list(self.dest.parent.glob("*.jpg")), [self.dest])

    def test_bad_reference(self):
        with self.assertRaises(ValueError):
            h.register(self.a[:, :, 0], self.a[:, ::-1])
        with self.assertRaises(ValueError):
            h.register(self.a[:, :, 0], self.a[:100])

    def test_routing(self):
        clean = np.tile(
            np.linspace(30, 215, 256, dtype=np.uint8)[None, :, None], (256, 1, 3)
        )
        self.assertEqual(h.plan(clean)["route"], "local")
        self.assertEqual(h.plan(clean, colorize=True)["route"], "hybrid")
        self.assertEqual(h.plan(clean, "cloud")["route"], "cloud")
        self.assertEqual(h.plan(clean, "local", True)["route"], "local")
        self.assertEqual(h.plan(np.full_like(clean, 90))["route"], "hybrid")

    def test_profile_clock_does_not_change_token(self):
        with patch.object(h.assess, "detect", return_value=[]):
            a = h.candidate(self.source, self.ref)
            profile = bytearray(h.SRGB.tobytes())
            profile[35] = (profile[35] + 1) % 60
            with patch.object(h, "SRGB") as other:
                other.tobytes.return_value = bytes(profile)
                b = h.candidate(self.source, self.ref)
            self.assertEqual(a.token, b.token)

    def test_budget(self):
        provider = Mock(side_effect=lambda n: n * 2)
        jobs = [("a", 1), ("b", 2)]
        for kwargs in [{}, dict(consent=True, limit=1), dict(consent=True, workers=4)]:
            with self.assertRaises(ValueError):
                list(h.schedule(jobs, provider, **kwargs))
        provider.assert_not_called()
        self.assertEqual(
            dict(h.schedule(jobs, provider, consent=True)), {"a": 2, "b": 4}
        )

    def test_retry(self):
        real = h.blend
        with (
            patch.object(h.assess, "detect", return_value=[face(105)]),
            patch.object(
                h,
                "blend",
                side_effect=[
                    np.zeros_like(self.a),
                    real(self.a, self.a, np.zeros((256, 256), np.uint8), 1),
                ],
            ),
        ):
            item = h.candidate(self.source, self.ref)
            self.assertEqual(item.report["retries"], 1)

    def test_end_to_end(self):
        args = [
            str(self.source),
            "--route",
            "hybrid",
            "--colorize",
            "--reference",
            str(self.ref),
        ]
        with (
            patch.object(h.assess, "detect", return_value=[]),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            self.assertEqual(w.main(args + ["--preview"]), 3)
            self.assertFalse(self.dest.exists())
            token = json.loads(out.getvalue())["token"]
            self.assertEqual(
                w.main(args + ["--approve", token, "-o", str(self.dest)]), 0
            )
        self.assertTrue(self.dest.exists())

    def test_no_implicit_upload(self):
        args = [str(self.source), "--colorize", "--route", "hybrid", "--preview"]
        with (
            patch.object(w, "external") as provider,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(w.main(args), 3)
            with self.assertRaises(SystemExit):
                w.main(args + ["--provider", "editor"])
            with self.assertRaises(SystemExit):
                w.main(
                    args
                    + ["--route", "local", "--allow-upload", "--provider", "editor"]
                )
            provider.assert_not_called()

    def test_window_provider(self):
        args = [
            str(self.source),
            "--route",
            "hybrid",
            "--colorize",
            "--allow-upload",
            "--provider",
            "editor",
            "--window",
            "-o",
            str(self.dest),
        ]
        with (
            patch.object(w, "external", return_value=self.ref.read_bytes()),
            patch.object(h.assess, "detect", return_value=[]),
            patch("photorestoration.desk.decide", return_value=False),
        ):
            self.assertEqual(w.main(args), 3)
            self.assertFalse(self.dest.exists())
