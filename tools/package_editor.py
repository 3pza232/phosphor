"""在源码仓库的 build/ 创建独立的 Windows 工作台，不加入主机发行包。"""

from importlib.util import find_spec
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"


def package():
    if os.name != "nt":
        raise RuntimeError("当前工作台打包目标为 Windows")
    if not (BUILD / "CMakeCache.txt").exists():
        raise RuntimeError("请先使用 cmake --preset dev 配置工程")
    if not find_spec("send2trash"):
        raise RuntimeError("请先安装 Send2Trash，以支持将项目移入回收站")
    name = "phosphor-editor"
    work = BUILD / "tests-out" / "editor" / "package"
    work.mkdir(parents=True, exist_ok=True)
    # 逐个嵌入运行文件，避免增量打包把旧名播放器等残留文件带进 Editor。
    extra = []
    for rel in (
        "devkit/phos.lua",
        "phosphor-cli.exe",
        "phosphor-player.exe",
        "phosphor-player-debug.exe",
        "theme/font/default/font.ttf",
        "theme/font/default/font-cn.otf",
    ):
        extra.extend(["--add-data", f"{BUILD / rel};{(Path('runtime') / rel).parent}"])
    output = BUILD / (name + ".exe")
    if find_spec("fontTools"):
        extra.extend(["--collect-submodules", "fontTools.ttLib.tables"])
    with TemporaryDirectory(dir=work) as dist:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "PyInstaller",
                "--noconfirm",
                "--windowed",
                "--onefile",
                "--noupx",
                "--name",
                name,
                "--icon",
                ROOT / "tools/art/phosphor-editor.ico",
                "--add-data",
                f"{ROOT / 'tools/art/phosphor-editor.ico'};art",
                "--specpath",
                work,
                "--workpath",
                work,
                "--distpath",
                dist,
                "--exclude-module",
                "numpy",
                "--exclude-module",
                "matplotlib",
                *extra,
                "--exclude-module",
                "mcp",
                ROOT / "tools/editor.py",
            ],
            cwd=ROOT,
            check=True,
        )
        os.replace(Path(dist) / output.name, output)
    print(output)


if __name__ == "__main__":
    package()
