import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import numpy as np
from PIL import Image
from photorestoration import (
    restore,
    ReviewRequired,
    ReviewSession,
    guided,
    workers,
    scene,
    assess,
    engine,
    models,
)


class SpeedTests(unittest.TestCase):
    def test_revised_regions_match_fresh(self):
        rng = np.random.default_rng(3)
        rgb = rng.integers(0, 256, (240, 360, 3), dtype=np.uint8)
        cache = {}
        a = [4, 12, 1, 5, [60, 100, 20, 40]]
        b = [-5, -25, 0.67, 6, [17, 120, 90, 73, 82, 140]]
        c = [3, 7, 0.6, 3, [334, 50, 21, 15]]
        for regions in [[a, c], [b, c], [b, a, c], [a, c], [], [b], [b]]:
            plan = dict(size=[360, 240], regions=regions)
            np.testing.assert_array_equal(
                guided.apply(rgb, plan, cache), guided.apply(rgb, plan)
            )

    def test_cache_invalidation(self):
        with (
            TemporaryDirectory() as d,
            patch.object(workers, "available", return_value=9500),
            patch.dict(os.environ, PHOTO_CACHE="1"),
            patch.object(assess, "Guard") as guard,
            patch.object(
                engine.enhance, "restore", side_effect=lambda pic, *_: pic
            ) as render,
            patch.object(scene, "restore", side_effect=lambda pic, *_: pic),
        ):
            guard.return_value.rows = guard.return_value.all_rows = []
            path = Path(d) / "photo.png"
            Image.linear_gradient("L").save(path)
            s = ReviewSession()

            def attempt(value):
                with self.assertRaises(ReviewRequired) as exc:
                    restore(
                        path,
                        session=s,
                        processing="intelligent",
                        ocr="off",
                        reviewer="off",
                        compact=True,
                        colorize=True,
                        source_kind="mono",
                        color_guide=dict(
                            size=[256, 256],
                            regions=[[6, value, 1, 4, [128, 128, 42, 42]]],
                        ),
                    )
                return exc.exception.report["stages"]

            attempt(22)
            self.assertTrue(attempt(18)["reused_color_base"])
            self.assertEqual(render.call_count, 1)
            Image.linear_gradient("L").rotate(90).save(path)
            self.assertFalse(attempt(18).get("reused_restoration"))
            self.assertEqual(render.call_count, 2)
            s.clear()
            self.assertIsNone(s.base)
            self.assertFalse(list(Path(d).glob("*.jpg")))

    def test_prefetch_order(self):
        with TemporaryDirectory() as d:
            paths = [Path(d) / str(i) for i in range(3)]
            for p in paths:
                p.write_bytes(b"sample")
            jobs = [(p, None, None) for p in paths]
            self.assertEqual(list(workers.prefetch(jobs)), jobs)

    def test_adaptive_consensus(self):
        rgb = np.full((80, 80, 3), [155, 122, 111], np.uint8)
        with (
            patch.object(scene, "subjects", return_value=[]),
            patch.object(models, "filename", return_value=Path(__file__)),
            patch.object(models, "colorize", return_value=rgb) as call,
            patch.object(
                scene,
                "inspect",
                return_value=(np.zeros((80, 80)), 0.03, dict(cast=0, face=0, bleed=0)),
            ),
        ):
            scene.compare(rgb, [], "adaptive")
            self.assertEqual(call.call_count, 2)
            call.reset_mock()
            scene.compare(rgb, [], "auto")
            self.assertEqual(call.call_count, 4)
            call.reset_mock()
            call.side_effect = [rgb, 255 - rgb, rgb, rgb]
            scene.compare(rgb, [], "adaptive")
            self.assertEqual(call.call_count, 4)

    def test_tuning(self):
        with patch.dict(os.environ, PHOTO_THREADS="1"):
            self.assertEqual(workers.threads(), 1)

    def test_stream_does_not_approve(self):
        from photorestoration import review_stream

        with (
            TemporaryDirectory() as d,
            patch.object(workers, "available", return_value=8000),
        ):
            src = Path(d) / "scan.png"
            Image.linear_gradient("L").save(src)
            jobs = [
                (
                    src,
                    Path(d) / f"{i}.jpg",
                    dict(
                        mode="archival",
                        processing="expert",
                        reviewer="off",
                        compact=True,
                    ),
                )
                for i in range(2)
            ]
            rows = list(review_stream(jobs))
            self.assertTrue(
                all(path is None and report["held"] for _, path, report, _ in rows)
            )
            self.assertFalse(list(Path(d).glob("*.jpg")))
            with self.assertRaises(ValueError):
                list(review_stream(jobs * 2))

    def test_accelerator_falls_back_on_disagreement(self):
        from photorestoration import enhance
        from unittest.mock import Mock

        image = np.full((310, 310, 3), 97, np.uint8)
        gpu = Mock()
        gpu.get_providers.return_value = ["CoreMLExecutionProvider"]
        gpu.run.side_effect = lambda _, d: [d["input"] + 0.5]
        cpu = Mock()
        cpu.run.side_effect = lambda _, d: [d["input"]]
        with (
            patch.object(models, "session", return_value=gpu),
            patch("photorestoration.workers.session", return_value=cpu),
        ):
            np.testing.assert_array_equal(enhance.deblur(image), image)
        self.assertEqual(gpu.run.call_count, 1)

    def test_concurrent_review_preserves_flags(self):
        from photorestoration import inspection, localvision
        from types import SimpleNamespace

        a = SimpleNamespace(
            reviewer="auto",
            reasons=["damage"],
            advisories=[],
            stages={},
            colorize=False,
        )
        pic = np.full((140, 140, 3), 122, np.uint8)

        def advise(first, last, report):
            report.reasons.append("local reviewer face")
            report.stages["reviewer"] = {"status": "completed"}

        with (
            patch.object(workers, "available", return_value=8000),
            patch.object(localvision, "advise", side_effect=advise) as advisor,
            patch.dict(os.environ, PHOTO_OVERLAP="1"),
        ):
            a.review_task = workers.start_review(pic, pic, a)
            inspection.paired(pic, pic, [], a)
            self.assertEqual(advisor.call_count, 1)
            self.assertTrue(a.stages["overlapped_review"])
            self.assertEqual(a.reasons, ["damage", "local reviewer face"])
