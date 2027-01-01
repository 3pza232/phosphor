"""Exercise factory themes, startup animations and theme-independent cartridge surfaces."""
import argparse
import json
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageChops

from phos import DEFAULT_CONFIG, Host, screen_crop

OUT = Path("tests-out/theme")
GAMES = {"bumble": ["a", "a", "a"], "leviathan": ["start", "space"], "ballbattle": ["space"], "crawl": ["c", "z"], "worms": ["up", "start", "c"],
         "towerdef": ["a", "space", "y"], "beyond-horizon": ["a"],
         "ashbound": ["a", "a"], "bricks": ["a"], "chomp": ["a"],
         "life": ["start", "x"], "runner": ["a"], "snake": ["up"],
         "tetris": ["left"], "tidepost": ["z", "h"], "xiangqi": ["start", "h"]}


def config(skin, boot="default"):
    path = OUT / f"{skin}-{boot}.json"
    theme = dict(DEFAULT_CONFIG["theme"], skin=skin, boot=boot, language="zh")
    path.write_text(json.dumps(dict(DEFAULT_CONFIG, theme=theme, shelf_style="window")), encoding="utf-8")
    return str(path)


def capture(skin, boot, frames, label):
    output = ["--screenshot", str(OUT / (label + ".png"))] if label else ["--dump-screen"]
    result = subprocess.run(["./phosphor-shell.exe", "--config", config(skin, boot), "--headless",
                             "--frames", str(frames), "--seed", "1", "--recent", str(OUT / "recent.txt"),
                             "--save-dir", str(OUT / "saves"),
                             *output], text=True, encoding="utf-8",
                            capture_output=True, timeout=25)
    if result.returncode or f"boot: {boot} " not in result.stderr or "failed" in result.stderr.lower():
        raise RuntimeError(f"{label or boot}: {result.stderr}")
    if not label and "ARCHIVE" not in result.stdout:
        raise RuntimeError(f"{boot} did not reach the window shelf")


def check_cart(skin, game, keys):
    path = OUT / f"{skin}-{game}.png"
    with Host(config=config(skin), cart="carts/" + game,
              log_path=str(path.with_suffix(".log")), extra=("--seed", "1")) as host:
        host.step(35)
        reload = host.send("cart.reload")
        if not reload["ok"]:
            raise RuntimeError(f"{game} on {skin}: reload failed: {reload}")
        host.step(35)
        for key in keys:
            host.key(key)
        host.step(8)
        if not host.state().get("debug"):
            raise RuntimeError(f"{game} on {skin}: missing game state\n{host.stderr_text()[-1500:]}")
        bars = {"crawl": 3, "runner": 1}.get(game)
        if bars and len(re.findall(r"\[[#-]+\]", host.screen_text())) != bars:
            raise RuntimeError(f"{game} on {skin}: clipped sidebar bars")
        viewport = host.state()["viewport"]
        host.send("screenshot", path=str(path))
    with Image.open(path) as image:
        return screen_crop(image.convert("RGB"), viewport)


def check_bezel():
    cfg = config("default")
    with Host(config=cfg, log_path=str(OUT / "bezel.log")) as host:
        host.step(260)
        assert "ARCHIVE" in host.screen_text()
        host.key("settings")
        host.key("down")
        for mode in ("glass", "flat", "none", "auto"):
            host.key("right")
            host.step(2)
            stored = json.loads(Path(cfg).read_text(encoding="utf-8"))
            assert stored["theme"]["bezel"] == mode, stored
            v = host.state()["viewport"]
            assert (v["w"], v["h"]) == (1280, 720)
            assert (v["x"] == v["y"] == 0) == (mode == "none"), v
        host.key("escape")
        host.key("f")
        host.text("sn")
        host.step(3)
        assert "搜索卡带" in host.screen_text()
        assert "catalog" in str(host.state()["layers"])


def main():
    global OUT
    parser = argparse.ArgumentParser()
    parser.add_argument("--shard", nargs=2, type=int, default=(0, 1), metavar=("INDEX", "COUNT"))
    index, count = parser.parse_args().shard
    if not 0 <= index < count:
        parser.error("分片下标越界")
    if count > 1:
        OUT = OUT / f"part-{index}"
    OUT.mkdir(parents=True, exist_ok=True)
    if index == 0:
        check_bezel()
    skins = sorted(p.name for p in Path("theme/skin").iterdir() if p.is_dir())
    boots = sorted(p.name for p in Path("theme/boot").iterdir() if p.is_dir())
    for skin in skins[index::count]:
        capture(skin, "default", 264, skin)
    for i, boot in list(enumerate(boots))[index::count]:
        capture(skins[i % len(skins)], boot, 131, "boot-" + boot)
        capture("inkstone", boot, 451, None)
    games = list(GAMES.items())[index::count]
    for game, keys in games:
        reference = check_cart("default", game, keys)
        for skin in ("inkstone", "bare"):
            actual = check_cart(skin, game, keys)
            if reference.size != actual.size or ImageChops.difference(reference, actual).getbbox():
                raise RuntimeError(f"{game} changed with {skin}")
    print(f"passed {len(skins[index::count])} skins, {len(boots[index::count])} boots, {3 * len(games)} game scenes")


if __name__ == "__main__":
    main()
