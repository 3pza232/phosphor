"""在仓库根目录验证 Android 导出。仅在显式指定已启动的测试模拟器时部署。"""

import argparse
import subprocess
import zipfile

from export_android import ABIS, ACTIVITY, BUILD, LIB, ROOT, export_android


def run(device):
    out = BUILD / "tests-out/android/bankshot.apk"
    export_android(ROOT / "package/devkit/examples/bankshot", out, True)
    with zipfile.ZipFile(out) as apk:
        assert apk.testzip() is None
        assert set(apk.namelist()) >= {
            "classes.dex", "AndroidManifest.xml", "assets/game.phos", "assets/font.ttf",
            "assets/font-cn.otf", "assets/OFL.txt", *(f"lib/{abi}/{LIB}" for abi in ABIS)}
        assert apk.read("assets/language") == b"zh"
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
