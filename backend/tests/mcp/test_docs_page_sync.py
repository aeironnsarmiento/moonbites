import asyncio
import re
from pathlib import Path

import pytest

mcp_server = pytest.importorskip("backend.moonbites_mcp.server")

DOCS_TOOLS_FILE = (
    Path(__file__).resolve().parents[3] / "src" / "pages" / "McpPage" / "mcpTools.ts"
)


def test_docs_page_lists_exactly_the_registered_tools():
    registered = {tool.name for tool in asyncio.run(mcp_server.mcp.list_tools())}
    documented = set(re.findall(r'name: "(\w+)"', DOCS_TOOLS_FILE.read_text()))

    assert documented == registered
