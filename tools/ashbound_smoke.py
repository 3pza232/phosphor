from tempfile import TemporaryDirectory
from pathlib import Path
from phos import Host


def main():
    with (
        TemporaryDirectory() as tmp,
        Host(
            cart="carts/ashbound",
            headless=True,
            extra=(
                "--seed",
                "1",
                "--save-dir",
                tmp,
                "--recent",
                str(Path(tmp) / "recent"),
            ),
        ) as h,
    ):

        def state():
            return h.state()["debug"]

        def press(keys):
            for k in keys.split():
                h.key(k)
            return state()

        h.step(35)
        assert press("a x a b")["hero"]["skill"][0] == 1
        assert press("a c")["battle"]["guard"] > 0
        h.step(16)
        h.key("up", 8)
        press("down")
        h.step(10)
        assert state()["battle"]["impact"] > 0
        assert press("b a")["mode"] == "camp"
        for run in range(4):
            press("a")
            for i in range(35):
                s = state()
                if s["mode"] != "fight":
                    break
                f = s["battle"]
                enemy = min(f["foes"], key=lambda e: abs(e["x"] - f["x"]))
                dx = enemy["x"] - f["x"]
                if abs(dx) > 3:
                    h.inject_key("right" if dx > 0 else "left", 12)
                h.inject_key("a", 12)
                h.inject_key("z", 12)
                h.step(12)

            assert state()["mode"] == "won", state()
            press("b left" if run < 3 else "b")
        assert press("k")["mode"] == "camp"
        before = press("m a")["hero"]
        assert before["lock"][0] == 1
        after = press("z")["hero"]
        assert after["ore"] == before["ore"] - 6
        assert after["traits"][0] != before["traits"][0]
        h.send("cart.reload")
        h.step(35)
        assert press("a")["hero"] == after
        assert press("m x b")["hero"]["lock"][0] == 0
        assert press("z a")["hero"]["forge"][0] == 1
        press("b b down x")
        assert state()["active"] == 2
        press("x a b b up x b")
        assert press("a")["hero"]["skill"][0] == 1
        press("b down a b up x a")
        assert state()["active"] == 1
        press("b c b")
        assert press("a")["hero"]["skill"][0] == 2
        press("b down c a")
        h.send("cart.reload")
        h.step(35)
        assert press("a")["hero"]["forge"][0] == 1
        assert press("b down a")["hero"]["level"] == 1
        press("b z b a")
        assert state()["active"] == 2
        press("b up z a")
        assert state()["hero"]["level"] == 1
        print("ashbound OK")


if __name__ == "__main__":
    main()
