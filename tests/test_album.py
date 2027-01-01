import io
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from PIL import Image, IptcImagePlugin
from photorestoration import album, archive, hybrid


class Album(unittest.TestCase):
    def test_dates(self):
        for text in (
            "January 1948",
            "1948",
            "Feb 29 1949",
            "03-04-1948",
            "circa Feb 1 1948",
        ):
            self.assertIsNone(album.describe("Sample - " + text + ".jpg")[1])
        for text in ("Feb 29 1948", "1948-02-29", "February 29, 1948 - 2"):
            self.assertEqual(
                str(album.describe("Sam - " + text + "-cloud.jpg")[1]), "1948-02-29"
            )
        self.assertIn("Taylor", album.describe("Ann (Annie) Taylor.jpg")[2])

    def test_retrofit(self):
        with tempfile.TemporaryDirectory() as d:
            title = "Zoë & Jo - Sept 3 1950"
            p = Path(d) / (title + "-cloud.jpg")
            data, _ = hybrid.encode(
                hybrid.np.zeros((64, 80, 3), dtype="uint8"), "cloud"
            )
            p.write_bytes(data)
            self.assertEqual(album.retrofit(p, "Colorized"), "planned")
            self.assertEqual(p.read_bytes(), data)
            album.retrofit(p, "Colorized", apply=True)
            after = p.read_bytes()
            self.assertEqual(after.replace(album.fields(p, "Colorized"), b"", 1), data)
            self.assertEqual(album.retrofit(p, "Colorized", apply=True), "unchanged")
            with self.assertRaises(ValueError):
                album.retrofit(p, "Other", apply=True)
            self.assertEqual(p.read_bytes(), after)
            with Image.open(p) as im:
                self.assertEqual(
                    im.getexif().get_ifd(34665)[36867], "1950:09:03 12:00:00"
                )
                self.assertEqual(
                    IptcImagePlugin.getiptcinfo(im)[2, 120].decode(), title
                )
                xml = ET.fromstring(im.info["xmp"])
                self.assertEqual(xml.find(".//{*}description//{*}li").text, title)
                self.assertNotIn(d.encode(), im.info["xmp"])
            self.assertEqual(list(p.parent.iterdir()), [p])

    def test_receipt(self):
        import types

        a = types.SimpleNamespace(
            source=Path("Test Family.jpg"),
            mode="faithful",
            no_album=False,
            no_provenance=False,
            stages={},
            colorize=False,
            tint=[],
            receipt=True,
            job="1" * 64,
            visual_reviewed=False,
        )
        data, _ = hybrid.encode(hybrid.np.zeros((64, 80, 3), dtype="uint8"), "cloud")
        result = archive.seal(album.embed(data, archive.metadata(a)))
        self.assertEqual(Image.open(io.BytesIO(result)).getexif()[270], "Test Family")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "out.jpg"
            p.write_bytes(result)
            self.assertEqual(archive.receipt(p), (a.job, False))
        a.no_album = True
        self.assertNotIn(b"Test Family", archive.metadata(a))
