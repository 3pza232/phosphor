#!/usr/bin/env python3
"""核查项目源码直接引用的模块与 Lua/GL 头。不展开预处理宏与传递包含。"""

import argparse
import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
INCLUDE = re.compile(r'^\s*#\s*include\s*([<"])([^>"]+)[>"]')
SUFFIXES = {".cpp", ".hpp", ".h", ".inl"}
# 每行只列跨模块依赖。入口 main.cpp 和组装层允许访问所有模块。
DEPS = {
    "core": set(),
    "agent": {"core"},
    "cli": {"agent", "core", "devkit", "platform"},
    "platform": {"core"},
    "render": {"core"},
    "ui": {"core"},
    "shell": {"core", "ui"},
    "net": {"core", "platform"},
    "pack": {"core", "api"},
    "storage": {"core"},
    "cart": {"core", "api", "storage"},
    "api": {"core", "storage", "net", "ui"},
    "devkit": {"api", "storage", "cart", "core", "pack", "ui"},
    "engine": {"api", "cart", "core", "render", "ui", "net"},
    "android": {"core", "engine"},
    "web": {"core", "engine"},
    "player": {"core", "engine", "platform", "render"},
    "app": set(),
}
LUA = {"sol.hpp", "lua.hpp", "lua.h", "lauxlib.h", "lualib.h", "luaconf.h"}


def violation(path: Path, local: bool, header: str) -> str:
    rel = path.relative_to(SRC)
    owner = rel.parts[0]
    name = header.replace("\\", "/")
    if name.startswith("sol/") or Path(name).name in LUA:
        if owner not in {"api", "cart", "pack", "devkit"}:
            return "Lua 头仅允许出现在脚本宿主与开发工具中"
    if name.startswith(("glad/", "GLFW/", "GL/")) or Path(name).name == "glad.h":
        if owner != "render" and rel.as_posix() != "platform/window.cpp":
            return "图形头仅允许出现在 render 与 platform/window.cpp 中"
    if owner in {"app", "main.cpp"}:
        return ""
    target = path.parent / name
    if not local or not target.is_file():
        target = SRC / name
    if not target.is_file():
        return ""  # 第三方头或系统头由编译器解析
    try:
        dependency = target.resolve().relative_to(SRC).parts[0]
    except ValueError:
        return ""
    if dependency != owner and dependency not in DEPS[owner]:
        return f"{owner} 不允许依赖 {dependency}"
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true", help="列出允许的模块依赖")
    args = parser.parse_args()
    if not SRC.is_dir():
        print(f"找不到源码目录 {SRC}", file=sys.stderr)
        return 2
    if args.verbose:
        for module, deps in DEPS.items():
            print(module, "→", "*" if module == "app" else sorted(deps))
    errors = files = includes = 0
    for path in sorted(SRC.rglob("*")):
        if path.suffix not in SUFFIXES:
            continue
        files += 1
        rel = path.relative_to(SRC)
        if rel.parts[0] not in DEPS and rel.as_posix() != "main.cpp":
            print(f"FAIL {rel} 缺少模块依赖声明")
            errors += 1
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            match = INCLUDE.match(line)
            if not match:
                continue
            includes += 1
            quote, name = match.groups()
            problem = violation(path, quote == '"', name)
            if problem:
                print(f"FAIL src/{rel}:{number} {name} — {problem}")
                errors += 1
    print(f"依赖检查完成，{files} 个文件，{includes} 处 include，{errors} 处违规")
    return int(errors != 0)


if __name__ == "__main__":
    sys.exit(main())
