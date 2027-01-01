#!/usr/bin/env python3
"""PHOSPHOR 联机冒烟：同机起两个或三个 `phosphor` 进程，验证 `phos.net` 的传输契约。

夹具卡带在 `tools/fixtures/net/`（dev-only，不随发行包）：一个开房（H）、一个加入（J，
先自动发现），核对：

* 宿主进入 hosting、客人进入 connected，双方都看到对方（对端列表 = 1）
* 发现生效（客人靠 `phos.net.discover` 找到房间并拿对端口）
* 发现去重（同机广播 + 回环各答一次，只该列出一个房间）
* `set_room({open})`：主机开局后置 false，搜索方据 `open` 判断能否加入
* 消息双向送达（两边都收到对方的心跳）
* 对端 id 约定（主机 1、客人 2）
* 断开：客人退出后，宿主看到对端消失并收到 disconnected 事件
* 三节点星型：客户端之间无 socket，靠主机转发；跨过心跳超时窗口后，客户端**不会**
  把"已知对端"误判掉线

不需要图形环境（headless 也能联机）。用法（工作目录必须是含 phosphor-shell.exe 的构建目录）::

    cd build
    python ../tools/net_smoke.py
"""

from __future__ import annotations

import sys
import time
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))

from phos import Host, HostError, main_guard, reporter  # noqa: E402

# 夹具卡带是 dev-only（不随发行包同步进 build/），用**相对本脚本的绝对路径**定位：
# 早先写成相对构建目录（"../tools/fixtures/net"），一旦构建目录不在仓库根下（out-of-tree
# 构建）就解析不到 → 主机"启动即退出"。改成绝对路径后，构建目录放哪都稳
CART = str(Path(__file__).resolve().parent / "fixtures" / "net")


def start_node(label: str) -> Host:
    logs = Path("tests-out/logs")
    logs.mkdir(parents=True, exist_ok=True)
    return Host(cart=CART, timeout=30.0, log_path=str(logs / f"net-{label}.log"))


def debug(host: Host) -> dict:
    state = host.state()
    if not state.get("playing") or not state.get("debug"):
        raise HostError(f"{host.log_path} 夹具未运行，frame={state.get('frame')} "
                        f"mode={state.get('mode')} error={state.get('last_error')}")
    return state["debug"]


def wait_for(hosts, label, ready, *, timeout=4.0):
    """发现、连接和断开走后台线程。只发送一次请求，以实时时限等待可观测结果。"""
    started = time.monotonic()
    while True:
        for host in hosts:
            host.step(6)
        states = [debug(host) for host in hosts]
        elapsed = time.monotonic() - started
        if ready(states):
            print(f"  {label} {elapsed:.2f}s")
            return states
        if elapsed >= timeout:
            details = "\n".join(f"{host.log_path}: {state}" for host, state in zip(hosts, states))
            raise HostError(f"{label} 等待 {elapsed:.2f}s 超时\n{details}")
        time.sleep(0.01)


def discover_once(host: Host) -> dict:
    """D 触发一次独立发现，必须收到新结果，不能复用上轮房间快照。"""
    before = debug(host)["discover_ready"]
    host.key("d")
    return wait_for([host], "房间发现", lambda states: states[0]["discover_ready"] > before)[0]


def join_room(hosts, label):
    """等待所有节点加入并且各自收到新消息，重连时不计断开前的历史消息。"""
    owner, *clients = hosts
    owner.key("h")
    owner.step(5)
    before = [debug(h)["received"] for h in hosts]
    for h in clients:
        h.key("j")

    def exchanged(states):
        return all(s["connected"] and s["peer_count"] == len(hosts) - 1 and s["received"] > old
                   for s, old in zip(states, before))

    return wait_for(hosts, label, exchanged)


def check_three_nodes(report) -> None:
    """星型三节点中客户端之间没有 socket，靠主机转发。"""
    with ExitStack() as stack:
        hosts = [stack.enter_context(start_node(name)) for name in ("3a", "3b", "3c")]
        for h in hosts:
            h.step(2)
        states = join_room(hosts, "三节点入房")
        report.check(all(s["peer_count"] == 2 for s in states), "三节点星型：每端都看到另外两个对端")

        time.sleep(5.5)  # 跨过 kPeerTimeoutMs(5s)：已知对端本不该触发超时
        for _ in range(30):
            for h in hosts:
                h.step(6)
        db, dc = debug(hosts[1]), debug(hosts[2])
        report.check(db["disconnects"] == dc["disconnects"] == 0,
                     "客户端没有把已知对端误判掉线"
                     f"（B disconnects={db['disconnects']}, C disconnects={dc['disconnects']}）")
        report.check(db["peer_count"] == dc["peer_count"] == 2, "跨过超时窗口后，客户端对端数仍为 2")

        # 房主卸载时，客人同时失去主机和通过它转发的其他对端。原进程应能再次加入。
        host, *clients = hosts
        assert host.send("cart.reload")["ok"]
        states = wait_for(clients, "房主卸载", lambda rows: all(s["disconnects"] for s in rows))
        offline = all(s["status"] == "off" and not s["connected"]
                      and s["self_id"] == s["host_id"] == s["peer_count"] == 0 for s in states)
        report.check(offline, "房主卸载后两名客人都离线，身份和对端快照归零")
        states = join_room(hosts, "三节点重连")
        report.check(all(s["connected"] and s["peer_count"] == 2 for s in states),
                     "相同进程重新开房、异步加入并恢复三节点通信")


def check_pair(report, a: Host, b: Host) -> None:
    a.step(2)
    b.step(2)
    da, db = join_room([a, b], "双节点入房")
    report.check(da.get("role") == "host", f"A 是主机（role={da.get('role')}）")
    report.check(db.get("role") == "client", f"B 是客人（role={db.get('role')}）")
    report.check(da["connected"] and db["connected"], "两端连上并互收心跳")
    report.check(da.get("self_id") == 1, f"主机对端 id = 1（实为 {da.get('self_id')}）")
    report.check(db.get("self_id") == 2, f"客人对端 id = 2（实为 {db.get('self_id')}）")
    report.check(da.get("peer_count") == 1, f"A 看到 1 个对端（实为 {da.get('peer_count')}）")
    report.check(db.get("peer_count") == 1, f"B 看到 1 个对端（实为 {db.get('peer_count')}）")
    report.check(db.get("join_discovered") == 1, "B 靠局域网发现找到房间")
    report.check(da.get("received", 0) > 0 and db.get("received", 0) > 0,
                 f"消息双向送达（A 收 {da.get('received')}、B 收 {db.get('received')}）")
    report.check(da.get("last_kind") == "beat" and db.get("last_kind") == "beat",
                 "收到的消息类型是卡带自定义的 kind")

    # 发现去重：同机主机会同时收到广播查询与回环查询、各答一次；同一房间只该列一条
    db = discover_once(b)
    report.check(db.get("found_count") == 1,
                 f"发现去重：只列出一个房间（实为 {db.get('found_count')}）")

    # set_room({open})：开局后置 false，检查搜索返回的标志是否跟随主机更新
    a.key("o")
    a.step(10)
    db = discover_once(b)
    report.check(db["found_count"] == 1 and db["found_open"] == 0, "set_room(open=false) 后，发现结果 open=false")
    a.key("o")
    a.step(10)
    db = discover_once(b)
    report.check(db["found_count"] == 1 and db["found_open"] == 1, "set_room(open=true) 后，发现结果 open=true")


def check_sessions(report):
    """同端口重新开房不复用旧会话。其他卡带和版本均不可见，也不能直接加入。"""
    with start_node("host") as owner, start_node("guest") as guest:
        owner.step(2)
        guest.step(2)
        owner.key("h")
        first = discover_once(guest)["session"]
        assert first
        assert owner.send("cart.reload")["ok"]
        owner.step(2)
        owner.key("h")
        guest.key("s")
        wait_for([owner, guest], "旧会话拒绝", lambda rows: rows[1]["status"] == "error")
        second = discover_once(guest)["session"]
        report.check(second and first != second and not debug(owner)["peer_count"],
                     "同端口重开后拒绝旧会话")
        with TemporaryDirectory(dir="tests-out") as folder:
            cart = Path(folder)
            (cart / "main.lua").write_bytes((Path(CART) / "main.lua").read_bytes())
            for name, version in [("another", "1.0.0"), ("net-demo", "2.0.0")]:
                (cart / "manifest.lua").write_text(
                    f'return {{id="{name}",version="{version}",name="Test",entry="main.lua",phos_api=4}}')
                with Host(cart=cart.as_posix()) as other:
                    other.step(2)
                    assert discover_once(other)["found_count"] == 0
                    other.key("j")  # 发现为空后，夹具还会尝试直连同一个端口。
                    wait_for([owner, other], "不兼容握手拒绝", lambda rows: rows[1]["status"] == "error")
                    report.check(not debug(owner)["peer_count"], f"过滤不匹配的 {name} / {version}")


def check_ambiguous_code(report):
    """实际大厅模块面对同名同码、不同会话时，先由玩家选房，刷新保留选择。"""
    with TemporaryDirectory(dir="tests-out") as folder:
        cart = Path(folder)
        (cart / "manifest.lua").write_text('return {id="rooms",name="Rooms",entry="main.lua",phos_api=4}')
        (cart / "lobby.lua").write_bytes(Path("carts/worms/lobby.lua").read_bytes())
        (cart / "main.lua").write_text("""
local Lobby=require("lobby")
local chosen
function init()
  local rooms={{name="P",port=25001,open=true,session="B",address="b"},
               {name="P",port=25001,open=true,session="A",address="a"}}
  local state=Lobby.new("search",{field={value="guest"}})
  phos.net.discover_poll=function() return rooms end
  phos.net.join_async=function(address,opts) chosen=opts.session; return true end
  state.discover_for,state.search_code="search",25001
  Lobby.poll_discover(state,{})
  assert(not chosen and state.phase=="overview" and #state.rooms==2)
  state.room_sel=2
  rooms[1],rooms[2]=rooms[2],rooms[1]
  state.discover_for="rooms"
  Lobby.poll_discover(state,{})
  assert(not chosen and state.rooms[state.room_sel].session=="B")
  assert(Lobby.try_join(state,state.rooms[state.room_sel]))
end
function draw() end
function debug_state() return {chosen=chosen} end
""", encoding="utf8")
        with Host(cart=cart.as_posix()) as probe:
            probe.step(35)
            report.check(debug(probe)["chosen"] == "B", "同码房间保留玩家选择")


def run() -> int:
    report, _ = reporter("net smoke")
    with start_node("a") as a:
        with start_node("b") as b:
            check_pair(report, a, b)
            before = debug(a)["disconnects"]
        # 客人退出后，宿主必须实际收到新的断开事件。
        da, = wait_for([a], "客人离开", lambda rows: rows[0]["peer_count"] == 0 and rows[0]["disconnects"] > before)
        report.check(da["disconnects"] > before, "客人退出后，宿主看到对端消失并收到 disconnected 事件")

    report.check(a.exited_cleanly, "宿主干净退出（未被强杀）")
    check_three_nodes(report)
    check_sessions(report)
    check_ambiguous_code(report)
    return report.finish()


if __name__ == "__main__":
    main_guard(run)
