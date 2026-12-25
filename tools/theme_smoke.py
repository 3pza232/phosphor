"""Exercise factory themes, startup animations and light/dark cartridge surfaces."""
import json
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageStat

from phos import DEFAULT_CONFIG, Host

OUT = Path("tests-out/theme")
GAMES = {"ballbattle": ["space"], "crawl": ["c", "z"], "worms": ["up", "start", "c"],
         "towerdef": ["a", "space", "y"], "beyond-horizon": ["a"]}


def config(skin, boot="default"):
    path = OUT / f"{skin}-{boot}.json"
    theme = dict(DEFAULT_CONFIG["theme"], skin=skin, boot=boot, language="zh")
    path.write_text(json.dumps(dict(DEFAULT_CONFIG, theme=theme, shelf_style="window")), encoding="utf-8")
    return str(path)


def capture(skin, boot, frames, label):
    image = OUT / (label + ".png")
    result = subprocess.run(["./phosphor.exe", "--config", config(skin, boot), "--headless",
                             "--frames", str(frames), "--seed", "1", "--recent", str(OUT / "recent.txt"),
                             "--screenshot", str(image)], text=True, encoding="utf-8",
                            capture_output=True, timeout=25)
    if result.returncode or f"boot: {boot} " not in result.stderr or "failed" in result.stderr.lower():
        raise RuntimeError(f"{label}: {result.stderr}")


def check_cart(skin, game, keys):
    path = OUT / f"{skin}-{game}.png"
    with Host(config=config(skin), cart="carts/" + game,
              extra=("--seed", "1", "--recent", str(OUT / "play.txt"),
                     "--save-dir", str(OUT / "saves"))) as host:
        host.step(35)
        for key in keys:
            host.key(key)
        host.step(8)
        if not host.state().get("debug"):
            raise RuntimeError(f"{game} did not load")
        host.send("screenshot", path=str(path))
    with Image.open(path) as image:
        w, h = image.size
        # Measure the playfield only. A light chassis must not disguise a dark game.
        field = image.crop((w // 12, h // 6, w * 2 // 3, h * 5 // 6)).convert("L")
        median = ImageStat.Stat(field).median[0]
        if (skin == "default" and median > 100) or (skin != "default" and median < 148):
            raise RuntimeError(f"{game}/{skin}: field median {median}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for folder in ("carts", "theme/boot"):
        for script in Path(folder).rglob("*.lua"):
            if "dev" in script.parts:
                continue
            for number, line in enumerate(script.read_text(encoding="utf-8").splitlines(), 1):
                if re.search(r"\.rgb\s*\(", line.split("--", 1)[0]):
                    raise RuntimeError(f"{script}:{number} bypasses the factory palette")
    skins = sorted(p.name for p in Path("theme/skin").iterdir() if p.is_dir())
    boots = sorted(p.name for p in Path("theme/boot").iterdir() if p.is_dir())
    for skin in skins:
        capture(skin, "default", 264, skin)
    for i, boot in enumerate(boots):
        capture(skins[i % len(skins)], boot, 131, "boot-" + boot)
    for skin in ("inkstone", "ivory-terminal", "default"):
        for game, keys in GAMES.items():
            check_cart(skin, game, keys)
    print(f"passed {len(skins)} skins, {len(boots)} boots, {3 * len(GAMES)} game scenes")


if __name__ == "__main__":
    main()
