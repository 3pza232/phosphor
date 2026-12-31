"""从白名单构建全新的 Windows 安装树。开发目录与安装目录不共享可写文件。"""
import argparse
from importlib import metadata
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from check_docs import check_links
from export_game import notices
from package_release import REPO, PackageError, built_version, collect, manifest_text, sha256_of, source_version
from project_sdk import PROJECT_FILES
from product_paths import native_version

BUILD = REPO / "build"
OUT = BUILD / "tests-out/setup"


def freeze(work):
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--onedir", "--noupx",
        "--name", "phosphor-tools", "--icon", REPO / "tools/art/phosphor-editor.ico",
        "--add-data", f"{REPO / 'tools/art/phosphor-editor.ico'};art",
        "--copy-metadata", "mcp", "--collect-submodules", "fontTools.ttLib.tables",
        "--specpath", work, "--workpath", work, "--distpath", work / "bin",
        "--exclude-module", "numpy", "--exclude-module", "matplotlib",
        REPO / "tools/product_entry.py",
    ], cwd=REPO, check=True)
    return work / "bin/phosphor-tools"


def python_notices():
    yield (Path(sys.base_prefix) / "LICENSE.txt").read_text(encoding="utf8")
    for dist in sorted(metadata.distributions(), key=lambda d: d.name):
        yield f"{dist.name} {dist.version}"
        for f in dist.files or ():
            if ".dist-info/" in str(f) and f.name.lower().startswith(("license", "copying", "notice")):
                yield dist.locate_file(f).read_text(encoding="utf8", errors="replace")


def assemble(root, runtime):
    version = source_version()
    if built_version(BUILD / "phosphor-shell.exe") != version:
        raise PackageError("Shell 版本不匹配，请重新构建")
    for exe in ("phosphor-shell", "phosphor-cli", "phosphor-player", "phosphor-player-debug", "phosphor-mcp", "editor-entry"):
        if native_version(BUILD / (exe + ".exe")) != version:
            raise PackageError(f"{exe} 文件版本不匹配，请重新构建")
    items = []
    seen = set()
    root.mkdir()

    def add(src, name):
        dst = root / name
        if (name.casefold() in seen or not src.is_file() or src.resolve() != src
                or src.suffix.lower() in {".jks", ".keystore", ".pfx", ".key", ".p12", ".sav", ".sqlite"}):
            raise PackageError(f"文件缺失、重复、重定向或私有文件：{src}")
        seen.add(name.casefold())
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        if sha256_of(dst) != sha256_of(src):
            raise PackageError(f"副本校验失败：{name}")
        items.append((dst, name))

    def write(name, text):
        dst = root / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("x", encoding="utf8", newline="\n") as stream:
            stream.write(text)
        items.append((dst, name))

    tracked = set(subprocess.check_output(
        ["git", "ls-files", "-z", "package", "docs"], cwd=REPO).decode().split("\0"))
    for src, name in collect(BUILD):
        top = name.split("/")[0]
        if top in ("carts", "theme", "mods", "devkit", "docs") and name != "devkit/phos.py":
            original = name if top == "docs" else "package/" + name
            if original not in tracked:
                raise PackageError(f"未登记的发行资源：{original}")
        if top in ("carts", "theme", "mods", "phosphor-shell.exe"):
            name = "shell/" + name
        elif top == "devkit":
            name = "sdk/" + name
        elif name.lower().endswith(".dll"):
            raise PackageError(f"静态构建不应依赖未知 DLL：{src}")
        add(src, name)
    for exe in ("phosphor-cli.exe", "phosphor-player.exe", "phosphor-player-debug.exe", "phosphor-mcp.exe"):
        add(BUILD / exe, "cli/" + exe)
    add(BUILD / "editor-entry.exe", "editor/phosphor-editor.exe")
    for rel in PROJECT_FILES:
        add(REPO / "tools/project" / rel, "sdk/project/" + rel)
    for src in sorted(runtime.rglob("*")):
        if src.is_file():
            add(src, "sdk/runtime/" + src.relative_to(runtime).as_posix())
    add(REPO / "extern/source-han-sans/LICENSE.txt", "licenses/OFL.txt")
    add(REPO / "extern/imgui/LICENSE.txt", "licenses/imgui.txt")
    write("licenses/runtime.txt", notices())
    write("licenses/python.txt", "\n\n".join(python_notices()))
    for ext in ("js", "wasm"):
        for name in ("phosphor-web", "phosphor-mini"):
            add(BUILD / f"web/{name}.{ext}", f"sdk/web/{name}.{ext}")
    add(REPO / "tools/mini_host.js", "sdk/web/mini_host.js")
    add(REPO / "tools/web_player.html", "sdk/web/web_player.html")
    add(REPO / "src/android/GameActivity.java", "sdk/android/GameActivity.java")
    for abi in ("arm64-v8a", "x86_64"):
        src = BUILD / "android" / abi
        strip = re.search(r"^CMAKE_STRIP:FILEPATH=(.+)$", (src / "CMakeCache.txt").read_text(), re.M)
        if not strip:
            raise PackageError(f"请重新构建 Android {abi}")
        rel = f"sdk/android/{abi}/libphosphor-android.so"
        (root / rel).parent.mkdir()
        subprocess.run([strip[1], "--strip-unneeded", "-o", root / rel, src / "libphosphor-android.so"], check=True)
        items.append((root / rel, rel))

    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    report = json.loads(subprocess.check_output([BUILD / "phosphor-cli.exe", "doctor", "--json"],
                                                cwd=OUT))
    if report["version"] != version or not report["ok"]:
        raise PackageError("安装版 CLI 或资源不匹配")
    write("version.json", json.dumps(dict(version=version, phos_api=report["phos_api"], revision=revision),
                                     indent=2))
    subprocess.check_call([root / "cli/phosphor-cli.exe", "doctor"], cwd=OUT, stdout=subprocess.DEVNULL)
    errors = check_links({name: path for path, name in items})
    if errors:
        raise PackageError("安装文档链接失效\n" + "\n".join(errors))
    if not any(name.startswith("shell/carts/") and name.endswith("/manifest.lua") for _, name in items):
        raise PackageError("缺少出厂卡带")
    manifest, total = manifest_text(version, sorted(items, key=lambda item: item[1]))
    (root / "MANIFEST.txt").write_text(manifest, encoding="utf-8-sig")
    print(f"{len(items)} files, {total / 1048576:.1f} MiB, {root}", flush=True)


def stage(runtime=None, parent=None):
    OUT.mkdir(parents=True, exist_ok=True)
    root = (parent or Path(tempfile.mkdtemp(dir=OUT, prefix="stage-"))) / "PHOSPHOR"
    with tempfile.TemporaryDirectory(dir=OUT) as work:
        assemble(root, runtime or freeze(Path(work)))
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, help="仅供开发复测，正式打包始终重新冻结")
    runtime = parser.parse_args().runtime
    stage(runtime.resolve() if runtime else None)
