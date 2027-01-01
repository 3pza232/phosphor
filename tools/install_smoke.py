"""从独立目录验收产品。测试进程只有 Windows 系统 PATH 和隔离用户目录。"""
import argparse
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import zipfile

from package_release import sha256_of, source_version
from project_smoke import client
from stage_product import OUT


def fingerprint(root):
    return {p.relative_to(root): sha256_of(p) for p in root.rglob("*") if p.is_file()}


class Sandbox:
    def __init__(self, base):
        self.base = base
        self.cwd = base / "调用 目录"
        self.local = base / "个人 数据"
        self.data = self.local / "PHOSPHOR"
        self.cwd.mkdir()
        (self.cwd / "theme").mkdir()
        (self.cwd / "devkit").mkdir()
        self.local.mkdir()
        (self.local / ".phosphor-test").touch()
        win = Path(os.environ["SystemRoot"])
        self.env = dict(PHOS_TEST_AUDIO="null", SystemRoot=str(win), WINDIR=str(win), PATH=str(win / "System32"),
                        COMSPEC=str(win / "System32/cmd.exe"), TEMP=str(self.local), TMP=str(self.local),
                        USERPROFILE=str(self.local), APPDATA=str(self.local), LOCALAPPDATA=str(self.local),
                        PHOSPHOR_SETUP_TEST="1")
        for tool in ("python", "git", "phosphor-cli"):
            assert not shutil.which(tool, path=self.env["PATH"])

    def run(self, *args, fail=False, **env):
        proc = subprocess.run(args, cwd=self.cwd, capture_output=True, timeout=100,
                              env=self.env | env, stdin=subprocess.DEVNULL)
        if fail:
            assert proc.returncode and not proc.stdout, (args, proc.stdout, proc.stderr)
            return proc.stderr.decode("utf8", "replace")
        if proc.returncode:
            raise RuntimeError(f"{args} exit {proc.returncode}\n{(proc.stderr or proc.stdout).decode('utf8','replace')}")
        if b"Traceback (most recent call last)" in proc.stderr:
            raise RuntimeError(proc.stderr.decode("utf8", "replace"))
        return proc.stdout.decode("utf8")

    def mcp(self, spec):
        project = Path(spec["args"][1])
        asyncio.run(asyncio.wait_for(client(project, dict(**spec, cwd=str(self.cwd), env=self.env)), 75))

    def android(self, home):
        jdk = Path(shutil.which("javac")).parent
        sdk = os.getenv("ANDROID_HOME") or os.environ["ANDROID_SDK_ROOT"]
        output = self.base / "debug.apk"
        self.run(home / "cli/phosphor-cli.exe", "project", "--project", self.cwd / "signal",
                 "export", "--target", "android", "--mode", "debug", "--out", output,
                 PATH=str(jdk) + ";" + self.env["PATH"], ANDROID_HOME=sdk, JAVA_HOME=str(jdk.parent))
        with zipfile.ZipFile(output) as apk:
            assert apk.testzip() is None
            for abi in ("arm64-v8a", "x86_64"):
                lib = f"{abi}/libphosphor-android.so"
                assert apk.read("lib/" + lib) == (home / "sdk/android" / lib).read_bytes()
            assert not any(name.endswith(".jks") for name in apk.namelist())
        assert (self.data / "android/debug.jks").is_file()
        print("Android debug APK OK", output.stat().st_size, flush=True)

    def check(self, home, gui=True, exports=True):
        before = fingerprint(home)
        cli = home / "cli/phosphor-cli.exe"
        shell = home / "shell/phosphor-shell.exe"
        version = source_version()
        report = json.loads(self.run(cli, "doctor", "--json"))
        revision = json.loads((home / "version.json").read_bytes())["revision"]
        assert report["revision"] == revision
        assert report["ok"] and report["version"] == version and Path(report["sdk"]) == home / "sdk"
        assert all(Path(item["path"]).is_relative_to(home) for item in report["checks"])
        assert not self.data.joinpath("shell/config.json").exists()
        print("doctor OK", flush=True)
        self.run(shell, "--check-api")
        self.run(shell, "--check-packs")
        self.run(shell, "--headless", "--frames", "8", "--cart", "carts/tidepost",
                 "--screenshot", self.cwd / "game.png")
        assert (self.cwd / "game.png").stat().st_size > 1024
        if gui:
            self.run(shell, "--frames", "5")
        project = self.cwd / "signal"
        foreign = self.cwd / "other.git"
        self.run(cli, "project", "new", "--id", "signal", GIT_DIR=str(foreign),
                 GIT_INDEX_FILE=str(foreign / "index"), GIT_WORK_TREE=str(self.cwd))
        assert not foreign.exists()
        assert subprocess.check_output(["git", "rev-list", "--count", "HEAD"], cwd=project).strip() == b"1"
        assert (project / ".git/HEAD").is_file() and not list(project.rglob("*.exe"))
        assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=project)
        self.run(shell, "--headless", "--frames", "3", "--root", home / "shell", "--cart", project,
                 "--config", self.cwd / "custom.json", "--recent", self.cwd / "recent.txt",
                 "--save-dir", self.cwd / "custom-saves", "--screenshot", self.cwd / "custom.png")
        assert (self.cwd / "custom.png").stat().st_size > 1024
        print("Shell + CLI new OK", flush=True)
        if gui:
            self.run(home / "editor/phosphor-editor.exe", "--new", "studio", "--project", self.cwd,
                     "--preview-out", self.cwd / "editor.png")
            assert (self.cwd / "studio/.git/HEAD").exists() and (self.data / "projects.sqlite").exists()
            assert (self.cwd / "editor.png").stat().st_size > 1024
            assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=self.cwd / "studio")
            self.run(home / "cli/phosphor-player.exe", "--cart", project, "--offline", "--mute", "--frames", "3")
            print("Editor + Player OK", flush=True)
        command = [cli, "project", "--project", project]
        env = json.loads(self.run(*command, "info", "--environment"))
        assert env["sdk_revision"] == env["tools_revision"] == revision
        assert Path(env["api"]) == home / "sdk/devkit/phos.lua"
        before_plan = fingerprint(project)
        plan = json.loads(self.run(*command, "test", "--dry-run"))
        assert plan["ok"] and plan["dry_run"] and plan["checks"] == 9 and fingerprint(project) == before_plan
        trace = json.loads(self.run(*command, "test"))
        assert trace["outcome"] == "passed" and trace["sdk_revision"] == revision
        assert trace["ok"] and trace["checks"] == 9 and trace["sdk_version"] == trace["player_version"] == trace["tools_version"] == version
        spec = json.loads(self.run(*command, "config"))["mcpServers"]["phosphor"]
        assert tomllib.loads(self.run(*command, "config", "--format", "codex"))["mcp_servers"]["phosphor"] == spec
        self.mcp(spec)
        if gui:
            # 两个服务同时连接，打包及活动记录分别写回绑定的项目。
            async def sessions():
                second = dict(spec, args=["--project", str(self.cwd / "studio")])
                await asyncio.gather(*(client(Path(s["args"][1]), dict(**s, cwd=str(self.cwd), env=self.env))
                                       for s in (spec, second)))
            asyncio.run(asyncio.wait_for(sessions(), 90))
            assert (self.cwd / "studio/.phosphor/events.jsonl").is_file()
        assert not self.run(spec["command"], *spec["args"])  # EOF 必须正常退出且不写 stdout
        args = [spec["command"], *spec["args"]]
        pin = project / "dev/sdk.version"
        pin.write_text("0.0.0")
        assert "0.0.0" in self.run(*args, fail=True)
        pin.write_text(version)
        for key in ("PHOSPHOR_SDK", "PHOSPHOR_SDKS"):
            assert key in self.run(*args, fail=True, **{key: str(self.cwd / "absent")})
        old = project / "dev/phos.py"
        original = old.read_bytes()
        old.write_bytes(b"# custom")
        (project / "dev/sdk.local").write_text("Z:/missing")
        assert "sdk.local" in self.run(*args, fail=True)
        self.run(*command, "repair")
        assert old.read_bytes() == b"# custom"
        self.run(*command, "repair", "--apply")
        assert old.read_bytes() == original and next(old.parent.glob("phos.py.*.bak")).read_bytes() == b"# custom"
        assert Path(self.run(*command, "info").strip()) == home / "sdk/devkit/phos.lua"
        old_zip = self.cwd / "old"
        (old_zip / "saves").mkdir(parents=True)
        (old_zip / "saves/sample.sav").write_bytes(b"old save")
        (old_zip / "config.json").write_bytes(b"{}")
        sample = old_zip / "carts/tidepost"
        shutil.copytree(home / "shell/carts/tidepost", sample)
        shutil.copytree(home / "shell/carts/life", old_zip / "carts/life")
        (sample / "main.lua").write_bytes(b"-- local edit")
        old_data = fingerprint(old_zip)
        snapshot = fingerprint(self.data)
        plan = self.run(cli, "project", "--project", old_zip, "migrate")
        assert "tidepost" in plan and "life" not in plan and fingerprint(self.data) == snapshot
        self.run(cli, "project", "--project", old_zip, "migrate", "--apply")
        assert fingerprint(old_zip) == old_data
        assert (self.data / "shell/saves/sample.sav").read_bytes() == b"old save"
        assert fingerprint(sample) == fingerprint(self.data / "shell/carts/tidepost")
        assert not (self.data / "shell/carts/life").exists()
        if exports:
            debug = self.base / "check-debug.exe"
            self.run(*command, "export", "--target", "exe", "--mode", "debug", "--resolution", "1280x720",
                     "--out", debug)
            report = self.base / "debug.json"
            self.run(debug, "--headless", "--frames", "2", "--report", report, "--save-dir", self.base / "saves")
            launch = json.loads(report.read_bytes())
            assert launch["cell"] == 16 and launch["build_mode"] == "debug"
            for target in ("wechat", "douyin"):
                self.run(*command, "export", "--target", target)
                dest = next((project / "build" / target).iterdir())
                assert (dest / "game.js").is_file() and (dest / "runtime/engine.wasm").is_file()
            for target, name in (("exe", "standalone.exe"), ("zip", "game.zip"), ("web", "offline.html"),
                                 ("google", "ad.zip"), ("applovin", "ad.html")):
                dest = self.base / name
                self.run(*command, "export", "--target", target, "--out", dest)
                if name.endswith("zip"):
                    with zipfile.ZipFile(dest) as archive:
                        assert archive.testzip() is None
                assert dest.stat().st_size > 10000
                print("export", name, dest.stat().st_size, flush=True)
        assert before == fingerprint(home), "安装目录出现运行时写入"
        return spec


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--android", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        box = Sandbox(Path(temp))
        home = box.base / "独立 安装"
        shutil.copytree(args.stage, home)
        box.check(home, not args.headless)
        if args.android:
            box.android(home)
        print("独立目录验证通过")
