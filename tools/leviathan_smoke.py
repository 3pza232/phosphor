"""Drive TIDEWORN through all three districts using only controller input."""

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
    h.key("a")
    shot("play")
    hold(135, "up", "a")
    s = state()
    assert s["ruins"] >= 2 and s["power"] >= 60 and s["z"] > -30, s
    h.key("start")
    frozen = state()
    hold(10, "up")
    assert state()["paused"] and state()["time"] == frozen["time"]
    h.key("start")
    h.key("z")
    assert state()["target"]["hp"] < s["target"]["hp"]
    shot("beam")
    h.key("x")
    assert state()["cool"] > 0
    shot("rush")
    saw_jet = saw_core = False
    for _ in range(160):
        s = state()
        if s["mode"] == "won":
            break
        if s["mode"] == "clear":
            h.step(75)
            continue
        if s["mode"] == "evolve":
            shot(f"evolve{s['stage']}")
            if s["stage"] == 1:
                h.key("right")
                assert state()["choice"] == 2
            h.key("a")
            next_scene = state()
            assert next_scene["damage"] > 1 and next_scene["stage"] == s["stage"] + 1
            if s["stage"] == 2:
                assert next_scene["max"] == 140
            shot(f"city{next_scene['stage']}")
            continue
        assert s["mode"] == "play", s
        t = s["target"]
        if t["kind"] == "heart" and not saw_core:
            assert s["remaining"] == 1
            saw_core = True
            shot("core")
        if s.get("jet") and not saw_jet:
            saw_jet = True
            shot("interceptor")
        bearing = math.atan2(t["x"] - s["x"], t["z"] - s["z"])
        aligned = math.cos(bearing - s["yaw"]) > .985
        if aligned and t["distance"] < 63 and s["power"] >= 60:
            h.key("z")
        elif aligned and t["distance"] > 13 and s["cool"] == 0:
            h.key("x")
        hold(20, "up", "c", "a")
    s = state()
    assert s["mode"] == "won" and saw_core and saw_jet, s
    assert s["best"] == s["score"] > 0, s
    shot("won")
    print("Campaign complete", s)
    h.key("a")
    assert state()["stage"] == 1 and state()["score"] == 0
    h.send("cart.reload")
    h.step(35)
    assert state()["best"] == s["best"]
    h.key("a")
    for _ in range(10):
        h.step(120)
        if state()["mode"] == "lost":
            break
    assert state()["mode"] == "lost", state()
    shot("lost")
    h.key("a")
    assert state()["mode"] == "play" and state()["hp"] == 100


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as tmp, Host(
        cart="carts/leviathan", log_path=str(OUT / "campaign.log"),
        extra=("--seed", "1", "--save-dir", tmp, "--recent", str(Path(tmp) / "recent.txt")),
    ) as host:
        campaign(host)
    print("TIDEWORN OK")
