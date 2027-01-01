"""导出双架构 Android APK。默认 Release 需提供签名文件与别名。"""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape
import zipfile

from product_paths import CONTENT, INSTALLED, SDK, DATA, OFL
from export_options import add_android_options, add_build_mode, add_resolution, check_key, signing_options, validate_cell
from export_game import ROOT, BUILD, OUT, check_destination, execute, export_folder, icons, notices, pack_cart, publish
from export_web import chinese_font, FONTS

ANDROID = (SDK if INSTALLED else BUILD) / "android"
ABIS = ("arm64-v8a", "x86_64")
LIB = "libphosphor-android.so"
ACTIVITY = "org.phosphor.player.GameActivity"


def sdk_paths():
    sdk = Path(os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or "")
    versions = [p for p in (sdk / "build-tools").glob("*") if re.fullmatch(r"\d+\.\d+\.\d+", p.name)]
    tools = max(versions, key=lambda p: tuple(map(int, p.name.split("."))), default=None)
    platform = sdk / "platforms/android-35/android.jar"
    if not tools or int(tools.name.split(".")[0]) < 35 or not platform.is_file():
        raise RuntimeError("请设置 ANDROID_HOME，安装 SDK Platform 35 和 Build Tools 35+")
    if not all(shutil.which(tool) for tool in ("java", "javac", "keytool")):
        raise RuntimeError("请将 JDK 17 的 bin 目录加入 PATH")
    return tools, platform


def debug_key(tmp):
    # 仅用于开发包。同一构建目录复用调试证书，更新安装时可保留存档。
    key = (DATA / "android" if INSTALLED else ANDROID) / "debug.jks"
    key.parent.mkdir(parents=True, exist_ok=True)
    if not key.exists():
        created = tmp / "debug.jks"
        execute("keytool", "-genkeypair", "-storetype", "JKS", "-keystore", created,
                "-alias", "androiddebugkey", "-storepass", "android", "-keypass", "android",
                "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
                "-dname", "CN=Android Debug,O=Android,C=US")
        try:
            os.link(created, key)
        except FileExistsError:
            pass
    return key


def sign(tools, exe, tmp, key, alias, password, key_password):
    aligned = tmp / "aligned.apk"
    execute(tools / ("zipalign"+exe), "-P", "16", "4", tmp / "app.apk", aligned)
    signer = ["java", "-Dfile.encoding=UTF-8", "-jar", tools / "lib/apksigner.jar"]
    apk = tmp / "signed.apk"
    if key is None:
        key, alias, password = debug_key(tmp), "androiddebugkey", "android"
    # apksigner 同一输入流先读库密码再读私钥密码。不要把密码写入参数、临时文件或错误信息。
    command = [*signer, "sign", "--ks", key, "--ks-pass", "stdin", "--ks-key-alias", alias,
               "--key-pass", "stdin", "--out", apk, aligned]
    secrets = (password + "\n" + (key_password or password) + "\n").encode("utf8")
    proc = subprocess.run(command, input=secrets, capture_output=True, timeout=90,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proc.returncode:
        raise ValueError("APK 签名失败，请检查密钥库、别名、库密码与私钥密码")
    execute(*signer, "verify", apk)
    execute(tools / ("zipalign"+exe), "-c", "-P", "16", "4", apk)
    return apk


def package(tmp, cart, app_id, title, lang, full_font, icon, cell, mode, signing, code, version):
    debug = mode == "debug"
    tools, platform = sdk_paths()
    exe = ".exe" if os.name == "nt" else ""
    aapt = tools / ("aapt2"+exe)
    res = tmp / "res"
    for folder in ("values", "drawable"):
        (res / folder).mkdir(parents=True)
    (res / "drawable/icon.png").write_bytes(icons(icon or CONTENT / "theme/icon/phos_icon.jpg")[0])
    label = escape(json.dumps(title, ensure_ascii=False))
    (res / "values/strings.xml").write_text(
        f'<resources><string name="app_name" formatted="false">{label}</string></resources>', encoding="utf8")
    manifest = tmp / "AndroidManifest.xml"
    manifest.write_text(f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{app_id}" android:versionCode="{code}" android:versionName="{version}">
  <uses-sdk android:minSdkVersion="26" android:targetSdkVersion="35"/>
  <application android:label="@string/app_name" android:icon="@drawable/icon"
      android:allowBackup="false" android:extractNativeLibs="true" android:debuggable="{str(debug).lower()}"
      android:theme="@android:style/Theme.Material.NoActionBar">
    <activity android:name="{ACTIVITY}" android:exported="true" android:launchMode="singleTop"
        android:configChanges="keyboardHidden|orientation|screenSize|smallestScreenSize|screenLayout">
      <intent-filter>
        <action android:name="android.intent.action.MAIN"/>
        <category android:name="android.intent.category.LAUNCHER"/>
      </intent-filter>
    </activity>
  </application>
</manifest>""", encoding="utf8")
    compiled = tmp / "resources.zip"
    archive = tmp / "app.apk"
    execute(aapt, "compile", "--dir", res, "-o", compiled)
    execute(aapt, "link", "-o", archive, "-I", platform, "--manifest", manifest, compiled)
    classes = tmp / "classes"
    classes.mkdir()
    execute("javac", "-g" if debug else "-g:none", "-encoding", "UTF-8", "-source", "8", "-target", "8", "-bootclasspath",
            os.pathsep.join((str(platform), str(tools / "core-lambda-stubs.jar"))),
            "-d", classes, ANDROID / "GameActivity.java" if INSTALLED else ROOT / "src/android/GameActivity.java")
    execute("java", "-cp", tools / "lib/d8.jar", "com.android.tools.r8.D8",
            "--debug" if debug else "--release", "--min-api", "26",
            "--lib", platform, "--output", tmp, *classes.rglob("*.class"))
    with zipfile.ZipFile(archive, "a", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(tmp / "classes.dex", "classes.dex")
        z.write(cart, "assets/game.phos")
        z.write(FONTS / "font.ttf", "assets/font.ttf")
        z.writestr("assets/font-cn.otf", chinese_font(cart, full_font))
        z.writestr("assets/language", lang)
        z.writestr("assets/cell", bytes([cell]))
        z.write(ROOT / "LICENSE", "assets/LICENSE")
        z.write(OFL, "assets/OFL.txt")
        z.writestr("assets/NOTICE.txt", notices())
        for abi in ABIS:
            folder = ANDROID / abi
            if INSTALLED:
                z.write(folder / LIB, f"lib/{abi}/{LIB}")
                continue
            cache = (folder / "CMakeCache.txt").read_text(encoding="utf8")
            strip = re.search(r"^CMAKE_STRIP:FILEPATH=(.+)$", cache, re.MULTILINE)
            if not strip:
                raise RuntimeError(f"请重新构建 {abi} 运行库")
            small = tmp / (abi + ".so")
            execute(strip.group(1), "--strip-unneeded", "-o", small, folder / LIB)
            z.write(small, f"lib/{abi}/{LIB}")
    return sign(tools, exe, tmp, *signing)


def validate_identity(app_id, version_code, version_name):
    if app_id and (len(app_id) > 150 or not re.fullmatch(r"[a-zA-Z][\w]*(?:\.[a-zA-Z][\w]*)+", app_id, re.ASCII)):
        raise ValueError("Android 包名至少两段，每段以英文字母开头，仅含字母、数字、下划线")
    if not 1 <= version_code <= 2100000000 or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.+_-]{0,63}", version_name):
        raise ValueError("请检查 Android 版本号与版本名称")


def export_android(source, output=None, force=False, *, title="", lang="zh", icon=None,
                   full_font=False, runtime=BUILD, cell=8, mode="release", keystore=None,
                   alias="", password="", key_password="", app_id="", version_code=1, version_name="1.0"):
    validate_cell(cell)
    if mode not in ("release", "debug"):
        raise ValueError("未知 Android 构建模式")
    validate_identity(app_id, version_code, version_name)
    if not keystore and (mode == "release" or alias or password or key_password):
        raise ValueError("Release APK 需要签名文件和别名。临时试玩请选 Debug。")
    if keystore and (not alias.strip() or not password or any(c in password + key_password for c in "\r\n")):
        raise ValueError("请填写签名别名及密钥库密码，密码不能换行")
    if mode == "release" and alias.strip().lower() == "androiddebugkey":
        raise ValueError("Release 不能使用 Android 调试签名")
    if lang not in ("zh", "en") or len(title) > 128 or "\0" in title:
        raise ValueError("请检查标题和默认语言")
    if not all((ANDROID / abi / LIB).is_file() for abi in ABIS):
        raise RuntimeError("请先按 docs/engine/export-targets.md 构建 Android 双架构运行库")
    source = Path(source)
    if not source.exists() and len(source.parts) == 1:
        source = CONTENT / "carts" / source
    source = source.resolve(strict=True)
    key = check_key(source, keystore, (".jks", ".keystore", ".p12", ".pfx")) if keystore else None
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as scratch:
        tmp = Path(scratch)
        cart = tmp / "game.phos"
        name = pack_cart(runtime / "phosphor-cli.exe", source, cart)
        if not re.fullmatch("[a-z0-9-]+", name):
            raise ValueError("无效卡带 ID")
        output = Path(output).absolute() if output else export_folder(source, "android") / f"{name}-{mode}.apk"
        check_destination(source, output)
        if output.suffix.lower() != ".apk":
            raise ValueError("请指定 .apk 文件")
        if output.exists() and not force:
            raise FileExistsError(f"{output} 已存在，如需替换请指定 --force")
        report = tmp / "state.json"
        execute(runtime / "phosphor-player.exe", "--cart", cart, "--headless", "--mute", "--offline",
                "--lang", lang, "--frames", "3", "--save-dir", tmp / "saves", "--report", report)
        title = title or json.loads(report.read_text(encoding="utf8"))["title"] or name
        # 旧调试包仍可覆盖安装。正式包另用独立 ID，避免两把不同的密钥互相阻塞。
        prefix = "org.phosphor.cart_" if mode == "debug" else "org.phosphor.game_"
        app_id = app_id or prefix + name.replace("-", "_")
        apk = package(tmp, cart, app_id, title, lang, full_font, icon, cell, mode,
                      (key, alias.strip(), password, key_password), version_code,
                      version_name + ("-debug" if mode == "debug" else ""))
        return publish(apk, output, force)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cart", required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--lang", choices=("zh","en"), default="zh")
    parser.add_argument("--icon", type=Path)
    parser.add_argument("--title", default="")
    parser.add_argument("--full-font", action="store_true")
    add_resolution(parser, 8)
    add_build_mode(parser)
    add_android_options(parser)
    args = parser.parse_args()
    try:
        path = export_android(args.cart, args.out, args.force, lang=args.lang, icon=args.icon,
                              title=args.title, full_font=args.full_font, cell=args.cell,
                              **signing_options(args, android=True))
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as err:
        parser.error(str(err))
    print(f"{path}   {path.stat().st_size:,} bytes")
