import sys, tempfile, unittest
from pathlib import Path
from PIL import Image
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class TestStdio(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        with tempfile.TemporaryDirectory() as tmp:
            Image.new("RGB", (60, 90), "gray").save(Path(tmp) / "photo.png")
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "photorestoration.server", "--root", tmp],
            )
            async with stdio_client(params) as (r, w):
                async with ClientSession(r, w) as client:
                    await client.initialize()
                    tools = await client.list_tools()
                    self.assertEqual(
                        {t.name for t in tools.tools},
                        {"restore_photo", "analyze_photo"},
                    )
                    response = await client.call_tool(
                        "restore_photo", {"photo": "photo.png", "mode": "archival"}
                    )
                    self.assertFalse(response.isError)
            self.assertEqual(len(list(Path(tmp).glob("*.jpg"))), 1)
