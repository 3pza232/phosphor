"""定位测试用的运行包。显式设置 PHOS_BUILD_DIR 时禁止静默回退。"""
import os
from pathlib import Path


def run_root():
    root = Path(__file__).resolve().parents[3]
    override = os.getenv("PHOS_BUILD_DIR")
    path = Path(override) if override else root / "build"
    if (path / "phosphor-shell.exe").is_file():
        return str(path.resolve())
    raise FileNotFoundError("请将 PHOS_BUILD_DIR 指向含 phosphor-shell.exe 的构建目录")
