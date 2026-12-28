"""从源码检查单卡，也可用 --template 验收建卡流程。所有试包与截图放在 tests-out。"""

import argparse
import json
import os
import re
import subprocess
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from phos import DEFAULT_CONFIG, Host


ROOT = Path(__file__).resolve().parents[1]


def cli(*args):
    subprocess.run(["./phosphor-shell.exe", *args], check=True, timeout=30)


def check_template(host):
    def state():
        return host.state()["debug"]

    assert state()["mode"] == "ready"
    host.key("right")
    host.key("a")
    assert state()["score"] == 1
    host.key("start")
    paused = state()
    host.step(210)
    assert paused["paused"] and state() == paused
    host.key("start")
    for _ in range(4):
        s = state()
        dx = s["target"] - s["pos"]
        for _ in range(abs(dx)):
            host.key("right" if dx > 0 else "left")
        host.key("a")
    assert state()["mode"] == "won"
    host.key("a")
    for _ in range(3):
        host.key("a")
    assert state()["mode"] == "lost"
    host.key("a")
    assert state()["mode"] == "ready" and state()["lives"] == 3
    host.key("a")
    host.step(185)
    assert state()["lives"] == 1
    host.send("cart.reload")
    host.step(10)
    assert state()["mode"] == "ready"


def verify(source, out, args):
    packed = out / (source.name + ".phos")
    cli("--check-cart", source)
    cli("--pack", source, "--out", packed)
    cli("--check-cart", packed)
    with zipfile.ZipFile(packed) as archive:
        assert not any("dev" in Path(name).parts[:-1] for name in archive.namelist())
    for variant, path, skin, language in (
        ("source", source, "default", "zh"),
        ("packed", packed, "inkstone", "en"),
    ):
        config = out / (variant + ".json")
        theme = dict(DEFAULT_CONFIG["theme"], skin=skin, language=language)
        config.write_text(json.dumps(dict(DEFAULT_CONFIG, theme=theme)), encoding="utf-8")
        with Host(cart=path.as_posix(), config=str(config), log_path=str(out / (variant + ".log")),
                  extra=("--seed", "4")) as host:
            host.step(40)
            for key in args.keys:
                host.key(key)
            result = host.state()
            debug = result.get("debug") or {}
            if result.get("mode") != "PLAYING":
                raise RuntimeError(f"{variant}: {result.get('error') or result.get('mode')}")
            if args.expect and debug.get("mode") != args.expect:
                raise RuntimeError(f"{variant}: expected debug.mode={args.expect}, got {debug.get('mode')}")
            host.send("screenshot", path=(out / (variant + ".png")).as_posix())
            if args.template:
                check_template(host)
            print(f"{variant} {skin}/{language} OK")
    print(out.resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--cart", help="package/carts 下的卡带 id")
    target.add_argument("--template", action="store_true", help="从空目录建卡并验证玩法")
    parser.add_argument("--keys", nargs="+", default=[], help="依次按下的虚拟键")
    parser.add_argument("--expect", help="按键后预期的 debug.mode")
    args = parser.parse_args()
    if args.template and (args.keys or args.expect):
        parser.error("--template 自带固定的输入序列")
    if args.cart and not re.fullmatch(r"[a-z0-9-]{1,64}", args.cart):
        parser.error("无效的卡带 id")
    if not Path("phosphor-shell.exe").is_file():
        os.chdir(ROOT / "build")
    out = Path("tests-out/cart-verify") / (args.cart or "template")
    out.mkdir(parents=True, exist_ok=True)
    if args.template:
        with TemporaryDirectory(dir=out) as tmp:
            source = Path(tmp) / "signal"
            cli("--new", source, "--name", "Signal")
            assert (source / "dev/DESIGN.md").is_file()
            (source / "dev/local.lua").write_text("not valid lua!", encoding="utf-8")
            verify(source, out, args)
            # 即使模块未被 require，静态检查也要报告具体文件与行号。
            (source / "broken.lua").write_text("-- fixture\nlocal = 1", encoding="utf-8")
            bad = subprocess.run(["./phosphor-shell.exe", "--check-cart", source, "--json"],
                                 capture_output=True, text=True, encoding="utf-8", timeout=30)
            assert bad.returncode == 2, bad.stdout
            issues = json.loads(bad.stdout)["issues"]
            assert any(i["where"] == "broken.lua" and i["line"] == 2 for i in issues), issues
    else:
        verify(ROOT / "package/carts" / args.cart, out, args)


if __name__ == "__main__":
    main()
