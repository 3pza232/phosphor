"""Drive CATACLYSM through a district, settlement and evolution using key and button input."""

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

    def keys(*names):
        for name in names:
            h.key(name)

    h.step(35)
    assert state()["route"] == "base" and not state()["capture"]
    shot("title")
    keys("down", "start", "right", "start")
    assert state()["mode"] == "stages" and state()["unlocked"] == 1
    shot("districts")
    keys("left", "up", "left", "left", "start")
    assert state()["difficulty"] == 3
    keys("left", "left", "start", "b", "start")
    assert state()["difficulty"] == 1 and state()["capture"]
    hold(10, "a")
    assert state()["x"] < 0
    hold(10, "d")
    h.key("escape")
    frozen = state()
    shot("pause")
    hold(10, "w")
    assert state()["paused"] and not state()["capture"] and state()["time"] == frozen["time"]
    h.key("escape")
    hold(110, "w", "mouse1")
    assert state()["power"] >= state()["cost"]
    h.key("mouse2")
    shot("roar")
    for _ in range(220):
        s = state()
        if s["secured"]:
            break
        assert s["mode"] == "play", s
        t = s["target"]
        bearing = math.atan2(t["x"] - s["x"], t["z"] - s["z"])
        if math.cos(bearing - s["yaw"]) > .965:
            if t["distance"] < 12 and s["power"] >= s["cost"]:
                h.key("mouse2")
            elif t["distance"] > 13 and s["cool"] == 0:
                h.key("space")
        hold(12, "w", "c", "mouse1")
    s = state()
    assert s["secured"] and s["remaining"] == 0 and s["ruins"] >= s["quota"], s
    assert s["kills"] + s["airKills"] >= s["required"]
    h.step(90)
    assert state()["mode"] == "play" and state()["capture"]
    shot("secured")
    h.key("f")
    earned = state()
    assert earned["mode"] == "won" and earned["unlocked"] == 2 and not earned["capture"]
    shot("won")
    keys("start", "down", "down", "start", "right", "start")
    assert state()["route"] == "rhino" and state()["points"] == earned["points"] - 2
    keys("right")
    shot("tree")
    keys("b", "down", "down", "down", "start", "start")
    shot("talents")
    assert state()["talent"] == earned["talent"] - 1
    h.send("cart.reload")
    h.step(35)
    s = state()
    assert s["route"] == "rhino" and s["max"] == 127 and s["unlocked"] == 2, s
    assert s["difficulty"] == 1 and s["points"] == earned["points"] - 2
    h.key("start")
    assert state()["stage"] == 2
    for _ in range(25):
        h.step(120)
        if state()["mode"] == "lost":
            break
    assert state()["mode"] == "lost" and not state()["capture"], state()
    shot("lost")
    keys("down", "down", "start")
    assert state()["mode"] == "play" and state()["hp"] == 127

    keys("escape", "down", "down", "start", "down", "down", "start")
    keys("up", "up", "start")
    assert state()["mode"] == "reset"
    shot("reset")
    h.key("start")  # Cancel is the default.
    assert state()["mode"] == "tree" and state()["route"] == "rhino"
    keys("up", "up", "start", "right", "escape")
    assert state()["mode"] == "tree" and state()["points"] == earned["points"] - 2
    keys("up", "up", "start", "right", "start")
    assert state()["mode"] == "tree" and state()["route"] == "base"
    keys("up", "up", "start")
    assert state()["mode"] == "tree" and state()["points"] == earned["points"]
    h.send("cart.reload")
    h.step(35)
    s = state()
    assert s["route"] == "base" and s["max"] == 148 and s["unlocked"] == 2, s
    assert s["points"] == earned["points"] and s["talent"] == earned["talent"] - 1


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as tmp, Host(
        cart="carts/leviathan", log_path=str(OUT / "campaign.log"),
        extra=("--seed", "1", "--save-dir", tmp, "--recent", str(Path(tmp) / "recent.txt")),
    ) as host:
        campaign(host)
    print("CATACLYSM OK")
