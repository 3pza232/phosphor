"""核对本地 Markdown 链接、接口注解、版本与架构依赖表。"""

from __future__ import annotations

from pathlib import Path
import posixpath
import re
import subprocess
import unicodedata
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\[([^\]\n]*)\]\(([^()\n]+)\)")


def prose(path: Path):
    fence = None
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        text = line.lstrip()
        if fence:
            if text.startswith(fence) and not text[len(fence):].strip():
                fence = None
        elif text.startswith(("```", "~~~")):
            fence = text[:3]
        else:
            yield line_no, line


def anchors(path: Path):
    result = set()
    for _, line in prose(path):
        if not re.match(r"^#{1,6} ", line):
            continue
        title = LINK.sub(r"\1", line.lstrip("#").strip()).lower()
        base = "".join(c for c in title if c in "-_" or unicodedata.category(c)[0] not in "PS")
        slug = base = base.replace(" ", "-")
        suffix = 0
        while slug in result:
            suffix += 1
            slug = f"{base}-{suffix}"
        result.add(slug)
    return result


def check_links(files: dict[str, Path]) -> list[str]:
    """键使用读者实际看到的路径。发行包不允许回落到仓库查找缺失文件。"""
    errors = []
    headings = {}
    for name, path in sorted(files.items()):
        if name not in {"README.md", "AGENTS.md", "CHANGELOG.md"} and not (
            name.startswith("docs/") and name.endswith(".md")
        ):
            continue
        for number, line in prose(path):
            for match in LINK.finditer(line):
                url = urlsplit(match[2])
                if url.scheme or url.netloc:
                    continue
                dest = name
                if url.path:
                    dest = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path)))
                if dest not in files:
                    if not url.fragment and any(key.startswith(dest + "/") for key in files):
                        continue
                elif not url.fragment or not dest.endswith(".md"):
                    continue
                else:
                    if dest not in headings:
                        headings[dest] = anchors(files[dest])
                    if unquote(url.fragment) in headings[dest]:
                        continue
                errors.append(f"{name}:{number} 无效链接 {match[2]}")
    return errors


def check_lua_annotations(source: str) -> list[str]:
    """对照 Lua 存根签名与参数注解。运行时的名称和字段另由 --check-api 验证。"""
    from project_api import declarations

    errors = []
    indexed = set()
    for name, block in declarations(source):
        if name in indexed:
            errors.append(f"phos.lua 重复定义 {name}")
        indexed.add(name)
        signature = block.splitlines()[-1]
        if not signature.startswith("function "):
            continue
        raw = signature.partition("(")[2].partition(")")[0]
        args = [arg.strip() for arg in raw.split(",") if arg.strip()]
        params = re.findall(r"^---@param\s+(\w+)", block, re.MULTILINE)
        if args != params:
            errors.append(f"phos.lua {name} 形参 {args} 与注解 {params} 不符")
    for name in re.findall(r"^function\s+([^\s(]+)", source, re.MULTILINE):
        if name not in indexed:
            errors.append(f"phos.lua {name} 未被 SDK 查询收录")
    return errors


def main() -> int:
    from check_includes import DEPS
    from package_release import REPO_FILES, source_version

    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    files = {name: ROOT / name for name in tracked if name and (ROOT / name).is_file()}
    errors = check_links(files)
    # 运行包和安装树的卡带与 SDK 目录不同。离线文档间的相对链接必须在两者中都成立。
    offline = {name: path for name, path in files.items()
               if name in REPO_FILES or (name.startswith("docs/") and not name.startswith("docs/engine/"))}
    offline["README.md"] = files["package/README.md"]
    errors.extend(f"离线文档 {error}" for error in check_links(offline))
    errors.extend(check_lua_annotations(files["package/devkit/phos.lua"].read_text(encoding="utf8")))
    version = source_version()
    filename = f"PHOSPHOR-Setup-{version}-x64.exe"
    if filename not in files["README.md"].read_text(encoding="utf8"):
        errors.append(f"README.md 应引用当前安装程序 {filename}")
    if files["package/README.md"].read_text(encoding="utf8").splitlines()[:1] != [f"# PHOSPHOR {version}"]:
        errors.append(f"package/README.md 标题应标注当前版本 {version}")
    if f"## {version}" not in files["CHANGELOG.md"].read_text(encoding="utf8").splitlines():
        errors.append(f"CHANGELOG.md 缺少 {version} 章节")
    header = files["src/core/version.hpp"].read_text(encoding="utf8")
    api = re.search(r"kPhosApiVersion\s*=\s*(\d+)", header)
    if not api or f"当前世代 1~{api[1]}，" not in files["docs/cart-format.md"].read_text(encoding="utf8"):
        errors.append("docs/cart-format.md 的当前世代与 kPhosApiVersion 不一致")

    reference = files["docs/api-reference.md"].read_text(encoding="utf8")
    for term in ("有符号 64 位整数", "phos.save.erase_many(", "phos.ui.canvas("):
        if term not in reference:
            errors.append(f"docs/api-reference.md 缺少接口说明 {term}")
    if "当前世代 **" in files["docs/engine/layers.md"].read_text(encoding="utf8"):
        errors.append("图层历史文档应引用卡带格式中的世代说明")

    # 检查规范中的允许列表，不以某次构建恰好用到的边推断是否允许。
    documented = {}
    for _, line in prose(files["docs/engine/architecture.md"]):
        cells = [part.strip() for part in line.strip("|").split("|")]
        if len(cells) != 2 or not line.startswith("|") or cells[0].split("、")[0] not in DEPS:
            continue
        for module in cells[0].split("、"):
            documented[module] = set() if cells[1] == "无" else set(cells[1].split("、"))
    expected = {**DEPS, "app": {"全部"}, "main.cpp": {"全部"}}
    for name in sorted(documented.keys() | expected.keys()):
        if documented.get(name) != expected.get(name):
            errors.append(f"docs/engine/architecture.md 的 {name} 依赖与 check_includes.py 不一致")
    for error in errors:
        print("FAIL", error)
    if not errors:
        print("仓库文档链接、Lua 参数注解、API 世代与模块依赖表一致")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
