"""在临时目录验证独立项目和 MCP 客户端，无需游戏机外壳。"""

import argparse
import asyncio
import json
import os
from unittest.mock import patch
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from project_sdk import BIN, create_project


async def client(project):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=sys.executable, args=[str(project / "dev/phos.py"), "mcp"])
    async with (
        stdio_client(params) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        names = {tool.name for tool in (await session.list_tools()).tools}
        assert names == {"check_cart", "preview_cart", "api_reference", "pack_cart"}
        for name, opts in (
            ("check_cart", {}),
            ("api_reference", {"query": "gfx.canvas"}),
            ("preview_cart", {"frames": 40, "keys": ["right"]}),
            ("pack_cart", {}),
        ):
            result = await session.call_tool(name, opts)
            assert not result.isError, result.content[0].text
            if name == "preview_cart":
                assert result.content[1].type == "image" and result.content[1].mimeType == "image/png"
                assert json.loads(result.content[0].text)["debug"]["pos"] == 5
            elif name == "api_reference":
                assert "gfx.canvas" in result.content[0].text
        print("MCP stdio / initialize / list / all tools OK")


def test(mcp):
    base = BIN / "tests-out/editor"
    base.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=base, prefix="独立 项目-") as parent:
        foreign = Path(parent) / "unrelated"
        with patch(
            "project_sdk.os.environ",
            dict(os.environ, GIT_DIR=str(foreign), GIT_INDEX_FILE=str(foreign / "index")),
        ):
            project = create_project(parent, "signal")
        assert not foreign.exists() and (project / ".git/HEAD").is_file()

        def launch(*args):
            return json.loads(subprocess.check_output([sys.executable, "dev/phos.py", *args], cwd=project))

        assert launch("check")["ok"]
        state = launch("preview", "--frames", "40", "--keys", "right")
        assert Path(state["screenshot"]).stat().st_size > 1024 and state["debug"]["pos"] == 5
        with ZipFile(launch("pack")["output"]) as archive:
            assert "main.lua" in archive.namelist()
            assert not any(n.startswith((".", "dev/", "AGENTS.md")) for n in archive.namelist())
        if mcp:
            asyncio.run(client(project))
        assert subprocess.check_output(["git", "status", "--porcelain"], cwd=project) == b""
        assert not list(project.rglob("*.exe"))
        print("Project / Git / input / screenshot / pack OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mcp", action="store_true")
    test(parser.parse_args().mcp)
