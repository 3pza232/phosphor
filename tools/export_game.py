"""将一张卡带打包成独立的 Windows 游戏 ZIP。在仓库根运行。"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
OUT = BUILD / "tests-out" / "exports"


def execute(*args, cwd=BUILD):
    proc = subprocess.run(args, cwd=cwd, timeout=60, capture_output=True,
                          text=True, encoding="utf8", errors="replace")
    if proc.returncode:
        raise RuntimeError(f"{args[0]} 退出码 {proc.returncode}\n{proc.stderr or proc.stdout}")
    return proc.stdout


def notices():
    vendor = ROOT / "extern"
    texts = []
    for path in ("glfw-3.5.1.bin.WIN64/LICENSE.md", "miniaudio/LICENSE",
                 "miniz/LICENSE", "stb/LICENSE"):
        texts.append(path + "\n" + (vendor / path).read_text(encoding="utf8"))
    lua = (vendor / "lua-5.4.2/src/lua.h").read_text(encoding="utf8")
    sol = (vendor / "sol2/sol/sol.hpp").read_text(encoding="utf8")
    texts.append("Lua\n" + lua[lua.index("* Copyright (C) 1994"):lua.rindex("*/")])
    texts.append("sol2\n" + sol.split("// This file was generated", 1)[0])
    texts.append("Fonts\nProggyCleanTT by Tristan Grimmer\n"
                 "Source Han Sans SC Normal © 2014-2021 Adobe. SIL Open Font License 1.1\n"
                 "http://scripts.sil.org/OFL")
    return "\n\n".join(texts)


def export_game(source, output=None, force=False):
    source = Path(source)
    if not source.exists() and len(source.parts) == 1:
        source = ROOT / "package/carts" / source
    source = source.resolve(strict=True)
    cli = BUILD / "phosphor.exe"
    player = BUILD / "phosphor_player.exe"
    if not player.is_file() or not cli.is_file():
        raise RuntimeError("请先运行 cmake --preset dev 和 cmake --build --preset dev")
    info = json.loads(execute(cli, "--check-cart", source, "--json"))
    name = info["id"]
    if not name or not all(c in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in name):
        raise ValueError("无效卡带 ID")
    if name in {"aux", "prn", "con", "nul", *(f"{p}{n}" for p in ("com", "lpt") for n in range(10))}:
        name = "game-" + name
    output = Path(output).absolute() if output else OUT / f"{name}-win64.zip"
    if output.suffix.lower() != ".zip" or output.resolve() == source or source in output.resolve().parents:
        raise ValueError("输出须是卡带目录外的独立 ZIP")
    if output.exists() and not force:
        raise FileExistsError(f"{output} 已存在，如需替换请指定 --force")
    output.parent.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as scratch:
        tmp = Path(scratch)
        cart = tmp / "game.phos"
        if source.is_dir():
            execute(cli, "--pack", source, "--out", cart)
        elif source.suffix.lower() == ".phos":
            shutil.copyfile(source, cart)
        else:
            raise ValueError("请提供卡带源码目录或 .phos 文件")
        execute(cli, "--check-cart", cart, "--json")
        # 先在独立存档下试跑实际要交付的卡带，捕获缺少模块或素材等加载错误。
        execute(player, "--cart", cart, "--headless", "--frames", "3",
                "--save-dir", tmp / "saves", "--report", tmp / "state.json")
        state = json.loads((tmp / "state.json").read_text(encoding="utf8"))
        items = {
            name + ".exe": player,
            "game.phos": cart,
            "LICENSE": ROOT / "LICENSE",
        }
        for resource in ("theme/font/default/font.ttf", "theme/font/default/font-cn.otf",
                         "theme/icon/phos_icon.jpg"):
            items[resource] = ROOT / "package" / resource
        package = tmp / "output.zip"
        with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for rel, path in items.items():
                z.write(path, f"{name}/{rel}")
            z.writestr(f"{name}/NOTICE.txt", notices())
            z.writestr(f"{name}/README.txt", (
                f"{state['title']}\n\n完整解压后运行 {name}.exe。请保留 game.phos 和 theme 目录。\n"
                "Esc 暂停或继续（游戏接管 Esc 时按游戏定义）。F2 静音，F12 截图。\n"
                "存档位于 saves，截图位于 screenshots。更新游戏前请保留自己的存档。\n"
                f"\nExtract all files, then run {name}.exe. Keep game.phos and theme together.\n"
                "Esc pauses unless captured by the game. F2 toggles sound. F12 saves screenshots.\n"
                "Keep your saves folder when updating.\n").encode("utf-8-sig"))
        with zipfile.ZipFile(package) as z:
            if z.testzip() is not None:
                raise RuntimeError("ZIP 校验失败")
        # 在目标所在卷完成最后一次替换。失败时不留下半个成品。
        with TemporaryDirectory(dir=output.parent) as staging:
            final = Path(staging) / "game.zip"
            shutil.copyfile(package, final)
            if force:
                os.replace(final, output)
            elif os.name == "nt":
                os.rename(final, output)  # Windows 默认拒绝覆盖，兼容不支持硬链接的卷
            else:
                os.link(final, output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cart", required=True, help="出厂卡带 ID、源码目录或 .phos")
    parser.add_argument("--out", type=Path, help="输出 ZIP，默认 build/tests-out/exports/")
    parser.add_argument("--force", action="store_true", help="替换已有输出 ZIP")
    options = parser.parse_args()
    try:
        print(export_game(options.cart, options.out, options.force))
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"导出失败，{error}\n")
