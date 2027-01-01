"""在临时目录验证独立项目和 MCP 客户端，无需游戏机外壳。"""

import argparse
import asyncio
import json
import os
import shutil
from unittest.mock import patch
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from project_sdk import BIN, create_project
from project_scenario import compare, compile_steps


async def client(project, server=None):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(**(server or {
        "command": sys.executable, "args": [str(project / "dev/phos.py"), "mcp"]
    }))
    async with (
        stdio_client(params) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        tools = (await session.list_tools()).tools
        names = {tool.name for tool in tools}
        # 比对真实的协议发现结果，防止文档和实际交付的 Python / 冻结服务各自演进。
        docs = (Path(__file__).resolve().parents[1] / "docs/devkit.md").read_text(encoding="utf8")
        table = docs.split("| MCP 工具 | 参数 | 结果 |", 1)[1].split("\n\n", 1)[0]
        documented = {}
        for line in table.strip().splitlines()[1:]:
            _, name, params, *_ = line.split("|")
            documented[name.strip(" `")] = set() if params.strip() == "无" else set(params.strip().split(", "))
        assert documented == {t.name: set(t.inputSchema["properties"]) for t in tools}, documented
        assert names == {"check_cart", "preview_cart", "api_reference", "pack_cart", "test_cart"}
        for name, opts in (
            ("check_cart", {}),
            ("api_reference", {"query": "gfx.canvas"}),
            ("api_reference", {"query": "Canvas:blit"}),
            ("preview_cart", {"frames": 40, "keys": ["right"]}),
            (
                "test_cart",
                {
                    "steps": [
                        {"keys": ["right", "a"], "expect": {"score": 1}},
                        {"frames": 2, "expect": {"score": 99}},
                    ]
                },
            ),
            ("pack_cart", {}),
        ):
            result = await session.call_tool(name, opts)
            assert not result.isError, result.content[0].text
            if name == "preview_cart":
                assert result.content[1].type == "image" and result.content[1].mimeType == "image/png"
                assert json.loads(result.content[0].text)["debug"]["pos"] == 5
            elif name == "test_cart":
                trace = json.loads(result.content[0].text)
                assert not trace["ok"] and trace["failures"] == 1
                assert trace["steps"][1]["errors"] == [{"path": "score", "expected": 99, "actual": 1}]
                assert [part.type for part in result.content] == ["text", "image", "image"]
            elif name == "api_reference":
                text = result.content[0].text
                if opts["query"] == "gfx.canvas":
                    assert "---@param width integer" in text and "function phos.gfx.canvas(" in text
                    assert "phos.gfx.png" not in text
                else:
                    assert "---@field blit fun(self: phos.Canvas" in text and "---@field sprite" not in text
        # 保留旧的完整协议。摘要只改变回传量，画面、断言与本地报告仍可追查。
        async def brief(name, options):
            response = await session.call_tool(name, options)
            assert not response.isError and len(response.content) == 1, response.content[0].text
            return json.loads(response.content[0].text)

        state = await brief("preview_cart", {"image": False, "frames": 40, "keys": ["right"]})
        assert state["screenshot"] is None and state["debug"]["pos"] == 5
        batch = await session.call_tool("api_reference", {"query": ["layers", "Canvas:present"]})
        assert not batch.isError and "phos.layer.create" in batch.content[0].text
        assert "---@field present" in batch.content[0].text
        preflight = await brief("test_cart", {"dry_run": True})
        assert preflight["dry_run"] and preflight["captures"] == 3
        replay = await brief("test_cart", {"brief": True, "steps": [{"capture": False}]})
        assert replay["outcome"] == "replay_only" and not replay["checks"]
        result = await brief("test_cart", {"brief": True})
        report = Path(result["report"])
        full = json.loads(report.read_bytes())
        assert result["ok"] and result["checks"] == 9 and not result["errors"]
        assert "steps" not in result and Path(full["steps"][0]["screenshot"]).is_file()
        complete = await session.call_tool("test_cart", {})
        assert not complete.isError and len(complete.content) == 4
        assert json.loads(complete.content[0].text)["checks"] == result["checks"]
        size = len(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode())
        print("MCP test text bytes (full / brief)", len(complete.content[0].text.encode()), size)
        failed = await brief("test_cart", {"brief": True, "steps": [{"expect": {"score": 99}}] * 7})
        assert not failed["ok"] and failed["failures"] == 7 and len(failed["errors"]) == 5
        assert failed["errors"][0] == dict(step=1, frame=1, path="score", expected=99, actual=0)
        assert len(json.loads(Path(failed["report"]).read_bytes())["steps"]) == 7
        print("MCP stdio / initialize / list / all tools OK")


def visual(project, trace):
    from PIL import Image
    from project_sdk import Project

    golden = project / "dev/golden"
    golden.mkdir()
    original = Path(trace["steps"][0]["screenshot"])
    with Image.open(original) as im:
        altered = im.convert("RGB")
    pixel = altered.getpixel((11, 18))
    altered.putpixel((11, 18), (pixel[0] ^ 8, *pixel[1:]))
    base = golden / "signal.png"
    altered.save(base)
    saved = base.read_bytes()
    step = {"keys": ["right", "a"], "baseline": "signal", "max_p95_ms": 60000}
    runner = Project(project)
    report = runner.scenario([step], 7)
    assert not report["ok"] and report["checks"] == 2 and report["failures"] == 1
    first = report["steps"][0]
    assert first["visual"]["changed"] == 1 and first["visual"]["bbox"] == [11, 18, 12, 19]
    with Image.open(Path(first["screenshot"]).with_suffix(".diff.png")) as diff:
        assert diff.getpixel((11, 18)) == (255, 92, 67)
    assert runner.scenario([dict(step, tolerance=8)], 7)["ok"]
    assert runner.scenario([dict(step, max_pixels=1)], 7)["ok"]
    assert base.read_bytes() == saved
    base.unlink()
    from project_scenario import checks_for

    checks, errors = checks_for(dict(debug={}, expect={}, step_ms=dict(p95=5), max_p95_ms=4))
    assert checks == 1 and errors[0]["actual"] == 5


def check_doctor(root):
    """工作目录里有完整的 SDK，也不能掩盖另一份 CLI 缺少资源。"""
    cli = root / "phosphor-cli.exe"
    shutil.copyfile(BIN / cli.name, cli)
    (root / "devkit/template").mkdir(parents=True)
    (root / "devkit/template/main.lua").touch()
    (root / "devkit/phos.lua").mkdir()
    result = subprocess.run([cli, "doctor", "--json"], cwd=BIN, capture_output=True, timeout=10)
    report = json.loads(result.stdout)
    assert result.returncode == 2 and not report["ok"]
    assert Path(report["root"]) == root
    statuses = {item["id"]: item["status"] for item in report["checks"]}
    assert statuses["player"] == "missing" and statuses["main"] == "empty"
    assert statuses["api"] == "not_file"
    assert all(Path(item["path"]).is_relative_to(root) for item in report["checks"])
    target = root / "unwanted"
    invalid = subprocess.run([cli, "doctor", "--new", target], cwd=root, capture_output=True, timeout=10)
    assert invalid.returncode == 2 and not target.exists()


def plan_limits():
    from project_scenario import analyze_plan

    valid = [{"frames": 3537, "keys": list("abcdefgh"), "expect": {str(i): i for i in range(32)}}]
    valid += [{"capture": i < 11} for i in range(63)]
    plan, args = analyze_plan(valid)
    assert plan["ok"] and plan["frames"] == 3600 and plan["captures"] == 12
    assert args == compile_steps(valid)[0] and plan["checks"] == 32
    over, _ = analyze_plan([*valid, {"capture": True}])
    assert len(over["errors"]) == 3 and over["screenshots"][-1]["step"] == 65
    for entry in ({"keys": list("abcdefghi")}, {"expect": {str(i): i for i in range(33)}}):
        assert not analyze_plan([entry])[0]["ok"]
    assert analyze_plan([{"frames": 2}])[0]["replay_only"]
    assert analyze_plan([{"expect": {"x": 1}}])[0]["captures"] == 1
    steps = [{"keys": ["a"]}, {"keys": ["a"], "frames": 3}, {}]
    timeline = analyze_plan(steps)[0]["timeline"]
    assert timeline[0]["pressed"] == timeline[1]["held"] == timeline[2]["released"] == ["a"]
    assert timeline[1]["end"] == 4 and not timeline[1]["pressed"]


def test(mcp):
    plan_limits()
    for bad in (
        [],
        [{"keys": "a"}],
        [{"frames": True}],
        [{"keys": ["a", "a"]}],
        [{"frames": 3601}],
        [{"capture": True}] * 13,
        [{"frame": 1}],
        [{"baseline": "../escape"}],
        [{"baseline": "good", "capture": False}],
        [{"max_p95_ms": -1}],
        [{"tolerance": 20}],
        [{"expect": {"score": []}}],
    ):
        try:
            compile_steps(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)
    assert not compare({"list": [{"hp": 3}]}, {"list.0.hp": 3})
    assert len(compare({"checked": True}, {"checked": 1, "absent": None})) == 2
    base = BIN / "tests-out/editor"
    base.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=base, prefix="独立 项目-") as parent:
        check_doctor(Path(parent))
        from installed_tools import resolve_sdk
        from product_paths import player_path

        legacy = Path(parent) / "legacy" / "build"
        (legacy / "devkit").mkdir(parents=True)
        for file in ("phosphor-cli.exe", "phosphor_player.exe", "devkit/phos.lua"):
            (legacy / file).touch()
        with patch("installed_tools.selected", return_value=(legacy.parent, "PHOSPHOR_SDK")):
            assert player_path(resolve_sdk(Path(parent))) == legacy / "phosphor_player.exe"
            (legacy / "phosphor-player.exe").touch()
            assert player_path(resolve_sdk(Path(parent))) == legacy / "phosphor-player.exe"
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

        def query(name):
            return subprocess.check_output(
                [sys.executable, "dev/phos.py", "info", "--query", name], cwd=project,
                env=dict(os.environ, PYTHONIOENCODING="utf-8"), encoding="utf8"
            )

        signature = query("phos.screen.print()")
        assert "---@param x integer" in signature and "---@param scale" in signature
        assert signature.count("function ") == 1 and "phos.screen.fill" not in signature
        assert "phos.gfx.particles" in query("粒子")
        assert "phos.screen.print" in query("screen").splitlines()
        assert "没有匹配" in query("phos.unknown_test_method")
        assert "phos.layer.create" in query("layers") and "players" not in query("layers")
        assert "phos.gfx.canvas" in query("gfx.canavs")
        assert "phos.Canvas.present" in query("画布")
        before = set(project.rglob("*"))
        preview = launch("test", "--dry-run")
        assert preview["ok"] and preview["captures"] == 3 and preview["checks"] == 9
        assert set(project.rglob("*")) == before
        assert launch("info", "--environment")["api"].endswith("phos.lua")
        pin = project / "dev/sdk.version"
        pin.write_text("0.0.0", encoding="utf8")
        from project_sdk import Project

        try:
            Project(project)
        except ValueError as error:
            assert "0.0.0" in str(error)
        else:
            raise AssertionError("未拦截 SDK 不匹配")
        pin.unlink()
        state = launch("preview", "--frames", "40", "--keys", "right")
        assert Path(state["screenshot"]).stat().st_size > 1024 and state["debug"]["pos"] == 5
        trace = launch("test", "--seed", "7")
        assert trace["ok"] and trace["checks"] == 9 and trace["seed"] == 7
        assert trace["frames"] == 41 and trace["failures"] == 0
        assert trace["steps"][2]["debug"]["remaining"] == trace["steps"][3]["debug"]["remaining"]
        assert trace == json.loads(Path(trace["report"]).read_text(encoding="utf8"))
        replay = launch("test", "--seed", "7")
        for a, b in zip(trace["steps"], replay["steps"]):
            assert a["debug"] == b["debug"]
            if "screenshot" in a:
                assert Path(a["screenshot"]).read_bytes() == Path(b["screenshot"]).read_bytes()
        visual(project, trace)
        failure = project / ".phosphor/failure.json"
        failure.write_text('[{"expect":{"score":false, "missing":null}}]', encoding="utf8")
        result = subprocess.run(
            [sys.executable, "dev/phos.py", "test", "--plan", ".phosphor/failure.json"],
            cwd=project,
            capture_output=True,
        )
        assert result.returncode == 2 and json.loads(result.stdout)["failures"] == 2
        brief = launch("test", "--brief", "--seed", "7")
        assert brief["ok"] and brief["seed"] == 7 and "steps" not in brief
        assert json.loads(Path(brief["report"]).read_bytes())["checks"] == 9
        failed = subprocess.run([sys.executable, "dev/phos.py", "test", "--brief", "--plan",
                                 ".phosphor/failure.json"], cwd=project, capture_output=True)
        assert failed.returncode == 2 and json.loads(failed.stdout)["failures"] == 2
        generated = project / "build/wechat/demo/runtime"
        generated.mkdir(parents=True)
        (generated / "engine.js").write_text("not a game resource")
        private = ["test.JKS", "local.keystore", "cert.P12", "windows.pfx"]
        for name in private:
            (project / name).write_bytes(b"private")
        packed = Path(launch("pack")["output"])
        assert packed.parent.parent == project / "build/phos"
        with ZipFile(packed) as archive:
            assert "main.lua" in archive.namelist() and not set(private).intersection(archive.namelist())
            assert not any(n.startswith((".", "dev/", "build/", "AGENTS.md")) for n in archive.namelist())
        if mcp:
            asyncio.run(client(project))
        assert subprocess.check_output(["git", "status", "--porcelain"], cwd=project) == b""
        assert not list(project.rglob("*.exe"))
        print("Project / Git / input / screenshot / pack OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mcp", action="store_true")
    test(parser.parse_args().mcp)
