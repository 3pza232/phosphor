"""打包原生 Android 试玩 APK。在仓库根执行，使用本地调试签名。"""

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


def sign(tools, exe, tmp):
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
    aligned = tmp / "aligned.apk"
    execute(tools / ("zipalign"+exe), "-P", "16", "4", tmp / "app.apk", aligned)
    signer = ["java", "-jar", tools / "lib/apksigner.jar"]
    apk = tmp / "signed.apk"
    execute(*signer, "sign", "--ks", key, "--ks-pass", "pass:android", "--ks-key-alias",
            "androiddebugkey", "--out", apk, aligned)
    execute(*signer, "verify", apk)
    execute(tools / ("zipalign"+exe), "-c", "-P", "16", "4", apk)
    return apk


def package(tmp, cart, app_id, title, lang, full_font, icon):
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
    package="{app_id}" android:versionCode="1" android:versionName="1.0-debug">
  <uses-sdk android:minSdkVersion="26" android:targetSdkVersion="35"/>
  <application android:label="@string/app_name" android:icon="@drawable/icon"
      android:allowBackup="false" android:extractNativeLibs="true" android:debuggable="true"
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
    execute("javac", "-encoding", "UTF-8", "-source", "8", "-target", "8", "-bootclasspath",
            os.pathsep.join((str(platform), str(tools / "core-lambda-stubs.jar"))),
            "-d", classes, ANDROID / "GameActivity.java" if INSTALLED else ROOT / "src/android/GameActivity.java")
    execute("java", "-cp", tools / "lib/d8.jar", "com.android.tools.r8.D8", "--min-api", "26",
            "--lib", platform, "--output", tmp, *classes.rglob("*.class"))
    with zipfile.ZipFile(archive, "a", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(tmp / "classes.dex", "classes.dex")
        z.write(cart, "assets/game.phos")
        z.write(FONTS / "font.ttf", "assets/font.ttf")
        z.writestr("assets/font-cn.otf", chinese_font(cart, full_font))
        z.writestr("assets/language", lang)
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
    return sign(tools, exe, tmp)


def export_android(source, output=None, force=False, *, title="", lang="zh", icon=None,
                   full_font=False, runtime=BUILD):
    if lang not in ("zh", "en") or len(title) > 128 or "\0" in title:
        raise ValueError("请检查标题和默认语言")
    if not all((ANDROID / abi / LIB).is_file() for abi in ABIS):
        raise RuntimeError("请先按 docs/engine/export-targets.md 构建 Android 双架构运行库")
    source = Path(source)
    if not source.exists() and len(source.parts) == 1:
        source = CONTENT / "carts" / source
    source = source.resolve(strict=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as scratch:
        tmp = Path(scratch)
        cart = tmp / "game.phos"
        name = pack_cart(runtime / "phosphor-cli.exe", source, cart)
        if not re.fullmatch("[a-z0-9-]+", name):
            raise ValueError("无效卡带 ID")
        output = Path(output).absolute() if output else export_folder(source, "android") / f"{name}-debug.apk"
        check_destination(source, output)
        if output.suffix.lower() != ".apk":
            raise ValueError("请指定 .apk 文件")
        if output.exists() and not force:
            raise FileExistsError(f"{output} 已存在，如需替换请指定 --force")
        report = tmp / "state.json"
        execute(runtime / "phosphor-player.exe", "--cart", cart, "--headless", "--mute", "--offline",
                "--lang", lang, "--frames", "3", "--save-dir", tmp / "saves", "--report", report)
        title = title or json.loads(report.read_text(encoding="utf8"))["title"] or name
        app_id = "org.phosphor.cart_" + name.replace("-", "_")
        apk = package(tmp, cart, app_id, title, lang, full_font, icon)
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
    args = parser.parse_args()
    try:
        path = export_android(args.cart, args.out, args.force, lang=args.lang, icon=args.icon,
                              title=args.title, full_font=args.full_font)
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as err:
        parser.error(str(err))
    print(f"{path}   {path.stat().st_size:,} bytes")
