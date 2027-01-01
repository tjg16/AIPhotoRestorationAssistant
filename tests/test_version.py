from pathlib import Path
import unittest, os
from photorestoration import __version__


class Versions(unittest.TestCase):
    def test_sync(self):
        root = Path(__file__).resolve().parents[1]
        for file in [
            "README.md",
            "CHANGELOG.md",
            "photorestoration/ai-photo-restoration-assistant/SKILL.md",
        ]:
            self.assertIn(__version__, (root / file).read_text(encoding="utf-8"))
        if os.environ.get("GITHUB_REF_TYPE") == "tag":
            self.assertEqual(os.environ["GITHUB_REF_NAME"], "v" + __version__)
