"""只清理由仓库自动化测试独占的输出。未登记的目录（包括工具链和验收证据）一律保留。"""

import argparse
from pathlib import Path
import shutil
import stat


# 不扫描整个 tests-out。web/emsdk、android/avd、sdk、setup、release 和人工实验可长期存在。
DISPOSABLE = (
    "cart-smoke", "engine", "gl", "graphics", "host-parity",
    "hosts", "pixel-golden", "shell-golden", "unit", "editor/package",
)


def validate(path):
    attributes = getattr(path.lstat(), "st_file_attributes", 0)
    if path.resolve() != path or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"拒绝重定向路径 {path}")


def inventory(folder):
    """先核对整棵树。即使是已知测试目录，只要混有仓库或重定向也停止。"""
    pending, size = [folder], 0
    while pending:
        parent = pending.pop()
        for path in parent.iterdir():
            info = path.lstat()
            if path.name.lower() == ".git" or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise ValueError(f"发现仓库或重定向 {path}")
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            elif stat.S_ISREG(info.st_mode):
                size += info.st_size
            else:
                raise ValueError(f"不支持的文件类型 {path}")
    return size


def clean(build, apply=False):
    output = build / "tests-out"
    if not output.exists():
        return
    validate(output)
    plan = []
    for name in DISPOSABLE:
        target = output / name
        if target.is_dir():
            validate(target)
            plan.append((target, inventory(target)))
    for target, size in plan:
        print(f"{size:12d}  {target}")
    print(f"{len(plan)} 个目录，合计 {sum(n for _, n in plan)} 字节")
    if not apply:
        print("仅预览。退出测试和运行程序后加 --apply 确认清理。")
        return
    for target, _ in plan:
        validate(target)
        shutil.rmtree(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="仅预览（默认）")
    mode.add_argument("--apply", action="store_true", help="删除预览中列出的测试目录")
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    build = source / "build"
    cache = build / "CMakeCache.txt"
    if Path.cwd().resolve() not in (source, build) or not cache.is_file():
        parser.error("请先配置本仓库的 build，并在仓库根目录或 build 下执行")
    lines = cache.read_text(encoding="utf8", errors="replace").splitlines()
    if f"CMAKE_HOME_DIRECTORY:INTERNAL={source.as_posix()}" not in lines:
        parser.error("CMake 构建目录不属于本仓库")
    try:
        validate(build)
        clean(build, args.apply)
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
