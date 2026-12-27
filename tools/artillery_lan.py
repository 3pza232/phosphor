"""Two local hosts, real lobby discovery, lockstep play and automatic return to room.

Run from build/ on a machine with LAN discovery enabled. Kept outside the default
suite because the room lookup depends on local broadcast and firewall settings.
"""
import time
from phos import Host


def state(host):
    return host.state()["debug"]


def keys(host, sequence):
    for key in sequence.split():
        host.key(key)


def sign_in(host, name):
    host.step(35)
    keys(host, "left down start")
    host.text(name)
    host.step(2)
    keys(host, "start down")


def wait_for(pair, predicate):
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        for host in pair:
            host.step(3)
        if predicate():
            return
        time.sleep(.015)
    raise AssertionError([(state(h)["lan_phase"], state(h)["net_frame"]) for h in pair])


def play(a, b):
    pair = (a, b)
    sign_in(a, "ALFA")
    sign_in(b, "BETA")
    # Minimum HP makes a close-range blast decisive.
    keys(a, "start down down " + "left " * 9 + "down down start")
    port = state(a)["lan_code"]
    assert port
    keys(b, "down start")
    b.text(str(port))
    b.step(2)
    b.key("start")
    wait_for(pair, lambda: state(b)["lan_phase"] == "room" and state(b)["lan_players"] == 1)
    keys(b, "right start")
    wait_for(pair, lambda: state(a)["lan_players"] == 2 and state(b)["lan_team"] == 2)
    a.key("start")
    wait_for(pair, lambda: min(state(h)["net_frame"] for h in pair) >= 60)
    assert abs(state(a)["net_frame"] - state(b)["net_frame"]) <= 8
    # Only the active player's inputs enter the simulation.
    for key, duration, repeats in [("down", 340, 90), ("x", 6, 4), ("space", 6, 4)]:
        for host in pair:
            host.inject_key(key, duration)
        for _ in range(repeats):
            for host in pair:
                host.step(4)
    wait_for(pair, lambda: all(state(h)["screen"] == "lobby" for h in pair))
    for host in pair:
        result = state(host)
        assert result["phase"] == "over" and result["lan_players"] == 2
        assert sum(unit["alive"] for unit in result["units"]) == 1
    assert [u["hp"] for u in state(a)["units"]] == [u["hp"] for u in state(b)["units"]]


if __name__ == "__main__":
    with Host(cart="carts/worms", extra=("--seed", "1")) as first, \
         Host(cart="carts/worms", extra=("--seed", "2")) as second:
        play(first, second)
    print("Artillery LAN match and return to room passed")
