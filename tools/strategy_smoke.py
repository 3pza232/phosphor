"""Exercise reversible experiments, chess advice and both player orientations."""
from pathlib import Path

from PIL import Image, ImageChops
from phos import Host, screen_crop


def footer(host, name):
    path = Path("tests-out/strategy") / (name + ".png")
    path.parent.mkdir(parents=True, exist_ok=True)
    host.send("screenshot", path=str(path))
    with Image.open(path) as image:
        view = screen_crop(image.convert("RGB"), host.state()["viewport"])
    return view.crop((0, view.height * 43 // 45, view.width, view.height))



def life():
    with Host(cart="carts/life") as host:
        host.step(35)
        host.key("start")
        host.key("c")
        before = host.state()["debug"]
        # Paused board and identical viewport: only the toast should expire.
        visible = footer(host, "recorded")
        host.step(150)
        expired = footer(host, "expired")
        assert ImageChops.difference(visible, expired).getbbox()
        assert host.state()["debug"] == before
        assert not before["running"] and before["rule"] == "B3/S23"
        host.key("z")
        host.key("x")
        after = host.state()["debug"]
        assert after["rule"] == "B36/S23" and after["generation"] == before["generation"] + 1
        host.key("space")
        host.key("h")
        assert host.state()["debug"] == before
        host.key("a")
        host.key("h")
        assert host.state()["debug"] == before


def chess(black):
    with Host(cart="carts/xiangqi") as host:
        def state():
            return host.state()["debug"]

        host.step(35)
        if black:
            host.key("right")
        host.key("start")
        host.step(90)
        host.key("up")
        assert state()["cursor"] == ("4,1" if black else "4,8")
        host.key("h")
        status = state()["status"]
        move = status["advice"]
        assert status["moves"] == int(black)
        host.key("a")
        for source, target, lo, hi in [("f", "tf", "left", "right"), ("r", "tr", "up", "down")]:
            count = (move[target] - move[source]) * (-1 if black else 1)
            for _ in range(abs(count)):
                host.key(lo if count < 0 else hi)
        host.key("a")
        host.step(90)
        assert state()["status"]["moves"] == int(black) + 2
        host.key("backspace")
        status = state()["status"]
        assert status["moves"] == int(black) and not status.get("advice")


if __name__ == "__main__":
    life()
    chess(False)
    chess(True)
    print("Cell checkpoints and both chess orientations passed")
