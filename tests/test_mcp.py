from pathlib import Path
import tempfile, unittest
from PIL import Image
from photorestoration.server import create


class TestMCP(unittest.IsolatedAsyncioTestCase):
    async def test_sandbox(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "allowed"
            root.mkdir()
            for d in (root, root.parent):
                Image.new("RGB", (120, 120)).save(d / "input.png")
            server = create(root)
            question = await server.call_tool("restore_photo", {"photo": "input.png"})
            self.assertIn("Yes/No", str(question))
            levels = await server.call_tool(
                "restore_photo", {"photo": "input.png", "colorize": True}
            )
            for name in ("Vivid", "Natural", "Rich", "Maximum", "recommended"):
                self.assertIn(name, str(levels))
            self.assertFalse(list(root.glob("*.jpg")))
            with self.assertRaisesRegex(Exception, "inside"):
                await server.call_tool(
                    "restore_photo", {"photo": "../input.png", "mode": "archival"}
                )
            await server.call_tool(
                "restore_photo", {"photo": "input.png", "mode": "archival"}
            )
            self.assertEqual(len(list(root.glob("*.jpg"))), 1)
            with self.assertRaisesRegex(Exception, "protected"):
                await server.call_tool(
                    "restore_photo", {"photo": "input.png", "mode": "archival"}
                )
