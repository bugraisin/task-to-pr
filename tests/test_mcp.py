"""Integration smoke test over genuine MCP stdio, without external credentials."""

import sys
import tempfile
import unittest
from pathlib import Path

from demo import KEY, scenario

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:
    ClientSession = None


@unittest.skipUnless(ClientSession, "optional MCP SDK not installed")
class Stdio(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        with tempfile.TemporaryDirectory() as d, scenario(Path(d)) as (run, _):
            run.plan()
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "taskpr.mcp_server"],
                env={"TASKPR_CONFIG": str(Path(d) / "repos.local.json")},
            )
            async with (
                stdio_client(params) as (reader, writer),
                ClientSession(reader, writer) as cli,
            ):
                await cli.initialize()
                tools = await cli.list_tools()
                self.assertEqual(
                    {t.name for t in tools.tools},
                    {"repositories", "intake", "task_status", "pull_request"},
                )
                repos = await cli.call_tool("repositories", {})
                self.assertFalse(repos.isError)
                self.assertIn("viewer", repos.content[0].text)
                status = await cli.call_tool("task_status", {"key": KEY})
                self.assertIn("PLANNED", status.content[0].text)
                self.assertNotIn("approval", status.content[0].text)
                bad = await cli.call_tool("task_status", {"key": "../private"})
                self.assertTrue(bad.isError)
