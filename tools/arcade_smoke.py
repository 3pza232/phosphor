"""用真实输入检查街机卡带的规则、局末状态和重开。默认从 build/ 运行。"""
from pathlib import Path

from phos import Host


def check_snake(host):
    host.key("up")
    host.key("left")
    host.step(10)
    assert host.state()["debug"]["dir_x"] == -1
    host.step(220)
    assert not host.state()["debug"]["alive"]
    host.key("start")
    assert host.state()["debug"]["alive"]


def check_bricks(host):
    host.key("a")
    host.step(120)
    assert host.state()["debug"]["charge"] == 1
    host.step(153)
    game = host.state()["debug"]
    assert game["state"] == "ready" and game["lives"] == 2 and game["charge"] == 1


def check_runner(host):
    host.step(128)
    host.key("up")
    host.step(12)
    assert host.state()["debug"]["status"]["runner_lift"] > 0
    host.step(420)
    assert host.state()["debug"]["status"]["state"] == "over"
    host.key("start")
    assert host.state()["debug"]["status"]["state"] == "ready"


def check_chomp(host):
    host.step(140)
    game = host.state()["debug"]
    assert game["score"] > 0 and any(g["scared"] for g in game["ghosts"])
    host.key("start")
    assert host.state()["debug"]["paused"]
    host.key("start")
    assert not host.state()["debug"]["paused"]


def check_tetris(host):
    first = host.state()["debug"]["piece"]["kind"]
    host.key("c")
    host.key("c")
    game = host.state()["debug"]
    assert game["held"] == first and game["hold_used"]
    host.key("space")
    assert not host.state()["debug"]["hold_used"]
    host.key("c")
    assert host.state()["debug"]["piece"]["kind"] == first
    for _ in range(20):
        host.key("space")
        if host.state()["debug"]["state"] == "gameover":
            break
    assert host.state()["debug"]["state"] == "gameover"
    host.key("a")
    assert host.state()["debug"]["state"] == "falling"


def main(root=Path("carts")):
    for name, check in (("snake", check_snake), ("bricks", check_bricks), ("runner", check_runner),
                        ("chomp", check_chomp), ("tetris", check_tetris)):
        with Host(cart=str(root / name), extra=("--seed", "1")) as host:
            # 接入控制通道前主机可能已经跑了几帧，冻结后重载以固定局面。
            host.step(5)
            host.send("cart.reload")
            host.step(5)
            check(host)
        print(f"ok   {name}")


if __name__ == "__main__":
    main()
