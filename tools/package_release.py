#!/usr/bin/env python3
"""构建、实装并验证 Windows Setup。便携 SDK 复用本模块的清单和 ZIP 校验。"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from check_docs import check_links

HERE = Path(__file__).resolve().parent
REPO = HERE.parent

#: 收集白名单：根文件 + 内容树 + 仓库根的法律/说明文件
ROOT_FILES = ("phosphor-shell.exe",)
REPO_FILES = ("LICENSE", "CHANGELOG.md")
CONTENT_DIRS = ("carts", "theme", "devkit", "mods", "docs")
DLL_GLOB = "*.dll"
CART_PRIVATE = {"dev", ".git", ".gitignore", ".gitattributes", ".phosphor", ".mcp.json",
                ".vscode", ".idea", "__pycache__", "AGENTS.md"}

#: 明确不进包的东西（白名单天然排除；写完 zip 后再核对一遍，防止收集逻辑被改坏）
EXCLUDED = ("tests/", "saves/", "config.json", "recent.txt")

VERSION_RE = re.compile(r'kVersion\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"')
EXE_VERSION_RE = re.compile(r"PHOSPHOR\s+([0-9]+\.[0-9]+\.[0-9]+)")


class PackageError(Exception):
    """打包前置条件或校验失败（消息直接给用户看）。"""


def human_size(size: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def display(path: Path) -> str:
    try:
        return path.relative_to(REPO).as_posix()
    except ValueError:
        return str(path)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_version() -> str:
    """版本号唯一来源：src/core/version.hpp 的 kVersion。"""
    header = REPO / "src" / "core" / "version.hpp"
    match = VERSION_RE.search(header.read_text(encoding="utf-8", errors="replace"))
    if match is None:
        raise PackageError(f"在 {display(header)} 里找不到 kVersion")
    return match.group(1)


def built_version(exe: Path) -> str:
    """跑一次 --version：既取构建产物版本，也证明这个 exe 在本机可执行。"""
    with tempfile.TemporaryDirectory() as temp:
        try:
            proc = subprocess.run([str(exe), "--version"], cwd=temp, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=60,
                                  check=False)
        except (OSError, subprocess.TimeoutExpired) as err:
            raise PackageError(f"无法执行 {display(exe)}：{err}") from err
    match = EXE_VERSION_RE.search(proc.stdout)
    if proc.returncode != 0 or match is None:
        detail = (proc.stderr or proc.stdout).strip().splitlines()
        raise PackageError(f"{exe.name} --version 不可用（exit {proc.returncode}）："
                           f"{detail[0] if detail else '无输出'}")
    return match.group(1)


def collect(build: Path) -> list[tuple[Path, str]]:
    """返回 (源文件, zip 内相对路径)，按包内路径排序。"""
    items: list[tuple[Path, str]] = []
    for name in ROOT_FILES:
        source = build / name
        if not source.is_file():
            raise PackageError(f"构建目录缺少 {name}：{display(build)}（先构建再打包）")
        items.append((source, name))
    for dll in sorted(build.glob(DLL_GLOB)):
        items.append((dll, dll.name))
    for name in REPO_FILES:
        source = REPO / name
        if not source.is_file():
            raise PackageError(f"缺少发行文件 {name}")
        items.append((source, name))
    # 仓库 README 含开发工具与内部文档链接，离线运行包有自己的入口。
    readme = REPO / "package/README.md"
    if not readme.is_file():
        raise PackageError("缺少 package/README.md")
    items.append((readme, "README.md"))
    for name in CONTENT_DIRS:
        root = build / name
        if not root.is_dir():
            raise PackageError(f"构建目录缺少 {name}/：{display(build)}（assemble_package 会同步内容）")
        # 从源码枚举交付清单，未登记的运行副本（旧卡带、本地实验等）不进入发行包。
        source_root = REPO / name if name == "docs" else REPO / "package" / name
        if not source_root.is_dir():
            raise PackageError(f"缺少源码目录 {display(source_root)}")
        for source in source_root.rglob("*"):
            if not source.is_file():
                continue
            rel = source.relative_to(source_root)
            if ((name == "carts" and rel.parts[1:2] == ("build",)) or
                (name == "devkit" and (rel.parts[:2] == ("template", "build") or
                 (rel.parts[0] == "examples" and rel.parts[2:3] == ("build",))))):
                continue
            if name == "docs" and rel.parts[0] == "engine":
                continue
            if name == "carts" and not CART_PRIVATE.isdisjoint(rel.parts):
                continue
            if name == "carts" and rel.suffix.lower() == ".phos":
                raise PackageError(f"出厂卡带应使用源码目录，请移出单卡包：{display(source)}")
            if name == "carts" and len(rel.parts) > 1:
                manifest = source_root / rel.parts[0] / "manifest.lua"
                if not manifest.is_file():
                    raise PackageError(f"卡带目录缺少清单：{display(manifest)}")
            path = root / rel
            if not path.is_file() or sha256_of(path) != sha256_of(source):
                raise PackageError(f"运行副本缺失或与源码不同：{display(path)}。请比对改动并重建。")
            items.append((path, f"{name}/{rel.as_posix()}"))
    client = build / "devkit/phos.py"
    if not client.is_file() or sha256_of(client) != sha256_of(HERE / "phos.py"):
        raise PackageError("devkit/phos.py 缺失或与控制客户端不同，请重新构建。")
    items.append((client, "devkit/phos.py"))
    errors = check_links({name: path for path, name in items})
    if errors:
        raise PackageError("发行文档链接失效\n" + "\n".join(errors))
    return sorted(items, key=lambda item: item[1])


def manifest_text(version: str, items: list[tuple[Path, str]]) -> tuple[str, int]:
    lines = [f"# PHOSPHOR {version} win64 文件清单",
             "# SHA-256                                          字节数  相对路径"]
    total = 0
    for source, arcname in items:
        size = source.stat().st_size
        total += size
        lines.append(f"{sha256_of(source)}  {size:9d}  {arcname}")
    lines.append(f"# 合计：{len(items)} 个文件，{total} 字节（未压缩）")
    return "\n".join(lines) + "\n", total


def write_zip(out: Path, items: list[tuple[Path, str]], readme: str, manifest: str) -> None:
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr("README.txt", readme)
        archive.writestr("MANIFEST.txt", manifest)
        for source, arcname in items:
            archive.write(source, arcname)


def verify_zip(out: Path, items: list[tuple[Path, str]], readme: str, manifest: str) -> None:
    expected = ["README.txt", "MANIFEST.txt", *(name for _, name in items)]
    with zipfile.ZipFile(out) as archive:
        if len(set(expected)) != len(expected) or archive.namelist() != expected:
            raise PackageError("zip 文件列表与交付清单不一致或存在重名文件")
        if any(name.startswith(EXCLUDED) for name in expected):
            raise PackageError("zip 混入了不应发行的文件")
        if archive.read("MANIFEST.txt") != manifest.encode() or archive.read("README.txt") != readme.encode():
            raise PackageError("zip 说明或文件清单不一致")
        # 读取到 EOF 时 zipfile 同时校验 CRC。比对先前生成的清单，发现压缩期间的改写。
        entries = manifest.splitlines()[2:-1]
        if len(entries) != len(items):
            raise PackageError("文件清单条目数不符")
        for line, (_, name) in zip(entries, items):
            digest = hashlib.sha256()
            size = 0
            with archive.open(name) as stream:
                for chunk in iter(lambda: stream.read(1 << 20), b""):
                    digest.update(chunk)
                    size += len(chunk)
            if line != f"{digest.hexdigest()}  {size:9d}  {name}":
                raise PackageError(f"zip 内容与清单不一致：{name}")


def publish_zip(out: Path, items: list[tuple[Path, str]], readme: str, manifest: str, force: bool) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".phos-") as folder:
        staged = Path(folder) / "package.zip"
        write_zip(staged, items, readme, manifest)
        verify_zip(staged, items, readme, manifest)
        if force:
            os.replace(staged, out)
        elif os.name == "nt":
            staged.rename(out)  # Windows 已有文件时失败
        else:
            os.link(staged, out)


def main():
    from windows_release import release

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rehearse", action="store_true", help="实装演练，允许工作树有改动，仅更新 tests-out")
    parser.add_argument("--headless", action="store_true", help="仅演练时可跳过真实 GUI 窗口")
    parser.add_argument("--upgrade-from", type=Path, help="指定可信的旧版 PHOSPHOR Setup 和同名 .sha256，实测升级")
    args = parser.parse_args()
    if args.headless and not args.rehearse:
        parser.error("正式交付必须验收图形程序")
    if not __debug__:
        parser.error("发行检查不能禁用断言")
    release(args.rehearse, not args.headless, args.upgrade_from)


if __name__ == "__main__":
    sys.modules["package_release"] = sys.modules[__name__]
    try:
        main()
    except (PackageError, OSError, subprocess.CalledProcessError, RuntimeError) as err:
        print(f"FAIL {err}", file=sys.stderr)
        sys.exit(2)
