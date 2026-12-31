"""将一张卡带打包成独立的 Windows 游戏 ZIP 或单个 EXE。在仓库根运行。"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import zipfile

from export_options import add_build_mode, add_resolution, check_key, signing_options, validate_cell
from game_resources import embed, icons

from product_paths import BIN as BUILD, ROOT, INSTALLED, CONTENT, WORK, OFL, player_path

OUT = WORK / "exports"


def sign_windows(exe, key, password):
    # 不导入证书到用户证书库。只给已嵌入资源的临时副本签名，ZIP 随后收录该副本。
    import base64
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = """
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [Text.UTF8Encoding]::new($false)
$info = [Console]::ReadLine() | ConvertFrom-Json
$cert = [Security.Cryptography.X509Certificates.X509Certificate2]::new($info.key, $info.secret)
try {
    if (!$cert.HasPrivateKey) { exit 2 }
    $s = Set-AuthenticodeSignature -LiteralPath $info.exe -Certificate $cert -HashAlgorithm SHA256 -IncludeChain NotRoot
    if ($s.SignerCertificate.Thumbprint -ne $cert.Thumbprint -or $s.Status -notin 'Valid','NotTrusted','UnknownError') { exit 3 }
    $check = Get-AuthenticodeSignature -LiteralPath $info.exe
    if ($check.SignerCertificate.Thumbprint -ne $cert.Thumbprint -or $check.Status -in 'HashMismatch','NotSigned') { exit 4 }
} finally { $cert.Dispose() }
"""
    command = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    result = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-EncodedCommand", command],
                            input=(json.dumps(dict(key=str(key), exe=str(exe), secret=password)) + "\n").encode(),
                            capture_output=True, timeout=90, creationflags=subprocess.CREATE_NO_WINDOW,
                            cwd=shell.parent, env=dict(os.environ, PSModulePath=str(shell.parent / "Modules")))
    if result.returncode:
        raise ValueError("Windows 签名失败，请检查 PFX 密码和代码签名证书的私钥、用途及有效期")


def export_folder(source, target):
    """从原项目定位产物。单独传入 .phos 时使用文件所在目录。"""
    project = source if source.is_dir() else source.parent
    folder = {"exe": "windows", "zip": "windows", "apk": "android"}.get(target, target)
    path = project.resolve() / "build" / folder
    if path.resolve() != path or path.resolve().parent.name != "build":
        raise ValueError(f"导出目录被重定向，请检查 {path}")
    return path


def check_destination(source, output):
    # 项目内仅允许打包器明确排除的根 build 下的文件。
    dest = output.resolve()
    if dest == source or (source in dest.parents and (source / "build" not in dest.parents or
                                                      dest.relative_to(source).parts[0] != "build")):
        raise ValueError("请导出到项目 build/ 下或项目外")


def execute(*args, cwd=BUILD):
    proc = subprocess.run(args, cwd=cwd, timeout=60, capture_output=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                          text=True, encoding="utf8", errors="replace")
    if proc.returncode:
        raise RuntimeError(f"{args[0]} 退出码 {proc.returncode}\n{proc.stderr or proc.stdout}")
    return proc.stdout


def notices():
    if INSTALLED:
        return (ROOT / "licenses/runtime.txt").read_text(encoding="utf8")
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
    texts.append(OFL.read_text(encoding="utf8"))
    return "\n\n".join(texts)


def pack_cart(cli, source, cart):
    if source.is_dir():
        execute(cli, "--pack", source, "--out", cart)
    elif source.suffix.lower() == ".phos":
        shutil.copyfile(source, cart)
    else:
        raise ValueError("请提供卡带源码目录或 .phos 文件")
    return json.loads(execute(cli, "--check-cart", cart, "--json"))["id"]


def publish(package, output, force):
    """先在目标卷写完整文件，再原子发布。没有覆盖授权时也防止并发替换。"""
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as staging:
        final = Path(staging) / output.name
        shutil.copyfile(package, final)
        if force:
            os.replace(final, output)
        elif os.name == "nt":
            final.rename(output)
        else:
            os.link(final, output)
    return output


def export_game(source, output=None, force=False, *, single=False, title="", icon=None,
                cell=12, lang="zh", fullscreen=False, runtime=BUILD, mode="release",
                keystore=None, password=""):
    if mode not in ("release", "debug"):
        raise ValueError("未知 Windows 构建模式")
    validate_cell(cell)
    if lang not in ("zh", "en") or len(title) > 128 or "\0" in title:
        raise ValueError("启动参数不合法，请检查字号、语言和标题")
    config = dict(title=title, cell=cell, lang=lang, fullscreen=fullscreen, custom_icon=bool(icon))
    source = Path(source)
    if not source.exists() and len(source.parts) == 1:
        source = CONTENT / "carts" / source
    source = source.resolve(strict=True)
    cli = runtime / "phosphor-cli.exe"
    key = check_key(source, keystore, (".pfx", ".p12")) if keystore else None
    player = player_path(runtime) if mode == "release" else runtime / "phosphor-player-debug.exe"
    if not player.is_file() or not cli.is_file():
        raise RuntimeError("请先运行 cmake --preset dev 和 cmake --build --preset dev")
    info = json.loads(execute(cli, "--check-cart", source, "--json"))
    name = info["id"]
    if not name or not all(c in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in name):
        raise ValueError("无效卡带 ID")
    if name in {"aux", "prn", "con", "nul", *(f"{p}{n}" for p in ("com", "lpt") for n in range(10))}:
        name = "game-" + name
    suffix = ".exe" if single else ".zip"
    tag = "-debug" if mode == "debug" else ""
    output = Path(output).absolute() if output else export_folder(source, "exe") / f"{name}-win64{tag}{suffix}"
    check_destination(source, output)
    if output.suffix.lower() != suffix or output.resolve() in (cli, player_path(runtime), runtime / "phosphor-player-debug.exe"):
        raise ValueError(f"请指定独立 {suffix} 文件")
    if output.exists() and not force:
        raise FileExistsError(f"{output} 已存在，如需替换请指定 --force")
    output.parent.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as scratch:
        tmp = Path(scratch)
        cart = tmp / "game.phos"
        pack_cart(cli, source, cart)
        # 先在独立存档下试跑实际要交付的卡带，捕获缺少模块或素材等加载错误。
        execute(player, "--cart", cart, "--headless", "--frames", "3",
                "--save-dir", tmp / "saves", "--report", tmp / "state.json")
        state = json.loads((tmp / "state.json").read_text(encoding="utf8"))
        if state.get("build_mode", "release") != mode:
            raise RuntimeError("Player 与构建模式不匹配，请重新构建运行库")
        exe = tmp / (name + ".exe")
        shutil.copyfile(player, exe)
        font_dir = (CONTENT if runtime == BUILD else runtime) / "theme/font/default"
        default_icon = CONTENT / "theme/icon/phos_icon.jpg"
        png, ico = icons(icon or default_icon)
        license_file = ROOT / "LICENSE"
        if single:
            embed(exe, config, ico if icon else None, {
                210: cart.read_bytes(), 211: (font_dir / "font.ttf").read_bytes(),
                212: (font_dir / "font-cn.otf").read_bytes(), 213: png,
                215: license_file.read_bytes() + b"\n\n" + notices().encode("utf8"),
            })
            if key:
                sign_windows(exe, key, password)
            # 移走外置卡带再验证，防止意外从同目录加载成功。
            cart.rename(tmp / "packed.phos")
            execute(exe, "--headless", "--frames", "3", "--save-dir", tmp / "embedded-saves",
                    "--report", tmp / "embedded.json", cwd=tmp)
            actual = json.loads((tmp / "embedded.json").read_text(encoding="utf8"))
            if actual.get("cell") != cell or actual.get("language") != lang:
                raise RuntimeError("内嵌启动配置校验失败")
            package = exe
        else:
            if icon or title or cell != 12 or lang != "zh" or fullscreen:
                embed(exe, config, ico if icon else None)
            if key:
                sign_windows(exe, key, password)
            package = tmp / "output.zip"
            with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                z.write(exe, f"{name}/{name}.exe")
                z.write(cart, f"{name}/game.phos")
                z.write(license_file, f"{name}/LICENSE")
                for font in ("font.ttf", "font-cn.otf"):
                    z.write(font_dir / font, f"{name}/theme/font/default/{font}")
                if icon:
                    z.writestr(f"{name}/theme/icon/game.png", png)
                else:
                    z.write(default_icon, f"{name}/theme/icon/phos_icon.jpg")
                z.writestr(f"{name}/NOTICE.txt", notices())
                z.writestr(f"{name}/README.txt", (
                    f"{title or state['title']}\n\n完整解压后运行 {name}.exe。请保留 game.phos 和 theme 目录。\n"
                    "Esc 暂停或继续（游戏接管 Esc 时按游戏定义）。F2 静音，F12 截图。\n"
                    "存档位于 saves，截图位于 screenshots。更新游戏前请保留自己的存档。\n"
                    f"\nExtract all files, then run {name}.exe. Keep game.phos and theme together.\n"
                    "Esc pauses unless captured by the game. F2 toggles sound. F12 saves screenshots.\n"
                    "Keep your saves folder when updating.\n").encode("utf-8-sig"))
            with zipfile.ZipFile(package) as z:
                if z.testzip() is not None:
                    raise RuntimeError("ZIP 校验失败")
        return publish(package, output, force)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cart", required=True, help="出厂卡带 ID、源码目录或 .phos")
    parser.add_argument("--out", type=Path, help="输出位置，默认项目 build/windows/")
    parser.add_argument("--force", action="store_true", help="替换已有输出")
    parser.add_argument("--single", action="store_true", help="生成单个 Windows EXE")
    parser.add_argument("--title", default="", help="游戏窗口标题")
    parser.add_argument("--icon", type=Path, help="自定义图标 PNG、JPG 或 ICO")
    add_resolution(parser, 12)
    add_build_mode(parser)
    parser.add_argument("--lang", choices=("zh", "en"), default="zh")
    parser.add_argument("--fullscreen", action="store_true")
    options = parser.parse_args()
    try:
        print(export_game(options.cart, options.out, options.force, single=options.single,
                          title=options.title, icon=options.icon, cell=options.cell,
                          lang=options.lang, fullscreen=options.fullscreen, **signing_options(options)))
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"导出失败，{error}\n")
