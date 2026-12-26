"""从构建目录执行，仅移除本机验证生成的 tests-out/。"""

import shutil
from pathlib import Path


def main() -> int:
    root = Path.cwd().resolve()
    cache = root / "CMakeCache.txt"
    source = Path(__file__).resolve().parents[1].as_posix()
    if not cache.is_file() or f"CMAKE_HOME_DIRECTORY:INTERNAL={source}" not in cache.read_text(
        encoding="utf-8", errors="replace"
    ).splitlines():
        print("请在此仓库的 CMake 构建目录执行。")
        return 1
    output = root / "tests-out"
    if output.resolve() != output:
        print("tests-out 指向其他位置，已停止。")
        return 1
    if output.is_dir():
        shutil.rmtree(output)
        print(f"已清理 {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
