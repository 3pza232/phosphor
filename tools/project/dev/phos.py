"""PHOSPHOR 项目入口。SDK 由本机共享，项目内没有二进制副本。"""

import os
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
setting = here / "sdk.local"
home = os.environ.get("PHOSPHOR_SDK") or (
    setting.read_text(encoding="utf8").strip() if setting.is_file() else ""
)
if not home or not (Path(home) / "tools/project_sdk.py").is_file():
    sys.exit("请将 PHOSPHOR_SDK 指向解压后的 SDK 或 PHOSPHOR 源码根目录，或在 dev/sdk.local 写入其绝对路径")
sys.exit(
    subprocess.call(
        [sys.executable, Path(home) / "tools/project_sdk.py", *sys.argv[1:], "--project", here.parent]
    )
)
