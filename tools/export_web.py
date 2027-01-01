"""把卡带和 WebAssembly 运行库打包成可离线打开的单个 HTML。"""

import argparse
import base64
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from urllib.parse import parse_qs, urlsplit
from tempfile import TemporaryDirectory
import zipfile
import zlib

from export_options import add_resolution, validate_cell
from product_paths import CONTENT, INSTALLED, SDK
from export_game import ROOT, BUILD, OUT, check_destination, execute, export_folder, notices, pack_cart, publish

AD_LIMIT = 5_000_000
TARGETS = {"web": ".html", "google": ".zip", "applovin": ".html"}
RUNTIME = (SDK if INSTALLED else BUILD) / "web"
FONTS = CONTENT / "theme/font/default"
FONT_FALLBACK = "未找到可用的 fontTools，将保留完整中文字体，导出文件会增大"


def font_tools():
    """按需检查裁剪能力，供 Web、Android 和导出面板共用。"""
    try:
        from fontTools import subset
        from fontTools.ttLib import TTFont
    except ImportError:
        return None
    return subset, TTFont


def chinese_font(cart, full):
    path = FONTS / "font-cn.otf"
    if full:
        return path.read_bytes()
    tools = font_tools()
    if not tools:
        print(FONT_FALLBACK, file=sys.stderr)
        return path.read_bytes()
    subset, TTFont = tools

    chars = set(range(32, 127))
    # plot / pixels 与 UI 在运行时组合方块和边框，Lua 源文件未必含有这些字形。
    chars.update(range(0x2500, 0x25A0))
    chars.update(map(ord, "▴▸▾◂▲▼◀▶←↑→↓…，。！？：、—·×÷±°★☆●○□■◆◇✓✕♥�"))
    remaining = 16 << 20
    with zipfile.ZipFile(cart) as archive:
        for entry in archive.infolist():
            if Path(entry.filename).suffix.lower() in (".lua", ".txt", ".map", ".json", ".csv"):
                remaining -= entry.file_size
                if remaining < 0:
                    print("待扫描文本超过 16 MiB，将保留完整中文字体", file=sys.stderr)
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


def export_web(source, output=None, force=False, *, title="", lang="zh", full_font=False,
               runtime=BUILD, target="web", store_url="", sizes=None, cell=8):
    validate_cell(cell)
    store_url = store_url.strip()
    if target not in TARGETS:
        raise ValueError("未知网页导出目标")
    if target == "applovin" and store_url:
        link = urlsplit(store_url)
        google = (link.netloc == "play.google.com" and link.path == "/store/apps/details"
                  and parse_qs(link.query).get("id"))
        apple = link.netloc == "apps.apple.com" and re.search(r"/app/(?:[^/]+/)?id\d+/?$", link.path)
        if (link.scheme != "https" or not (apple or google) or len(store_url) > 2048
                or any(ch.isspace() or ord(ch) < 32 for ch in store_url)):
            raise ValueError("AppLovin 需要完整的 Google Play 或 App Store HTTPS 商品链接")
    elif store_url:
        raise ValueError("只有 AppLovin 可指定商店链接")
    if lang not in ("zh", "en") or len(title) > 128 or "\0" in title:
        raise ValueError("请检查标题和默认语言")
    script = RUNTIME / "phosphor-web.js"
    wasm = script.with_suffix(".wasm")
    if not script.is_file() or not wasm.is_file():
        raise RuntimeError("未找到 Web 运行库，请先按 docs/engine/export-targets.md 构建")
    source = Path(source)
    if not source.exists() and len(source.parts) == 1:
        source = CONTENT / "carts" / source
    source = source.resolve(strict=True)
    cli = runtime / "phosphor-cli.exe"
    if not source.is_dir() and source.suffix.lower() != ".phos":
        raise ValueError("请提供卡带源码目录或 .phos 文件")
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as scratch:
        cart = Path(scratch) / "game.phos"
        name = pack_cart(cli, source, cart)
        if not re.fullmatch("[a-z0-9-]+", name):
            raise ValueError("无效卡带 ID")
        suffix = TARGETS[target]
        output = Path(output).absolute() if output else export_folder(source, target) / f"{name}-{target}{suffix}"
        check_destination(source, output)
        if output.suffix.lower() != suffix:
            raise ValueError(f"请指定独立 {suffix} 文件")
        if output.exists() and not force:
            raise FileExistsError(f"{output} 已存在，如需替换请指定 --force")
        poster = ""
        if target != "web":
            # 在离线播放器中预先绘制封面。广告实例在用户点按前不加载卡带、不走时钟。
            shot = Path(scratch) / "poster.png"
            execute(runtime / "phosphor-player.exe", "--cart", cart, "--headless", "--offline", "--mute",
                    "--lang", lang, "--frames", "30", "--cell", str(cell), "--screenshot", shot,
                    "--save-dir", Path(scratch) / "saves")
            poster = base64.b64encode(shot.read_bytes()).decode("ascii")
        payload = dict(id=name, cell=cell, title=title, lang=lang, target=target, store=store_url,
                       poster=poster, wasm=encode(wasm.read_bytes()),
                       cart=encode(cart.read_bytes()), font=encode((FONTS / "font.ttf").read_bytes()),
                       cjk=encode(chinese_font(cart, full_font)))
        license_text = "\n\n".join(((ROOT / "LICENSE").read_text(encoding="utf8"), notices()))
        page = (RUNTIME / "web_player.html" if INSTALLED else ROOT / "tools/web_player.html").read_text(encoding="utf8")
        if target == "google":
            page = page.replace("<!--ORIENTATION-->", '<meta name="ad.orientation" content="portrait,landscape">')
        if target != "applovin":
            page = re.sub(r"// BEGIN MRAID.*?// END MRAID", "", page, flags=re.S)
        if target != "web":
            # 广告只使用虚拟文件系统，不访问浏览器本地存储。
            page = re.sub(r"// BEGIN STORAGE.*?// END STORAGE", "", page, flags=re.S)
            page = page.replace("const persistent = await saves(M.FS);", "const persistent = () => false;")
        page = page.replace("/*ENGINE*/", script.read_text(encoding="utf8").replace("</script", r"<\/script"))
        page = page.replace("/*LICENSE*/", json.dumps(license_text).replace("<", r"\u003c"))
        page = page.replace("/*GAME*/", json.dumps(payload).replace("<", r"\u003c"))
        dest = Path(scratch) / "game.html"
        dest.write_text(page, encoding="utf8", newline="\n")
        html_size = dest.stat().st_size
        if target == "google":
            archive = Path(scratch) / "ad.zip"
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
                z.write(dest, "index.html")
            dest = archive
        size = dest.stat().st_size
        parts = {key: len(payload[key]) for key in ("wasm", "cart", "font", "cjk", "poster")}
        parts["player"] = html_size - sum(parts.values())
        if sizes is not None:
            sizes.update(parts, html=html_size, output=size)
        if target != "web" and size > AD_LIMIT:
            raise ValueError(f"试玩广告 {size:,} 字节，超过 {AD_LIMIT:,} 字节限制。"
                             f"内嵌卡带 {parts['cart']:,} 字节，中文字体 {parts['cjk']:,} 字节。"
                             "请精简素材或安装 fontTools 并关闭完整字体。")
        return publish(dest, output, force)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    add_resolution(parser, 8)
    parser.add_argument("--cart", required=True, help="出厂卡带 ID、卡带源码目录或 .phos 文件")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--lang", choices=("zh", "en"), default="zh")
    parser.add_argument("--title", default="")
    parser.add_argument("--full-font", action="store_true", help="保留完整中文字体，适合动态文本")
    parser.add_argument("--target", choices=TARGETS, default="web")
    parser.add_argument("--store-url", default="", help="AppLovin 可选，留空隐藏下载按钮")
    args = parser.parse_args()
    sizes = {}
    try:
        path = export_web(args.cart, args.out, args.force, title=args.title, lang=args.lang,
                          full_font=args.full_font, target=args.target, store_url=args.store_url, sizes=sizes, cell=args.cell)
    except (OSError, ValueError, RuntimeError) as err:
        parser.error(str(err))
    print(json.dumps(sizes))
    print(f"{path}   {path.stat().st_size:,} bytes")
