"""在临时用户目录运行实际 Setup、修复、覆盖安装、卸载和换址重装。"""
import argparse
import configparser
from contextlib import contextmanager, ExitStack
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory, mkdtemp
import time
import winreg
import zipfile

from install_smoke import Sandbox, fingerprint
from package_release import sha256_of, source_version
from stage_product import OUT


def user_state():
    def values(key):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
                return [winreg.EnumValue(handle, i) for i in range(winreg.QueryInfoKey(handle)[1])]
        except FileNotFoundError:
            return None

    registration = Path(os.environ["LOCALAPPDATA"]) / "PHOSPHOR/bin"
    return (values("Environment"), values(r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PHOSPHOR.Desktop_is1"),
            fingerprint(registration))


def verify(root, expected):
    actual = fingerprint(root)
    for path, digest in expected.items():
        if actual.pop(path, None) != digest:
            raise RuntimeError(f"安装文件缺失或摘要不符 {path}")
    for path in actual:
        if not re.fullmatch(r"unins\d+\.(exe|dat|msg)", str(path)):
            raise RuntimeError(f"安装器引入未登记文件 {path}")


@contextmanager
def readonly(home):
    output = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"])
    sid = "*" + next(csv.reader(output.decode(errors="replace").splitlines()))[1]
    subprocess.check_call(["icacls", home, "/deny", sid + ":(OI)(CI)(WD,AD,WEA,WA)"], stdout=subprocess.DEVNULL)
    try:
        try:
            (home / "shell/write-probe").touch()
        except PermissionError:
            pass
        else:
            raise RuntimeError("未能模拟受保护的安装目录")
        yield
    finally:
        subprocess.check_call(["icacls", home, "/remove:d", sid], stdout=subprocess.DEVNULL)


def lifecycle(setup, stage, *, quick=False, prior=None, gui=True, android=False):
    expected = fingerprint(stage)
    before = user_state()
    OUT.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        base = Path(stack.enter_context(TemporaryDirectory(dir=OUT)))
        logs = Path(mkdtemp(dir=OUT, prefix="logs-"))
        print("Setup logs", logs, flush=True)
        box = Sandbox(base)
        home = base / "中文 安装"
        stable = box.data / "bin/phosphor-mcp.exe"
        box.data.mkdir()
        store = box.data / "test.ini"
        store.write_text("[Test]\nPath=C:\\my other;D:\\工具\n", encoding="utf-16")
        registration = box.data / "bin/install.ini"

        def value(file, section, key):
            ini = configparser.ConfigParser(interpolation=None)
            ini.read(file, encoding="utf-16")
            return ini[section][key]

        def execute(exe, name, *args, fail=False):
            log = logs / (name + ".log")
            process = subprocess.run([exe, "/PHOSTEST=1", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                                      f"/LOG={log}", *args], cwd=box.cwd, env=box.env, timeout=180)
            for _ in range(100):
                if not list(box.local.glob("is-*-uninstall.tmp")):
                    break
                time.sleep(0.1)
            if (process.returncode != 0) != fail:
                raise RuntimeError(f"{name} 返回 {process.returncode}，见 {log}")
            assert before == user_state(), "实际安装状态发生变化"
            print(name, "OK", flush=True)
            return process.returncode

        def install(exe, name, dest=None, old=False, retained=None):
            args = ["/LANG=zh", "/TASKS=desktop,addpath"]
            if dest:
                args.append(f"/DIR={dest}")
            execute(exe, name, *args)
            assert Path(value(registration, "PHOSPHOR", "Home")) == home
            assert Path(value(registration, "PHOSPHOR", "SDK")) == home / "sdk"
            assert value(store, "Test", "Path") == "C:\\my other;D:\\工具;" + str(home / "cli")
            assert (box.data / "desktop/PHOSPHOR Shell.lnk").is_file()
            assert (box.data / "menu/PHOSPHOR Editor.lnk").is_file()
            assert sha256_of(stable) == sha256_of(home / "cli/phosphor-mcp.exe")
            if not old:
                assert value(registration, "PHOSPHOR", "Version") == source_version()
                verify(home, expected | (retained or {}))

        def remove(name):
            execute(next(home.glob("unins*.exe")), name)
            assert value(store, "Test", "Path") == "C:\\my other;D:\\工具"
            assert not registration.exists() and not stable.exists()
            assert not list(box.data.rglob("*.lnk"))

        if prior:
            home = box.local / "Programs/PHOSPHOR"
            install(prior, "previous", old=True)
            old_version = value(registration, "PHOSPHOR", "Version")
            assert tuple(map(int, old_version.split("."))) < tuple(map(int, source_version().split(".")))
            print(f"Upgrade {old_version} -> {source_version()}", flush=True)
            (box.data / "shell/saves").mkdir(parents=True)
            (box.data / "shell/saves/upgrade.sav").write_bytes(b"keep")
            install(setup, "upgrade")
            assert (box.data / "shell/saves/upgrade.sav").read_bytes() == b"keep"
            remove("remove-upgrade")
            assert (box.data / "shell/saves/upgrade.sav").read_bytes() == b"keep"
            home = base / "中文 安装"
        # 最后一个入口故意无法复制，验证 Inno 撤回已解包文件，保留原有个人文件。
        rollback = base / "rollback"
        rollback.mkdir()
        (rollback / "personal.txt").write_bytes(b"keep")
        snapshot = fingerprint(rollback)
        stable.mkdir(parents=True)
        assert execute(setup, "rollback", "/DIR=" + str(rollback), fail=True) == 5
        assert fingerprint(rollback) == snapshot and not registration.exists()
        stable.rmdir()
        conflict = base / "existing"
        conflict.mkdir()
        (conflict / "README.md").write_bytes(b"personal")
        execute(setup, "reject-conflict", "/DIR=" + str(conflict), fail=True)
        assert (conflict / "README.md").read_bytes() == b"personal"
        install(setup, "fresh", home)

        execute(setup, "reject-parallel", "/DIR=" + str(base / "parallel"), fail=True)
        assert not (base / "parallel").exists()
        # 旧清单丢失或被修改时，不能把同名文件当成可以覆盖的安装资源。
        manifest = home / "MANIFEST.txt"
        original = manifest.read_bytes()
        assert value(registration, "PHOSPHOR", "ManifestHash") == sha256_of(manifest)
        collision = home / "README.md"
        readme = collision.read_bytes()
        collision.write_bytes(b"my notes")
        manifest.unlink()
        execute(setup, "reject-missing-manifest", fail=True)
        assert collision.read_bytes() == b"my notes" and not manifest.exists()
        manifest.write_bytes(original.replace(b"SHA-256", b"SHA-257"))
        execute(setup, "reject-changed-manifest", fail=True)
        assert collision.read_bytes() == b"my notes"
        manifest.write_bytes(original)
        collision.write_bytes(readme)
        (home / "sdk/devkit/phos.lua").unlink()
        cli = home / "cli/phosphor-cli.exe"
        bad = subprocess.run([cli, "doctor", "--json"], cwd=box.cwd, env=box.env, capture_output=True)
        assert bad.returncode == 2 and not json.loads(bad.stdout)["ok"]
        # 未在当前安装清单登记的同名旧文件不能因修复安装被清理。
        personal_file = home / "cli/phosphor_player.exe"
        personal_file.write_bytes(b"personal")
        install(setup, "repair", retained={personal_file.relative_to(home): sha256_of(personal_file)})
        assert personal_file.read_bytes() == b"personal"
        personal_file.unlink()
        if not quick:
            with readonly(home):
                spec = box.check(home, gui)
                assert Path(spec["command"]) == stable
                if android:
                    box.android(home)
        box.run(cli, "project", "--project", home, "new", "--id", "personal")
        personal = home / "personal"
        (personal / "note.txt").write_bytes(b"my document")
        (home / "shell/unmanaged.txt").write_bytes(b"not owned")
        for name in ("saves/file.sav", "theme/custom/item", "mods/new/example", "carts/extra/game.lua",
                     "screenshots/keep.png", "config.json", "recent.txt"):
            file = box.data / "shell" / name
            file.parent.mkdir(parents=True, exist_ok=True)
            if not file.exists():
                file.write_bytes(b"sample")
        keep = {p: digest for p, digest in fingerprint(home).items()
                if p.parts[0] == "personal" or p.name == "unmanaged.txt"}
        def user_files():
            return {p: digest for p, digest in fingerprint(box.data).items()
                    if p.parts[0] not in {"bin", "menu", "desktop", "test.ini"}}

        saved = user_files()
        execute(setup, "overwrite", "/TASKS=desktop,addpath")
        verify(home, expected | keep)
        assert user_files() == saved
        remove("uninstall")
        assert fingerprint(home) == keep and user_files() == saved
        if not quick:
            for path in (base / "standalone.exe", base / "signal/signal.exe"):
                if not path.exists():
                    with zipfile.ZipFile(base / "game.zip") as archive:
                        archive.extractall(base)
                report = base / (path.stem + ".json")
                box.run(path, "--headless", "--frames", "5", "--report", report)
                assert json.loads(report.read_bytes())["player_version"] == source_version()
        other = next((Path(d + ":/") for d in "DEH" if d + ":" != base.drive and Path(d + ":/").is_dir()), None)
        moved = Path(stack.enter_context(TemporaryDirectory(dir=other or OUT, prefix="phos-test-")))
        home = moved / "新 位置"
        install(setup, "relocate", home)
        assert user_files() == saved
        if not quick:
            box.mcp(spec)
            relocated = moved / "moved project"
            shutil.copytree(box.cwd / "signal", relocated)
            result = box.run(home / "cli/phosphor-cli.exe", "project", "--project", relocated, "test")
            assert json.loads(result)["ok"]
        remove("uninstall-moved")
        assert not fingerprint(home) and user_files() == saved
        print(f"Setup lifecycle OK {base.drive} -> {moved.drive}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", type=Path)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    lifecycle(args.setup.resolve(), args.stage.resolve(), quick=args.quick)
