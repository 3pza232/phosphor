"""共享 SDK。项目只保存源码、协作说明与可迁移的启动脚本。"""

import argparse
from functools import wraps
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from product_paths import BIN, INSTALLED, SDK, TEMPLATE
from project_scenario import compile_steps, evaluate

PROJECT_FILES = ("AGENTS.md", "dev/phos.py", "dev/test.json", "README.txt")
CREATE_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def call(args, cwd, *, timeout=60, allow_error=False, env=None):
    result = subprocess.run(
        args,
        cwd=cwd,
        capture_output=True,
        env=env,
        timeout=timeout,
        creationflags=CREATE_FLAGS,
        text=True,
        encoding="utf8",
        errors="replace",
    )
    if result.returncode and not (allow_error and result.stdout):
        raise RuntimeError((result.stderr or result.stdout or f"{args[0]} failed")[:3500])
    return result.stdout


def project_root(path):
    root = Path(path).resolve(strict=True)
    manifest = root / "manifest.lua"
    if not manifest.is_file() or manifest.is_symlink():
        raise ValueError("请选择包含 manifest.lua 的项目根目录")
    return root


def init_repository(stage, name):
    if INSTALLED:
        from dulwich.config import StackedConfig
        from dulwich.repo import Repo

        # 只暂存模板生成的文件，不读取外部仓库或执行系统 Git 钩子。
        files = [p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.is_file()
                 and p != stage / "dev/sdk.local"]
        config = StackedConfig([])
        with Repo.init(str(stage), config=config, default_branch=b"main") as repo:
            repo.hooks.clear()
            tree = repo.get_worktree()
            tree.stage(files, config=config)
            identity = b"PHOSPHOR <editor@phosphor.invalid>"
            tree.commit(message=("[cart] 初始化 " + name).encode(), committer=identity,
                        author=identity, no_verify=True, sign=False, config=config)
        return
    git = [
        "git",
        "-c",
        "core.hooksPath=NUL" if os.name == "nt" else "core.hooksPath=/dev/null",
        "-c",
        "commit.gpgSign=false",
    ]
    # 编辑器可能由另一个仓库的脚本启动，绝不沿用其工作树或暂存区。
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    call([*git, "init", "--quiet", "--template="], stage, env=env)
    call([*git, "add", "--", "."], stage, env=env)
    call(
        [
            *git,
            "-c",
            "user.name=PHOSPHOR",
            "-c",
            "user.email=editor@phosphor.invalid",
            "commit",
            "-q",
            "-m",
            "[cart] 初始化 " + name,
        ],
        stage,
        env=env,
    )


def create_project(parent, name):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", name) or getattr(
        os.path, "isreserved", lambda n: Path(n).is_reserved()
    )(name):
        raise ValueError("项目 ID 应以小写英文开头，最多 64 位，可含数字和连字符")
    parent = Path(parent).resolve(strict=True)
    target = parent / name
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"目标目录已存在，请换一个项目 ID    {target}")
    if not INSTALLED and not shutil.which("git"):
        raise RuntimeError("创建独立项目需要 Git")
    with tempfile.TemporaryDirectory(dir=parent, prefix=".phos-new-") as work:
        stage = Path(work) / name
        call(
            [BIN / "phosphor-cli.exe", "--new", "./" + name, "--id", name, "--json"],
            work,
        )
        dev = stage / "dev"
        dev.mkdir(exist_ok=True)
        for filename in PROJECT_FILES:
            shutil.copyfile(TEMPLATE / filename, stage / filename)
        if not INSTALLED:
            (dev / "sdk.local").write_text(str(SDK), encoding="utf8")
        (stage / ".gitignore").write_text("/dev/sdk.local\n/.phosphor/\n__pycache__/\n", encoding="utf8")
        init_repository(stage, name)
        if target.exists():
            raise FileExistsError(str(target))
        stage.rename(target)
    return target


def record(action):
    @wraps(action)
    def tracked(self, *args, **kwargs):
        result, artifact = "完成", ""
        try:
            response = action(self, *args, **kwargs)
            if action.__name__ == "scenario":
                artifact = Path(response["report"]).parent.name
                status = "通过" if response["ok"] else f"{response['failures']} 项失败"
                result = f"{status}    ·    {response['checks']} 项断言    ·    {response['frames']} 帧"
                if not response["checks"]:
                    result = f"已运行    ·    {response['frames']} 帧    ·    无断言"
            elif isinstance(response, dict) and response.get("ok") is False:
                result = "检查未通过"
            elif action.__name__ == "preview":
                artifact = Path(response["screenshot"]).parent.name
                keys = " → ".join(response["keys"]) or "无按键"
                result = f"{response['frames']} 帧    ·    {keys[:96]}"
            elif action.__name__ == "play":
                result = "已启动"
            return response
        except Exception:
            result = "失败"
            raise
        finally:
            log = self.root / ".phosphor/events.jsonl"
            try:
                if log.resolve() == log:
                    log.parent.mkdir(exist_ok=True)
                    if log.exists() and log.stat().st_size > 512 * 1024:
                        log.replace(log.with_suffix(".previous"))
                    with log.open("a", encoding="utf8") as stream:
                        stream.write(
                            json.dumps(
                                [
                                    time.strftime("%m-%d %H:%M:%S"),
                                    "SDK   " + action.__name__,
                                    result,
                                    artifact,
                                ]
                            )
                            + "\n"
                        )
            except (OSError, RuntimeError):
                pass

    return tracked


def required_version(root):
    pin = root / "dev/sdk.version"
    if not pin.exists():
        return None
    if pin.resolve() != pin or not pin.is_file() or pin.stat().st_size > 64:
        raise ValueError("无效的 dev/sdk.version")
    version = pin.read_text(encoding="utf-8-sig").strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("dev/sdk.version 需要三段版本号，例如 1.9.0")
    return version


class Project:
    """一次调用绑定一个项目，输出均放在隔离目录中。"""

    def __init__(self, root, runtime=BIN):
        self.root = project_root(root)
        self.cli = runtime / "phosphor-cli.exe"
        self.player = runtime / "phosphor_player.exe"
        self.api = ((runtime.parent / "sdk") if INSTALLED and runtime.name == "cli" else runtime) / "devkit/phos.lua"
        pin = required_version(self.root)
        self.version = call([self.cli, "--version"], self.root).strip().removeprefix("PHOSPHOR CLI ")
        if pin and self.version != pin:
            raise ValueError(
                f"此项目要求 SDK {pin}，当前为 {self.version}。请切换 PHOSPHOR_SDK 或 dev/sdk.local"
            )

    def output(self):
        out = self.root / ".phosphor"
        out.mkdir(exist_ok=True)
        if out.resolve() != out:
            raise ValueError("不允许重定向项目输出目录")
        return Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S-"), dir=out))

    @record
    def check(self):
        return json.loads(call([self.cli, "--check-cart", ".", "--json"], self.root, allow_error=True))

    @record
    def pack(self):
        out = self.output() / "game.phos"
        info = json.loads(
            call(
                [
                    self.cli,
                    "--pack",
                    ".",
                    "--out",
                    out.relative_to(self.root),
                    "--json",
                ],
                self.root,
            )
        )
        info["output"] = str(out)
        return info

    def offline_args(self, out, lang):
        work = out.relative_to(self.root)
        return [
            self.player,
            "--cart",
            ".",
            "--offline",
            "--headless",
            "--mute",
            "--lang",
            lang,
            "--cell",
            "8",
            "--save-dir",
            work / "saves",
            "--report",
            work / "state.json",
        ]

    @record
    def scenario(self, steps, seed=1, lang="zh"):
        if type(seed) is not int or not 0 <= seed <= 2147483647 or lang not in ("zh", "en"):
            raise ValueError("seed 范围为 0..2147483647，语言为 zh 或 en")
        args, captures = compile_steps(steps)
        out = self.output()
        call([*self.offline_args(out, lang), "--seed", str(seed), *args], self.root)
        report = out / "state.json"
        data = evaluate(json.loads(report.read_text(encoding="utf8")), steps, captures, report, self.root)
        data["sdk_version"] = self.version
        if INSTALLED:
            data["tools_version"] = json.loads((SDK.parent / "version.json").read_bytes())["version"]
        if data.get("player_version", self.version) != self.version:
            raise ValueError(f"Player {data['player_version']} 与 CLI {self.version} 不一致，请修复 SDK")
        report.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
        return data

    @record
    def preview(self, frames=60, keys=(), lang="zh"):
        if not 1 <= frames <= 3600 or len(keys) * 2 > frames or lang not in ("zh", "en"):
            raise ValueError("需要 1..3600 帧，每次按键占两帧，语言为 zh 或 en")
        out = self.output()
        args = self.offline_args(out, lang)
        args.extend(["--frames", str(frames), "--screenshot", out.relative_to(self.root) / "frame.png"])
        for key in keys:
            if not re.fullmatch("[a-z0-9_]{1,24}", key):
                raise ValueError("无效的键名")
            args.extend(["--key", key])
        call(args, self.root)
        return dict(
            json.loads((out / "state.json").read_text(encoding="utf8")),
            screenshot=str(out / "frame.png"),
            frames=frames,
            keys=list(keys),
        )

    @record
    def play(self):
        return subprocess.Popen(
            [
                self.player,
                "--cart",
                ".",
                "--offline",
                "--save-dir",
                self.output().relative_to(self.root) / "saves",
            ],
            cwd=self.root,
        )


def serve(project):
    try:
        from mcp.server.fastmcp import FastMCP, Image
    except ImportError as error:
        if INSTALLED:
            raise RuntimeError(f"MCP 运行依赖缺失，请重新运行 Setup 修复。{error}") from error
        raise RuntimeError(
            '请在共享 Python 环境安装 MCP SDK，运行 python -m pip install "mcp>=1.27,<2"'
        ) from error
    # 解析 FastMCP 的 lifespan 前向引用，再让 pydantic-settings 读取环境。
    from mcp.server.fastmcp.server import Settings
    Settings.model_rebuild()
    server = FastMCP("PHOSPHOR")

    @server.tool()
    def check_cart() -> dict:
        """静态校验当前卡带并返回带行号的错误与警告。"""
        return project.check()

    @server.tool()
    def preview_cart(frames: int = 60, keys: list[str] | None = None, lang: str = "zh"):
        """离线运行，依次按下并松开按键，返回观察状态和末帧图像。"""
        state = project.preview(frames, keys or [], lang)
        return [json.dumps(state, ensure_ascii=False), Image(path=state["screenshot"])]

    @server.tool()
    def test_cart(steps: list[dict], seed: int = 1, lang: str = "zh"):
        """同局分段验收。每步 frames 默认 1，keys 是该段持续按住的键，省略表示松开全部键。
        expect 是 phos.observe 的路径和值，如 {"score":1,"player.hp":3}。带断言的步骤和末步
        默认截图，可用 capture 覆盖。baseline 为 dev/golden 下的 PNG 名（不含扩展名），tolerance 和
        max_pixels 指定 RGB 通道容差和差异像素上限。max_p95_ms 可指定逻辑步耗时上限。
        最多 64 步、3600 帧、12 张截图。检查返回的 ok 和各步 errors。
        """
        trace = project.scenario(steps, seed, lang)
        images = []
        for row in trace["steps"]:
            if "screenshot" in row:
                frame = Path(row["screenshot"])
                images.append(Image(path=str(frame)))
                if row.get("visual", {}).get("changed", 0) > row.get("visual", {}).get("max_pixels", 0):
                    images.append(Image(path=str(frame.with_suffix(".diff.png"))))
        return [json.dumps(trace, ensure_ascii=False), *images]

    @server.tool()
    def pack_cart() -> dict:
        """打包当前项目到唯一的 .phosphor 子目录，不覆盖已有文件。"""
        return project.pack()

    @server.tool()
    def api_reference(query: str) -> str:
        """按关键词搜索共享 Lua 接口注解。"""
        lines = project.api.read_text(encoding="utf8").splitlines()
        hits = [i for i, line in enumerate(lines) if query.lower() in line.lower()][:12]
        return "\n\n".join("\n".join(lines[max(i - 4, 0) : i + 2]) for i in hits)[:9000]

    if not INSTALLED:
        return server.run(transport="stdio")

    # MCP 1.x 的临时 TextIOWrapper 会关闭底层管道。让冻结启动器仍能刷新原标准流。
    import sys
    out = sys.stdout
    try:
        with os.fdopen(os.dup(out.fileno()), "w", encoding="utf8") as stream:
            sys.stdout = stream
            server.run(transport="stdio")
    finally:
        sys.stdout = out


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument(
        "action", choices=("new", "check", "preview", "test", "play", "pack", "mcp", "info")
        + (("repair", "config", "export", "migrate") if INSTALLED else ())
    )
    parser.add_argument("--id")
    parser.add_argument("--plan", type=Path, default=Path("dev/test.json"), help="项目内的 JSON 验收计划")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--frames", type=int, default=60)
    parser.add_argument("--keys", nargs="*", default=[])
    parser.add_argument("--lang", choices=("zh", "en"), default="zh")
    if INSTALLED:
        from installed_tools import add_arguments, handle
        add_arguments(parser)
    args = parser.parse_args()
    if INSTALLED and handle(args):
        return
    if args.action != "test" and args.seed is not None:
        parser.error("--seed 仅用于 test")
    if args.action == "new":
        print(create_project(args.project, args.id or ""))
        return
    project = Project(args.project, getattr(args, "runtime", BIN))
    if args.action == "mcp":
        return serve(project)
    if args.action == "play":
        raise SystemExit(project.play().wait())
    if args.action == "info":
        print(project.api)
        return
    if args.action == "test":
        plan = (project.root / args.plan).resolve(strict=True)
        if (
            project.root not in plan.parents
            or plan.suffix.lower() != ".json"
            or plan.stat().st_size > 262144
        ):
            raise ValueError("验收计划应为项目内不超过 256 KiB 的 JSON 文件")
        steps = json.loads(plan.read_text(encoding="utf-8-sig"))
        result = project.scenario(steps, 1 if args.seed is None else args.seed, args.lang)
    elif args.action == "preview":
        result = project.preview(args.frames, args.keys, args.lang)
    elif args.action == "pack":
        result = project.pack()
    else:
        result = project.check()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result.get("ok", True):
        raise SystemExit(2)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        raise SystemExit(str(error)) from error
