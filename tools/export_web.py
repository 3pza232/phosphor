"""把卡带和 WebAssembly 运行库打包成可离线打开的单个 HTML。"""

import argparse
import base64
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import zipfile
import zlib

from export_game import ROOT, BUILD, OUT, execute, notices

RUNTIME = BUILD / "web"
FONTS = ROOT / "package/theme/font/default"


def chinese_font(cart, full):
    path = FONTS / "font-cn.otf"
    if full:
        return path.read_bytes()
    try:
        from fontTools import subset
        from fontTools.ttLib import TTFont
    except ImportError:
        # 未装可选的字体工具时保留所有动态文字。
        return path.read_bytes()

    chars = set(range(32, 127))
    chars.update(map(ord, "▴▸▾◂▲▼◀▶←↑→↓…，。！？：、—·×÷±°★☆●○□■◆◇✓✕♥�"))
    remaining = 16 << 20
    with zipfile.ZipFile(cart) as archive:
        for entry in archive.infolist():
            if Path(entry.filename).suffix.lower() in (".lua", ".txt", ".map", ".json", ".csv"):
                remaining -= entry.file_size
                if remaining < 0:
                    return path.read_bytes()
                chars.update(map(ord, archive.read(entry).decode("utf8", errors="ignore")))
    options = subset.Options()
    options.hinting = False
    options.layout_features = []
    options.desubroutinize = True
    options.name_IDs += [13, 14]
    with TTFont(path) as font:
        cutter = subset.Subsetter(options=options)
        cutter.populate(unicodes=chars)
        cutter.subset(font)
        # OFL 保留字体名，子集使用独立名称，保留版权和许可。
        for record in font["name"].names:
            if record.nameID in (1, 3, 4, 6, 16):
                record.string = "PhosSubset".encode(record.getEncoding())
        cff = font["CFF "].cff
        top = cff.topDictIndex[0]
        cff.fontNames = ["PhosSubset"]
        top.FamilyName = top.FullName = "PhosSubset"
        for index, fd in enumerate(top.FDArray):
            fd.FontName = f"PhosSubset-{index}"
        buf = BytesIO()
        font.save(buf)
        return buf.getvalue()


def encode(data):
    return base64.b64encode(zlib.compress(data, 9)).decode("ascii")


def export_web(source, output=None, force=False, *, title="", lang="zh", full_font=False, runtime=BUILD):
    if lang not in ("zh", "en") or len(title) > 128 or "\0" in title:
        raise ValueError("请检查标题和默认语言")
    script = RUNTIME / "phosphor_web.js"
    wasm = script.with_suffix(".wasm")
    if not script.is_file() or not wasm.is_file():
        raise RuntimeError("未找到 Web 运行库，请先按 docs/engine/export-targets.md 构建")
    source = Path(source)
    if not source.exists() and len(source.parts) == 1:
        source = ROOT / "package/carts" / source
    source = source.resolve(strict=True)
    cli = runtime / "phosphor.exe"
    if not source.is_dir() and source.suffix.lower() != ".phos":
        raise ValueError("请提供卡带源码目录或 .phos 文件")
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as scratch:
        cart = Path(scratch) / "game.phos"
        if source.is_dir():
            execute(cli, "--pack", source, "--out", cart)
        else:
            shutil.copyfile(source, cart)
        name = json.loads(execute(cli, "--check-cart", cart, "--json"))["id"]
        if not re.fullmatch("[a-z0-9-]+", name):
            raise ValueError("无效卡带 ID")
        output = Path(output).absolute() if output else OUT / f"{name}-web.html"
        if output.suffix.lower() != ".html" or source in output.resolve().parents:
            raise ValueError("请指定卡带目录外的独立 .html 文件")
        if output.exists() and not force:
            raise FileExistsError(f"{output} 已存在，如需替换请指定 --force")
        payload = dict(id=name, title=title, lang=lang, wasm=encode(wasm.read_bytes()),
                       cart=encode(cart.read_bytes()), font=encode((FONTS / "font.ttf").read_bytes()),
                       cjk=encode(chinese_font(cart, full_font)))
        license_text = "\n\n".join(((ROOT / "LICENSE").read_text(encoding="utf8"), notices(),
                                    (ROOT / "extern/source-han-sans/LICENSE.txt").read_text(encoding="utf8")))
        page = (ROOT / "tools/web_player.html").read_text(encoding="utf8")
        page = page.replace("/*ENGINE*/", script.read_text(encoding="utf8").replace("</script", r"<\/script"))
        page = page.replace("/*LICENSE*/", json.dumps(license_text).replace("<", r"\u003c"))
        page = page.replace("/*GAME*/", json.dumps(payload).replace("<", r"\u003c"))
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=output.parent) as stage:
            dest = Path(stage) / "game.html"
            dest.write_text(page, encoding="utf8", newline="\n")
            if force:
                os.replace(dest, output)
            else:
                # Windows 的 rename 不会覆盖刚出现的同名文件。
                if os.name == "nt":
                    dest.rename(output)
                else:
                    os.link(dest, output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cart", required=True, help="出厂卡带 ID、卡带源码目录或 .phos 文件")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--lang", choices=("zh", "en"), default="zh")
    parser.add_argument("--title", default="")
    parser.add_argument("--full-font", action="store_true", help="保留完整中文字体，适合动态文本")
    args = parser.parse_args()
    path = export_web(args.cart, args.out, args.force, title=args.title, lang=args.lang, full_font=args.full_font)
    print(f"{path}   {path.stat().st_size:,} bytes")
