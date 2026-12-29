"""PHOSPHOR 项目入口。SDK 由本机共享，项目内没有二进制副本。"""

import os
from pathlib import Path
import re
import subprocess
import sys

here = Path(__file__).resolve().parent


def read_setting(name):
    path = here / name
    try:
        return path.read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError:
        return ""
    except (OSError, UnicodeError) as error:
        sys.exit(f"无法读取 {path}，请检查文件权限及 UTF-8 编码。{error}")


def sdk_entry():
    # 显式选择失效时停止，避免悄悄切换 SDK。这里只读本次选中的配置。
    home = os.environ.get("PHOSPHOR_SDK")
    versions = os.environ.get("PHOSPHOR_SDKS")
    if home:
        source = "PHOSPHOR_SDK"
        repair = "更新或取消 PHOSPHOR_SDK，它优先于版本目录和 dev/sdk.local"
    elif versions and (here / "sdk.version").exists():
        version = read_setting("sdk.version")
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
            sys.exit("dev/sdk.version 需要三段版本号，例如 1.9.0")
        home = Path(versions) / version
        source = "PHOSPHOR_SDKS + dev/sdk.version"
        repair = f"检查 PHOSPHOR_SDKS 下的 {version} 子目录，或设置 PHOSPHOR_SDK 指向该版本的根目录"
    else:
        home = read_setting("sdk.local")
        source = "dev/sdk.local"
        repair = "将 SDK 根目录的绝对路径写入 dev/sdk.local，或设置 PHOSPHOR_SDK"
    if not home and not (here / "sdk.local").exists() and os.name == "nt":
        import configparser
        ini = configparser.ConfigParser(interpolation=None)
        ini.read(Path(os.environ["LOCALAPPDATA"]) / "PHOSPHOR/bin/install.ini", encoding="utf-16")
        home = ini.get("PHOSPHOR", "Home", fallback="")
        source = "Setup"
    if not home:
        sys.exit(f"项目尚未配置 PHOSPHOR SDK。请{repair}。")
    folder = Path(home)
    if not folder.is_absolute():
        sys.exit(f"{source} 需要 SDK 绝对路径。请{repair}。")
    product = folder.parent if folder.name.lower() == "sdk" and (folder.parent / "version.json").is_file() else folder
    if (product / "version.json").is_file():
        cli = product / "cli/phosphor-cli.exe"
        if not cli.is_file():
            sys.exit(f"{source} 缺少 {cli}，请运行 Setup 修复。")
        return [cli, "project"]
    entry = Path(home) / "tools/project_sdk.py"
    if not entry.is_file():
        sys.exit(
            f"PHOSPHOR SDK 可能已移动或不完整。根据 {source} 未找到入口 {entry}。\n"
            f"请{repair}。在项目根运行 python dev/phos.py info 验证，使用 MCP 时重启服务。"
        )
    return [sys.executable, entry]


if __name__ == "__main__":
    sys.exit(subprocess.call([*sdk_entry(), *sys.argv[1:], "--project", here.parent]))
