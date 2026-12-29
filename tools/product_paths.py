"""共享桌面目录。安装入口在 sdk/runtime，开发版和便携 SDK 使用原有布局。"""
import os
from pathlib import Path
import sys

FROZEN = getattr(sys, "frozen", False)
ENTRY = Path(sys.executable if FROZEN else __file__).resolve()
INSTALLED = FROZEN and ENTRY.name.lower() == "phosphor-tools.exe"
ROOT = ENTRY.parents[2 if INSTALLED else 1]
BIN = ROOT / ("cli" if INSTALLED else "build")
SDK = ROOT / "sdk" if INSTALLED else ROOT
CONTENT = ROOT / ("shell" if INSTALLED else "package")
DEVKIT = (SDK if INSTALLED else BIN) / "devkit"
TEMPLATE = SDK / ("project" if INSTALLED else "tools/project")
if INSTALLED and not Path(os.getenv("LOCALAPPDATA", "")).is_absolute():
    raise RuntimeError("LOCALAPPDATA 不可用，无法定位 PHOSPHOR 个人目录")
DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "PHOSPHOR"
WORK = DATA if INSTALLED else BIN / "tests-out"
OFL = ROOT / ("licenses/OFL.txt" if INSTALLED else "extern/source-han-sans/LICENSE.txt")


def font_root(runtime):
    return CONTENT if INSTALLED and runtime == BIN else runtime
