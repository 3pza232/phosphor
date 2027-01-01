"""在仓库根目录验证 Android 导出。仅在显式指定已启动的测试模拟器时部署。"""

import argparse
from io import BytesIO
import os
import secrets
from tempfile import TemporaryDirectory
from pathlib import Path
import subprocess
import time
import zipfile

from export_android import ABIS, ACTIVITY, BUILD, LIB, ROOT, export_android, sdk_paths
from export_game import execute


def release_probe(folder):
    tools, _ = sdk_paths()
    with TemporaryDirectory(dir=folder) as work:
        key = Path(work) / "测试签名.jks"
        env = dict(os.environ, STORE=secrets.token_hex(12), PRIVATE=secrets.token_hex(12))
        subprocess.run(["keytool", "-genkeypair", "-storetype", "JKS", "-keystore", key,
                        "-storepass:env", "STORE", "-keypass:env", "PRIVATE", "-alias", "test",
                        "-keyalg", "RSA", "-keysize", "2048", "-validity", "1", "-dname", "CN=Test Only"],
                       check=True, env=env, capture_output=True)
        apk = folder / "release-test.apk"
        cart = ROOT / "package/devkit/examples/bankshot"
        apk.write_bytes(b"keep")
        for opts in ({}, dict(keystore=key, alias="androiddebugkey", password=env["STORE"]),
                     dict(keystore=key, alias="test", password="bad-secret")):
            try:
                export_android(cart, apk, True, **opts)
                raise AssertionError("invalid signing accepted")
            except ValueError as err:
                assert "bad-secret" not in str(err) and apk.read_bytes() == b"keep"
        export_android(cart, apk, True, keystore=key, alias="test", password=env["STORE"],
                       key_password=env["PRIVATE"], cell=16, app_id="org.example.test",
                       version_code=5, version_name="1.2")
        flags = execute(tools / "aapt2.exe", "dump", "badging", apk)
        assert "application-debuggable" not in flags and "name='org.example.test'" in flags
        assert "versionCode='5'" in flags and "versionName='1.2'" in flags
        assert "CN=Test Only" in execute("java", "-jar", tools / "lib/apksigner.jar", "verify", "--print-certs", apk)
        with zipfile.ZipFile(apk) as archive:
            assert archive.read("assets/cell") == bytes([16])
            assert not any(p.lower().endswith((".jks", ".pfx")) for p in archive.namelist())
        print("Release / separate signing passwords / failed signing preservation OK")


def exercise_player(device):
    """通过实际画面识别右上角暂停键，验证触摸和切后台恢复。"""
    from PIL import Image, ImageChops

    package = "org.phosphor.cart_bankshot"
    adb = ["adb", "-s", device]

    def shell(*args):
        return subprocess.check_output([*adb, "shell", *args], timeout=15).strip()

    def screen():
        data = subprocess.check_output([*adb, "exec-out", "screencap", "-p"], timeout=15)
        return Image.open(BytesIO(data)).convert("RGB")

    def controls(frame):
        # GameView 在横竖屏下都把暂停键放在右侧按键组最上方。按底色定位，避开系统栏和刘海。
        w, h = frame.size
        region = frame.crop((w // 2, 0, w, h // 2))
        color = Image.new("RGB", region.size, (34, 43, 61))
        delta = ImageChops.difference(region, color).point(lambda v: 255 if v else 0)
        mask = delta.convert("L").point(lambda v: 0 if v else 255)
        bounds = mask.getbbox()
        if bounds:
            top = bounds[1]
            strip = mask.crop((0, top, region.width, top + min(w, h) // 40))
            left, _, right, _ = strip.getbbox()
            if right - left > min(w, h) // 12:
                return (w // 2 + (left + right) // 2, top + (right - left) // 5)
        return None

    def wait_frame(label, match):
        deadline = time.monotonic() + 15
        while True:
            frame = screen()
            if match(frame):
                return frame
            if time.monotonic() >= deadline:
                raise AssertionError(f"Android timeout waiting for {label}")
            time.sleep(0.25)

    initial = wait_frame("controls", controls)
    pid = shell("pidof", package)
    assert pid
    x, y = controls(initial)
    button = (x - 20, y - 12, x + 20, y + 12)

    def tap():
        shell("input", "tap", str(x), str(y))

    def label(frame):
        return frame.crop(button).tobytes()

    def is_paused(frame):
        if controls(frame) != (x, y) or label(frame) == label(initial):
            return False
        # 暂停遮罩的中央提示和 A 键同色，仅检查游戏区域。
        w, h = frame.size
        center = frame.crop((w * 2 // 5, h // 4, w * 3 // 5, h * 3 // 5))
        return (112, 244, 202) in center.get_flattened_data()

    tap()
    paused = wait_frame("pause", is_paused)
    shell("input", "keyevent", "KEYCODE_HOME")
    wait_frame("background", lambda f: not controls(f))
    shell("am", "start", "-W", "-n", f"{package}/{ACTIVITY}")
    wait_frame("resume paused", lambda f: is_paused(f) and label(f) == label(paused))
    assert shell("pidof", package) == pid
    tap()
    wait_frame("unpause", lambda f: label(f) == label(initial))
    print("Android touch / pause / background / resume OK", pid.decode())


def run(device):
    out = BUILD / "tests-out/android/bankshot.apk"
    out.parent.mkdir(parents=True, exist_ok=True)
    release_probe(out.parent)
    export_android(ROOT / "package/devkit/examples/bankshot", out, True, mode="debug")
    with zipfile.ZipFile(out) as apk:
        assert apk.testzip() is None
        assert set(apk.namelist()) >= {
            "classes.dex", "AndroidManifest.xml", "assets/game.phos", "assets/font.ttf",
            "assets/font-cn.otf", "assets/OFL.txt", *(f"lib/{abi}/{LIB}" for abi in ABIS)}
        assert apk.read("assets/language") == b"zh" and apk.read("assets/cell") == bytes([8])
    assert "application-debuggable" in execute(sdk_paths()[0] / "aapt2.exe", "dump", "badging", out)
    print(f"APK / signature / alignment / dual ABI OK    {out.stat().st_size:,} bytes")
    if not device:
        return
    if not device.startswith("emulator-") or not device[9:].isdigit():
        raise ValueError("部署测试仅接受 emulator-编号")
    subprocess.run(["android", "run", "--device", device, "--apks", out,
                    "--activity", ACTIVITY], check=True, timeout=120)
    exercise_player(device)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", help="可选。安装或更新测试模拟器上的折光航道调试包")
    run(parser.parse_args().device)
