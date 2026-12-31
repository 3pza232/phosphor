"""在仓库根目录验证 Android 导出。仅在显式指定已启动的测试模拟器时部署。"""

import argparse
import os
import secrets
from tempfile import TemporaryDirectory
from pathlib import Path
import subprocess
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
    adb = ["adb", "-s", device, "shell"]
    subprocess.run([*adb, "sleep", "2"], check=True, timeout=10)
    pid = subprocess.check_output([*adb, "pidof", "org.phosphor.cart_bankshot"], timeout=10)
    assert pid.strip()
    print("Android process started", pid.decode().strip())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", help="可选。安装或更新测试模拟器上的折光航道调试包")
    run(parser.parse_args().device)
