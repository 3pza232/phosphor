"""Sail every chart via public input, then check the persisted record."""
from pathlib import Path
from tempfile import TemporaryDirectory

from phos import Host


def main():
    with TemporaryDirectory() as tmp, Host(
        cart="carts/tidepost", headless=True,
        extra=("--save-dir", tmp, "--recent", str(Path(tmp) / "recent.txt")),
    ) as host:
        host.step(35)

        def state():
            return host.state()["debug"]

        host.key("left")
        assert state()["state"]["turn"] == 0
        host.key("right")
        host.key("b")
        assert state()["state"]["turn"] == 0
        host.key("z")
        pars = [10, 9, 17, 18, 25, 17, 29, 20, 21, 20, 17, 19]
        for chart in [len(pars), *range(1, len(pars))]:
            par = pars[chart - 1]
            assert state()["chart"] == chart and state()["par"] == par
            for _ in range(par):
                host.key("h")
                host.key(state()["hint"])
            assert state()["won"] and state()["best"] == par
            print("delivered", chart, par)
            if chart == len(pars):
                host.send("cart.reload")
                host.step(35)
                host.key("z")
                assert state()["best"] == par
                host.key("x")
            else:
                host.key("a")
        host.send("cart.reload")
        host.step(35)
        assert state()["chart"] == len(pars) and state()["best"] == pars[-1]


if __name__ == "__main__":
    main()
