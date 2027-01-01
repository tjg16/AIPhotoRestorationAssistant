"""Interactive choices must be resolved once, before any outputs exist."""

import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from photorestoration import cli, models, enhance
from photorestoration.engine import parser
import numpy as np


class ColorChoice(unittest.TestCase):
    def test_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for f in ("one.png", "two.png"):
                Image.new("L", (60, 80)).save(root / f)
            for answer, expected in [("Yes", True), ("No", False)]:
                decisions = []

                def record(args, box):
                    decisions.append((args.colorize, args.color_strength))

                with (
                    patch.object(cli, "run", record),
                    patch.object(sys, "stdin", io.StringIO(answer + "\nRich\n")),
                    patch.object(sys, "stderr", io.StringIO()) as out,
                ):
                    self.assertEqual(
                        cli.group("batch", [str(root), str(root / answer)]), 0
                    )
                    self.assertEqual(
                        decisions, [(expected, 1.5 if expected else None)] * 2
                    )
                    self.assertEqual(
                        out.getvalue().count(cli.LEVEL_QUESTION), int(expected)
                    )
                    self.assertEqual(out.getvalue().count("Yes/No"), 1)

    def test_levels(self):
        for answer, value in [
            ("", "2"),
            ("Vivid", "2"),
            ("Natural", "1"),
            ("1.5", "1.5"),
            ("Maximum", "2.5"),
        ]:
            args = parser.parse_args(["input.jpg"])
            with (
                patch.object(sys, "stdin", io.StringIO("Yes\n" + answer + "\n")),
                patch.object(sys, "stderr", io.StringIO()) as out,
            ):
                cli.choose_color(args)
                self.assertIn("Vivid recommended", out.getvalue())
                self.assertEqual(args.color_strength, float(value))
        for response in ("yes\n", "yes\nunknown\n"):
            with (
                patch.object(sys, "stdin", io.StringIO(response)),
                patch.object(sys, "stderr", io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                cli.choose_color(parser.parse_args(["input.jpg"]))

    def test_genealogy_strength(self):
        with (
            patch.object(
                sys,
                "argv",
                ["photo-restore", "genealogy", "root", "scan.png", "--reviewed"],
            ),
            patch.object(sys, "stdin", io.StringIO("Yes\nMaximum\n")),
            patch("photorestoration.genealogy.derivative") as derivative,
        ):
            cli.main()
            self.assertEqual(
                derivative.call_args.args[-1], ["--colorize", "--color-strength", "2.5"]
            )

    def test_cli_choice(self):
        for option, expected in [
            ("--no-colorize", False),
            ("--colorize", True),
            ("--bw", None),
            ("--analyze", None),
            ("--inspect", None),
        ]:
            args = parser.parse_args(["input.jpg", option])
            with patch.object(sys, "stdin", None):
                cli.choose_color(args)
            self.assertIs(args.colorize, expected)
        with (
            patch.object(sys, "stdin", io.StringIO("")),
            patch.object(sys, "stderr", io.StringIO()),
            self.assertRaises(SystemExit),
        ):
            cli.choose_color(parser.parse_args(["input.jpg"]))

    def test_luminance(self):
        fake = unittest.mock.MagicMock()
        fake.get_inputs.return_value[0].name = "input"
        fake.run.return_value = [np.full((1, 2, 512, 512), 12, dtype=np.float32)]
        image = np.full((60, 80, 3), 140, np.uint8)
        with (
            patch.object(models, "session", return_value=fake),
            patch.object(models, "filename", return_value=Path(__file__)),
        ):
            out = models.colorize(image, "ddcolor")
            self.assertEqual(out.shape, image.shape)
            self.assertGreater(np.ptp(out[0, 0]), 5)

    def test_wide_scratch(self):
        a = np.full((800, 900, 3), 135, np.uint8)
        a[120:570, 200:206] = 255
        mask = enhance.damage(a, [])
        multi = enhance.multiscale_damage(a, [], mask)
        self.assertGreater(np.count_nonzero(multi), np.count_nonzero(mask))
        guarded = enhance.multiscale_damage(a, [(125, 80, 200, 600)], mask)
        self.assertFalse(guarded[300, 203])
