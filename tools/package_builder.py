"""在源码仓库的 build/ 创建独立的 Windows 工作台，不加入主机发行包。"""

from importlib.util import find_spec
import os
from pathlib import Path
import shutil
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
    name = "phosphor-builder"
    work = BUILD / "tests-out" / "builder" / "package"
    work.mkdir(parents=True, exist_ok=True)
    # 源码运行观察器也只使用隔离好的工具副本，绝不启动正在构建的播放器。
    isolated = work / "runtime"
    for rel in ("phosphor-cli.exe", "phosphor_player.exe", "theme/font/default/font.ttf", "theme/font/default/font-cn.otf"):
        dest = isolated / rel
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(BUILD / rel, dest)
    output = BUILD / (name + ".exe")
    extra = []
    if find_spec("fontTools"):
        extra.extend(["--collect-submodules", "fontTools.ttLib.tables"])
    with TemporaryDirectory(dir=work) as dist:
        subprocess.run([
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--onefile",
            "--noupx", "--name", name, "--icon", ROOT / "package/theme/icon/phos_icon.ico",
            "--add-data", f"{isolated};runtime",
            "--specpath", work, "--workpath", work, "--distpath", dist,
            "--exclude-module", "numpy", "--exclude-module", "matplotlib",
            *extra, ROOT / "tools/builder.py",
        ], cwd=ROOT, check=True)
        os.replace(Path(dist) / output.name, output)
    print(output)


if __name__ == "__main__":
    package()
