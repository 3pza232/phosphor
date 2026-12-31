"""导出微信或抖音小游戏源码工程，供开发者工具在本地导入。"""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from export_options import add_resolution, validate_cell
from export_game import BUILD, OUT, check_destination, export_folder, notices, pack_cart
from product_paths import INSTALLED, ROOT
from export_web import CONTENT, FONTS, RUNTIME, chinese_font


TARGETS = {
    "wechat": ("wx", "WXWebAssembly", 4_000_000),
    "douyin": ("tt", "TTWebAssembly", 20_000_000),
}


def export_mini(source, output=None, *, target, appid="", lang="zh", runtime=BUILD, cell=8):
    validate_cell(cell)
    if target not in TARGETS or lang not in ("zh", "en"):
        raise ValueError("无效的小游戏平台或语言")
    if appid and not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", appid):
        raise ValueError("请填写开发者工具中的 AppID，或留空后在导入时选择")
    api, wasm, limit = TARGETS[target]
    source = Path(source)
    if not source.exists() and len(source.parts) == 1:
        source = CONTENT / "carts" / source
    source = source.resolve(strict=True)
    script = RUNTIME / "phosphor-mini.js"
    binary = script.with_suffix(".wasm")
    if not script.is_file() or not binary.is_file():
        raise RuntimeError("请先运行 cmake --build build/web --target phosphor-mini")

    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as tmp:
        cart = Path(tmp) / "game.phos"
        name = pack_cart(runtime / "phosphor-cli.exe", source, cart)
        if not re.fullmatch("[a-z0-9-]+", name):
            raise ValueError("无效卡带 ID")
        dest = Path(output).absolute() if output else export_folder(source, target) / f"{name}-{target}"
        check_destination(source, dest)
        if os.path.lexists(dest):
            raise FileExistsError(f"保留已有目录及 IDE 私有配置，请指定新目录：{dest}")
        config = {"projectname": name, "setting": {"es6": False}}
        if target == "wechat":
            # 与微信官方 minigame-demo 一致。IDE 会将 minigame 读成小程序。
            config["compileType"] = "game"
        if appid:
            config["appid"] = appid
        options = json.dumps(dict(id=name, lang=lang, platform=target, cell=cell))
        entry = (
            f"require('./runtime/host.js')({api}, "
            f"typeof {wasm} !== 'undefined' ? {wasm} : null, {options});\n"
        )
        # Emscripten 的时间源为毫秒。局部变量只对本模块生效，不覆盖平台全局。
        engine = (
            f"var platformClock = {api}.getPerformance && {api}.getPerformance();\n"
            "var performance = { now: function () { return platformClock ? platformClock.now() / 1000 : Date.now(); } };\n"
            + script.read_text(encoding="utf8")
            + "\nmodule.exports = PhosEngine;\n"
        )
        dest.parent.mkdir(parents=True, exist_ok=True)
        # 先在目标卷完成所有资源写入和校验，再一次性移交新目录。
        with TemporaryDirectory(dir=dest.parent) as stage:
            project = Path(stage) / "project"
            assets, engine_dir = project / "assets", project / "runtime"
            assets.mkdir(parents=True)
            engine_dir.mkdir()
            for file, data in (("project.config.json", config), ("game.json", {"deviceOrientation": "landscape"})):
                (project / file).write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
            (project / "game.js").write_text(entry, encoding="utf8")
            (project / "licenses.txt").write_text(notices(), encoding="utf8")
            (engine_dir / "engine.js").write_text(engine, encoding="utf8")
            shutil.copyfile(binary, engine_dir / "engine.wasm")
            host = RUNTIME / "mini_host.js" if INSTALLED else ROOT / "tools/mini_host.js"
            shutil.copyfile(host, engine_dir / "host.js")
            shutil.copyfile(cart, assets / "game.bin")
            shutil.copyfile(FONTS / "font.ttf", assets / "font.ttf")
            (assets / "cjk.bin").write_bytes(chinese_font(cart, False))
            sizes = {p.relative_to(project).as_posix(): p.stat().st_size
                     for p in project.rglob("*") if p.is_file()}
            total = sum(sizes.values())
            if total > limit:
                largest = max(sizes, key=sizes.get)
                raise ValueError(f"未分包工程 {total:,} 字节超过预算 {limit:,}，"
                                 f"最大文件 {largest} 占 {sizes[largest]:,} 字节。请检查字体裁剪和素材大小")
            project.rename(dest)
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    add_resolution(parser, 8)
    parser.add_argument("--cart", required=True, help="出厂卡带 ID、源码目录或 .phos")
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--out", type=Path, help="新的工程目录")
    parser.add_argument("--appid", default="", help="留空可在导入时选择")
    parser.add_argument("--lang", choices=("zh", "en"), default="zh")
    args = parser.parse_args()
    try:
        path = export_mini(args.cart, args.out, target=args.target, appid=args.appid, lang=args.lang, cell=args.cell)
    except (OSError, ValueError, RuntimeError) as err:
        parser.error(str(err))
    print(f"{path}   {sum(p.stat().st_size for p in path.rglob('*') if p.is_file()):,} bytes")
