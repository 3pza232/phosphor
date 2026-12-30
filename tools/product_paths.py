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


def player_path(runtime):
    """只为项目显式选用的旧 SDK 兼容旧名，避免本机构建误用残留程序。"""
    current = runtime / "phosphor-player.exe"
    if runtime != BIN and not current.exists():
        legacy = runtime / "phosphor_player.exe"
        if legacy.is_file():
            return legacy
    return current


def native_version(exe):
    """只读 Windows 固定版本资源，不启动项目选定的程序。旧 SDK 可能没有该资源。"""
    import ctypes as ct

    version = ct.WinDLL("version.dll")
    name = str(exe)
    size = version.GetFileVersionInfoSizeW(name, None)
    if not 0 < size <= 1024 * 1024:
        return None
    data = ct.create_string_buffer(size)
    fields = ct.POINTER(ct.c_uint32)()
    length = ct.c_uint32()
    if not version.GetFileVersionInfoW(name, 0, size, data):
        return None
    if not version.VerQueryValueW(data, "\\", ct.byref(fields), ct.byref(length)):
        return None
    if length.value < 16 or fields[0] != 0xFEEF04BD:
        return None
    return f"{fields[2] >> 16}.{fields[2] & 65535}.{fields[3] >> 16}"
