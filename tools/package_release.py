#!/usr/bin/env python3
"""发行打包：把构建目录收成一个可直接分发的 zip（含清单与校验）。

与 release_check 的分工：release_check 回答"能不能发"（版本/CHANGELOG/门禁/基线），
本脚本回答"发出去的东西长什么样"——只读收集构建目录里的运行包，压成
`dist/phosphor-<version>-win64.zip`，并在 zip 根写入 README.txt 与 MANIFEST.txt
（逐文件字节数 + SHA-256）。演练仅写入 build/tests-out/release/。

收集是**白名单**而不是"全拷再排除"：
  - 根：`phosphor-shell.exe`、`*.dll`（MinGW 静态链接时没有）
  - 目录：`carts/` `theme/` `devkit/` `mods/` `docs/`
于是 `tests/`、`saves/`、`config.json`、`recent.txt`、日志/临时物、`*.a`、CMake 产物、
仓库构建脚本不进包。控制客户端 tools/phos.py 随 devkit/ 交付。写完 zip 后还会再核对一遍，确认没有这些名字混进来。

版本默认读 `src/core/version.hpp` 的 `kVersion`，并运行 `phosphor-shell.exe --version` 对表；
两者不一致直接失败——发出去的包不能和构建产物对不上。

用法（仓库根或 tools/ 下均可）::

    python tools/package_release.py                              # dist/phosphor-<version>-win64.zip
    python tools/package_release.py --rehearse                   # 验证整包，不更新 dist
    python tools/package_release.py --out dist/x.zip --force     # 覆盖同名 zip
"""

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


def readme_text(version: str, count: int, total: int) -> str:
    return "\n".join([
        f"PHOSPHOR {version} —— 免安装运行包（win64）",
        "",
        "怎么玩",
        "  解压后双击 phosphor-shell.exe。存档与设置生成在 exe 旁边（saves/、config.json），",
        "  整个目录可以拷到任意位置或 U 盘。",
        "",
        "版本与许可",
        "  CHANGELOG.md  本版可见变化",
        "  LICENSE       许可证",
        "",
        "内容",
        "  carts/    每张出厂卡带包含 Lua 源码和运行资源，无需另外下载 .phos 文件。",
        "  theme/    内容包：cabinet / skin / palette / boot / shelf / sound / font / icon",
        "  devkit/   卡带模板、示例、phos.lua 注解和 Python 控制客户端",
        "  mods/     覆盖层 Mod",
        "  docs/     玩家手册 / 卡带作者手册 / API 参考 / 格式与内容包",
        "",
        "包内容",
        f"  文件数：{count}（另加本 README.txt 与 MANIFEST.txt）",
        f"  解压后大小：{human_size(total)}",
        "  校验：MANIFEST.txt 逐文件给出字节数与 SHA-256，可用它核对解压结果。",
        "",
        "不含",
        "  测试程序、仓库构建脚本、个人存档和设置。首次运行时自动建立所需目录。",
        "  Editor 与便携 SDK 单独构建。本包可直接使用 Shell 建卡、校验和打包。",
        "",
    ])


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


def main() -> int:
    parser = argparse.ArgumentParser(description="PHOSPHOR 发行打包（zip + 清单）")
    parser.add_argument("--build", help="构建目录（默认仓库根下的 build/）")
    parser.add_argument("--version", help="版本号（默认读 src/core/version.hpp，并与 exe 对表）")
    parser.add_argument("--out", help="输出 zip 路径（默认 dist/phosphor-<version>-win64.zip）")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的同名 zip")
    parser.add_argument("--rehearse", action="store_true", help="只更新 build/tests-out/release/ 下的演练包")
    args = parser.parse_args()
    if args.rehearse and args.out:
        parser.error("--rehearse 不能指定 --out")

    build = Path(args.build).resolve() if args.build else REPO / "build"
    version = source_version()
    if args.version and args.version != version:
        raise PackageError(f"指定版本 {args.version} 与源码版本 {version} 不一致")
    out = Path(args.out).resolve() if args.out else REPO / "dist" / f"phosphor-{version}-win64.zip"
    if args.rehearse:
        out = build / "tests-out" / "release" / out.name
        if out.resolve() != out:
            raise PackageError("演练路径不能重定向")
    if out.exists() and not (args.force or args.rehearse):
        raise PackageError(f"{display(out)} 已存在（拒绝覆盖；确认要换就加 --force）")
    if build in out.parents and not args.rehearse:
        raise PackageError(f"输出不能写进构建目录（只读收集）：{display(out)}")
    exe = build / "phosphor-shell.exe"
    if not exe.is_file():
        raise PackageError(f"找不到 {display(exe)}（先构建，或用 --build 指定构建目录）")

    print(f"PHOSPHOR 打包：{display(build)} → {display(out)}\n")

    binary_version = built_version(exe)
    if binary_version != version:
        raise PackageError(f"构建产物版本 {binary_version} 与版本源 {version} 不一致：先重建再打包")
    print(f"  ok   phosphor-shell.exe 可执行，版本 {version}（与 src/core/version.hpp 一致）")

    items = collect(build)
    carts = [name for _, name in items if name.startswith("carts/") and name.endswith("/manifest.lua")
             and name.count("/") == 2]
    if not carts:
        raise PackageError("出厂卡带清单为空")
    print(f"  ok   {len(carts)} 张出厂卡带（源码目录及运行资源）")
    dlls = sum(1 for _, arcname in items if arcname.endswith(".dll"))
    print(f"  ok   收集 {len(items)} 个文件（{dlls} 个 dll）")
    print(f"       排除 {' '.join(EXCLUDED)}，以及日志/临时物/*.a/CMake 产物/仓库构建脚本（白名单收集）")

    manifest, total = manifest_text(version, items)
    print(f"  ok   清单 MANIFEST.txt：{len(items)} 条 SHA-256")

    publish_zip(out, items, readme_text(version, len(items), total), manifest, args.force or args.rehearse)
    zip_size = out.stat().st_size
    print(f"  ok   zip 完整性（CRC 与 SHA-256）通过：{len(items) + 2} 项")
    print()
    print(f"输出：{display(out)}")
    print(f"大小：{human_size(zip_size)}（压缩后 / {human_size(total)} 原始）")
    print(f"SHA-256：{sha256_of(out)}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (PackageError, OSError, zipfile.BadZipFile) as err:
        print(f"FAIL {err}", file=sys.stderr)
        sys.exit(2)
