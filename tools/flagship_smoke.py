"""Exercise the five factory campaigns through actual virtual keys and isolated saves."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from phos import Host


def observe(host, action):
    state = host.state()
    if not state["playing"] or not isinstance(state.get("debug"), dict):
        raise AssertionError(
            f"{action}: frame={state['frame']} mode={state['mode']} cart={state.get('cart')} "
            f"last_error={state.get('last_error')!r}\n{host.stderr_text()[-1500:]}"
        )
    return state["debug"]


def press(host, keys):
    for key in keys.split():
        host.key(key)
    return observe(host, keys)


@contextmanager
def play(cart, root):
    root.mkdir(parents=True, exist_ok=True)
    with Host(cart="carts/" + cart, headless=True, log_path=str(root / f"{cart}-{uuid4().hex}.log"),
              extra=("--seed", "1", "--recent", str(root / "recent.txt"),
                     "--save-dir", str(root / cart))) as host:
        # 按键可能关闭错误面板。先核实装载，再按原帧数进入游戏。
        observe(host, f"load {cart}")
        host.step(35)
        yield host


def rescue(root):
    # Tuning and a shielded flare settle together on the fifth turn.
    with play("beyond-horizon", root / "shield") as host:
        press(host, "a c left a right right")
        state = press(host, "a left left a left left a")["rescue"]
        assert state["turn"] == 5 and state["power"] == 4 and state["oxygen"] == 7, state
        assert state["pulse"] == "blocked", state

    # Charge once, refill oxygen, then solve the antenna without spending extra turns.
    with play("beyond-horizon", root) as host:
        state = press(host, "a left a a down a")["rescue"]
        assert state["turn"] == 5 and state["power"] == 8, state
        host.send("cart.reload")
        observe(host, "reload beyond-horizon")
        host.step(35)
        assert press(host, "a")["rescue"] == state
        route = "right up right a left left a left left a"
        for ending, steps in [
            ("truth", "left a down a right"),
            ("family", "left down a right"),
            ("proof", "left a right down"),
            ("alone", "down"),
            ("lost", "left right " * 5),
        ]:
            if ending != "truth":
                press(host, "a")
                host.step(8)
                press(host, "a left a a down a")
            tuned = press(host, route)["rescue"]
            assert tuned.get("radio") and tuned["turn"] == 9, tuned
            result = press(host, steps)
            if ending != "lost":
                result = press(host, "a a")
            assert result["rescue"]["ending"] == ending, result["rescue"]
            print("rescue", ending)


def main():
    out = Path("tests-out/flagship")
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        root = Path(tmp)
        rescue(root)
        with play("ballbattle", root) as host:
            assert press(host, "y")["status"]["endless"]
            assert not press(host, "y")["status"]["endless"]
            assert press(host, "space")["status"]["pull"] > 1
            host.inject_key("right", 30)
            st = press(host, "c")["status"]
            assert st["dash"] > 0 and st["energy"] < 20, st
            host.step(40)
            assert observe(host, "dash")["status"]["px"] > 190
            print("ball tide, modes, pull and dash")
        with play("crawl", root) as host:
            assert press(host, "c")["world"]["player"]["hood"]
            player = press(host, "z")["world"]["player"]
            assert player["fuel"] == 88 and player["flash"] == 2, player
            print("crawl shutter + flare")
        with play("towerdef", root) as host:
            state = press(host, "a space y")
            assert state["boost"] > 7 and state["airstrike_cd"] > 39, state
            press(host, "s")
            with play("towerdef", root) as other:
                state = press(host, "up a")
                assert state.get("boost", 0) > 7, state
                assert press(other, "up a")["phase"] == "menu"
            with play("towerdef", root) as reopened:
                assert observe(reopened, "consumed")["save_used"]
            print("tower overdrive + restore")
        with play("worms", root) as host:
            state = press(host, "up start c")
            assert state["fuse_time"] == .5, state
            assert press(host, "space")["projectiles"] == 1
            host.step(34)
            assert observe(host, "timed shell")["projectiles"] == 0
            print("artillery timed shell")


if __name__ == "__main__":
    main()
