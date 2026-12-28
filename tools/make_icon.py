#!/usr/bin/env python3
"""从原始 JPG 与两个应用 PNG 生成 Windows 多尺寸 .ico。

用 Pillow 运行 python tools/make_icon.py，生成随源码提交的链接资源。
Shell 窗口从 PNG 加载图标，播放器默认使用 JPG，Editor 使用独立 ICO。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "package" / "theme" / "icon" / "phos_icon.jpg"
SIZES = (16, 24, 32, 48, 64, 128, 256)


def main() -> int:
    try:
        from PIL import Image  # noqa: PLC0415
    except ImportError:
        print("需要 Pillow 才能生成图标（pip install pillow）", file=sys.stderr)
        return 2
    for path in (SRC, SRC.with_name("phosphor-shell.png"), ROOT / "tools/art/phosphor-editor.png"):
        dest = path.with_suffix(".ico")
        with Image.open(path) as image:
            image.convert("RGBA").save(dest, format="ICO", sizes=[(size, size) for size in SIZES])
        print(f"wrote {dest.relative_to(ROOT)} ({dest.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
