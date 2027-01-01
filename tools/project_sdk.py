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

from product_paths import BIN, INSTALLED, SDK, TEMPLATE, native_version, player_path
from project_scenario import PLAN_HELP, analyze_plan, compile_steps, evaluate, read_plan, summary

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
        (stage / ".gitignore").write_text("/dev/sdk.local\n/.phosphor/\n/build/\n*.jks\n*.keystore\n*.p12\n*.pfx\n__pycache__/\n", encoding="utf8")
        init_repository(stage, name)
        if target.exists():
            raise FileExistsError(str(target))
        stage.rename(target)
    return target


def player_token(pid):
    """旁观只认本次进程。Windows 退出后可能立即复用 PID。"""
    if os.name != "nt" or not 0 < pid <= 0xFFFFFFFF:
        return ""
    import ctypes as ct
    from ctypes import wintypes as w

    kernel = ct.WinDLL("kernel32")
    kernel.OpenProcess.restype = w.HANDLE
    # 启动器仍持有句柄时，已退出的进程也能查到创建时间。用同一句柄检查退出状态，不阻塞扫描。
    query_limited, synchronize, wait_timeout = 0x1000, 0x100000, 0x102
    process = w.HANDLE(kernel.OpenProcess(query_limited | synchronize, False, w.DWORD(pid)))
    if not process:
        return ""
    try:
        times = [w.FILETIME() for _ in range(4)]
        if not kernel.GetProcessTimes(process, *(ct.byref(t) for t in times)):
            return ""
        if kernel.WaitForSingleObject(process, 0) != wait_timeout:
            return ""
        created = times[0].dwHighDateTime << 32 | times[0].dwLowDateTime
        return f"player:{pid}:{created}"
    finally:
        kernel.CloseHandle(process)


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
                    result = f"仅回放    ·    0 项检查    ·    {response['frames']} 帧"
            elif isinstance(response, dict) and response.get("ok") is False:
                result = "检查未通过"
            elif action.__name__ == "preview":
                artifact = Path(response["screenshot"]).parent.name if response["screenshot"] else ""
                keys = " → ".join(response["keys"]) or "无按键"
                result = f"{response['frames']} 帧    ·    {keys[:96]}"
            elif action.__name__ == "play":
                artifact = player_token(response.pid)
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


def build_revision(binary):
    """仅标记安装清单所属的构建，不能由本机工具推断其他 Player 的提交。"""
    if binary.name != "cli":
        return None
    try:
        with (binary.parent / "version.json").open("rb") as stream:
            value = json.loads(stream.read(4096))["revision"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return value if isinstance(value, str) and re.fullmatch("[0-9a-f]{7,64}", value) else None


def preflight(steps, seed, lang):
    if type(seed) is not int or not 0 <= seed <= 2147483647 or lang not in ("zh", "en"):
        raise ValueError("seed 范围为 0..2147483647，语言为 zh 或 en")
    return dict(analyze_plan(steps)[0], seed=seed, lang=lang)


class Project:
    """一次调用绑定一个项目，输出均放在隔离目录中。"""

    def __init__(self, root, runtime=BIN):
        self.root = project_root(root)
        self.cli = runtime / "phosphor-cli.exe"
        self.player = player_path(runtime)
        self.api = ((runtime.parent / "sdk") if INSTALLED and runtime.name == "cli" else runtime) / "devkit/phos.lua"
        pin = required_version(self.root)
        self.version = call([self.cli, "--version"], self.root).strip().removeprefix("PHOSPHOR CLI ")
        if pin and self.version != pin:
            raise ValueError(
                f"此项目要求 SDK {pin}，当前为 {self.version}。请切换 PHOSPHOR_SDK 或 dev/sdk.local"
            )

    def environment(self, paths=False):
        info = dict(sdk_version=self.version, sdk_revision=build_revision(self.cli.parent),
                    tools_revision=build_revision(BIN), installed=INSTALLED)
        if paths:
            source = "portable"
            if INSTALLED:
                from installed_tools import selected
                source = selected(self.root)[1]
            info.update(api=str(self.api), cli=str(self.cli), player=str(self.player), source=source,
                        player_version=native_version(self.player) if os.name == "nt" else None)
        return info

    def output(self, folder=".phosphor"):
        out = self.root / folder
        if out.resolve() != out:
            raise ValueError("不允许重定向项目输出目录")
        out.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S-"), dir=out))

    @record
    def check(self):
        return json.loads(call([self.cli, "--check-cart", ".", "--json"], self.root, allow_error=True))

    @record
    def pack(self):
        out = self.output("build/phos") / "game.phos"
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
        data.update(self.environment(), lang=lang)
        if INSTALLED:
            data["tools_version"] = json.loads((SDK.parent / "version.json").read_bytes())["version"]
        if data.get("player_version", self.version) != self.version:
            raise ValueError(f"Player {data['player_version']} 与 CLI {self.version} 不一致，请修复 SDK")
        report.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
        return data

    @record
    def preview(self, frames=60, keys=(), lang="zh", *, image=True):
        if not 1 <= frames <= 3600 or len(keys) * 2 > frames or lang not in ("zh", "en"):
            raise ValueError("需要 1..3600 帧，每次按键占两帧，语言为 zh 或 en")
        out = self.output()
        args = self.offline_args(out, lang)
        args.extend(["--frames", str(frames)])
        if image:
            args.extend(["--screenshot", out.relative_to(self.root) / "frame.png"])
        for key in keys:
            if not re.fullmatch("[a-z0-9_]{1,24}", key):
                raise ValueError("无效的键名")
            args.extend(["--key", key])
        call(args, self.root)
        return dict(
            json.loads((out / "state.json").read_text(encoding="utf8")),
            screenshot=str(out / "frame.png") if image else None,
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument(
        "action", choices=("new", "check", "preview", "test", "play", "pack", "mcp", "info")
        + (("repair", "config", "export", "migrate") if INSTALLED else ())
    )
    parser.add_argument("--id")
    parser.add_argument("--query", action="append", help="info 查询 Lua 接口，可重复指定，最多 8 次")
    parser.add_argument("--environment", action="store_true", help="info 显示工具构建、SDK 和实际路径")
    parser.add_argument("--dry-run", action="store_true", help="test 仅预检计划，不启动 Player。" + PLAN_HELP)
    parser.add_argument("--require-checks", action="store_true", help="test 拒绝零检查计划")
    parser.add_argument("--plan", type=Path, default=Path("dev/test.json"), help="项目内的 JSON 验收计划")
    parser.add_argument("--brief", action="store_true", help="test 只输出摘要和前五处错误，完整报告仍保存在项目内")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--frames", type=int, default=60)
    parser.add_argument("--keys", nargs="*", default=[])
    parser.add_argument("--lang", choices=("zh", "en"), default="zh")
    if INSTALLED:
        from installed_tools import add_arguments, handle
        add_arguments(parser)
    args = parser.parse_args()
    if args.environment and (args.action != "info" or args.query):
        parser.error("--environment 只用于 info，不能与 --query 同时使用")
    if (args.dry_run or args.require_checks) and args.action != "test":
        parser.error("--dry-run 和 --require-checks 仅用于 test")
    if args.query and (args.action != "info" or not all(q.strip() for q in args.query)):
        parser.error("--query 只用于 info，查询内容不能为空")
    if args.brief and args.action != "test":
        parser.error("--brief 仅用于 test")
    if INSTALLED and handle(args):
        return
    if args.action != "test" and args.seed is not None:
        parser.error("--seed 仅用于 test")
    if args.action == "new":
        print(create_project(args.project, args.id or ""))
        return
    project = Project(args.project, getattr(args, "runtime", BIN))
    if args.action == "mcp":
        from project_mcp import serve

        return serve(project)
    if args.action == "play":
        raise SystemExit(project.play().wait())
    if args.action == "info":
        from project_api import references

        if args.environment:
            print(json.dumps(project.environment(paths=True), ensure_ascii=False, indent=2))
        else:
            print(project.api if not args.query else references(project.api, args.query))
        return
    if args.action == "test":
        steps = read_plan(project.root, args.plan)
        seed = 1 if args.seed is None else args.seed
        if args.dry_run or args.require_checks:
            plan = preflight(steps, seed, args.lang)
            if args.require_checks and not plan["checks"]:
                plan["errors"].append("仅回放，至少需要一项状态、画面或耗时检查")
                plan["ok"] = False
            if args.dry_run or not plan["ok"]:
                if args.brief:
                    plan.pop("timeline")
                print(json.dumps(plan, ensure_ascii=False, indent=None if args.brief else 2))
                raise SystemExit(0 if plan["ok"] else 2)
        result = project.scenario(steps, seed, args.lang)
    elif args.action == "preview":
        result = project.preview(args.frames, args.keys, args.lang)
    elif args.action == "pack":
        result = project.pack()
    else:
        result = project.check()
    if args.brief:
        print(json.dumps(summary(result), ensure_ascii=False, separators=(",", ":")))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result.get("ok", True):
        raise SystemExit(2)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        raise SystemExit(str(error)) from error
