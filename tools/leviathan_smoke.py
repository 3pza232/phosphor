"""Drive CATACLYSM through the first three districts using key and button input."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory

from phos import Host

OUT = Path("tests-out/leviathan")


def campaign(h):
    def state():
        current = h.state()
        assert current.get("debug"), current
        return current["debug"]

    def shot(name):
        h.send("screenshot", path=(OUT / f"{name}.png").as_posix())

    def hold(frames, *keys):
        for key in keys:
            h.inject_key(key, frames)
        h.step(frames)

    h.step(35)
    assert state()["mode"] == "title"
    shot("title")
    h.key("down")
    h.key("down")
    h.key("start")
    shot("tree")
    h.key("right")
    h.key("start")
    assert state()["points"] == 2 and state()["tier"] == 1
    h.key("b")
    h.key("start")
    assert state()["capture"]
    hold(8, "a")
    assert state()["x"] < 0
    hold(8, "d")
    h.key("escape")
    frozen = state()
    shot("pause")
    hold(10, "w")
    assert state()["paused"] and not state()["capture"] and state()["time"] == frozen["time"]
    h.key("escape")
    assert state()["capture"]
    hold(100, "w", "mouse1")
    assert state()["power"] >= state()["cost"] and state()["ruins"] > 0
    h.key("mouse2")
    shot("quake")
    for sector in range(1, 4):
        assert state()["stage"] == sector
        for _ in range(125):
            s = state()
            if s["mode"] == "won":
                break
            if s["mode"] == "clear":
                h.step(70)
                continue
            assert s["mode"] == "play", s
            t = s["target"]
            bearing = math.atan2(t["x"] - s["x"], t["z"] - s["z"])
            if math.cos(bearing - s["yaw"]) > .99:
                if t["distance"] <= 15 and s["power"] >= s["cost"]:
                    h.key("mouse2")
                elif t["distance"] > 15 and s["cool"] == 0:
                    h.key("space")
            hold(15, "w", "c", "mouse1")
        assert state()["mode"] == "won" and not state()["capture"], state()
        shot(f"won{sector}")
        if sector < 3:
            h.key("start")
    end = state()
    h.send("cart.reload")
    h.step(35)
    assert state()["unlocked"] == 4 and state()["best"] == end["best"] > 0
    assert state()["tier"] == 1 and state()["points"] == end["points"]
    h.key("down")
    h.key("start")
    shot("districts")
    h.key("start")
    h.key("start")
    for _ in range(18):
        h.step(120)
        if state()["mode"] == "lost":
            break
    assert state()["mode"] == "lost" and not state()["capture"], state()
    shot("lost")
    h.key("start")
    assert state()["mode"] == "play" and state()["hp"] == 163


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as tmp, Host(
        cart="carts/leviathan", log_path=str(OUT / "campaign.log"),
        extra=("--seed", "1", "--save-dir", tmp, "--recent", str(Path(tmp) / "recent.txt")),
    ) as host:
        campaign(host)
    print("CATACLYSM OK")
