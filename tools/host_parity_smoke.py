"""在 build/ 下对照同一张卡带的 Shell 控制通道与独立 Player 分段执行结果。"""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from phos import Host, HostError

SEED = 17
# 按住方向键三帧，松开后两次独立确认。重新加载时应读回位置 3。
PLAN = [(3, "right"), (1, ""), (1, "a"), (1, ""), (1, "a"), (53, "")]
PROBE = """
local sys, input = phos.sys, phos.input
local ticks, x, edges, confirms, draws = 0, 0, 0, 0, 0
local initial, saved, roll
local released = false
function init()
    initial = sys.frame()
    saved = phos.save.read("x") or 0
    roll = sys.random(1, 100000)
end
function update(dt)
    ticks = ticks + 1
    if input.down("right") then x = x + 1 end
    if input.pressed("right") then edges = edges + 1 end
    if input.released("right") then released = true end
    if input.pressed("a") then
        confirms = confirms + 1
        assert(phos.save.write("x", x))
    end
end
function draw() draws = draws + 1 end
function debug_state()
    return {rules={ticks=ticks, x=x, edges=edges, confirms=confirms, saved=saved, roll=roll, released=released},
            initial=initial, draws=draws, seconds=sys.time(), fps=sys.fps()}
end
"""


def player(cart, plan, report):
    args = ["./phosphor_player.exe", "--headless", "--offline", "--mute", "--seed", str(SEED),
            "--cart", cart, "--report", report, "--save-dir", report.parent / "player-saves"]
    for frames, key in plan:
        args.extend(["--step", str(frames) + (":" + key if key else "")])
    subprocess.run(args, check=True, timeout=20)
    return [step["debug"] for step in json.loads(report.read_text(encoding="utf8"))["steps"]]


def compare(root):
    cart = root / "probe"
    cart.mkdir()
    (cart / "manifest.lua").write_text(
        'return {id="probe",name="Probe",entry="main.lua",phos_api=16,save=true}', encoding="utf8")
    (cart / "main.lua").write_text(PROBE, encoding="utf8")
    with Host(cart=str(cart), extra=("--seed", str(SEED), "--save-dir", str(root / "shell-saves")),
              log_path=str(root / "host.log")) as host:
        # 连接前 Shell 可能已经推进。先接管时钟，再重新装卡建立可复现的起点。
        host.step(2)
        for saved, plan in [(0, PLAN), (3, [(1, "")]), (3, [(2, "right"), (1, "")]), (3, [(4, "")])]:
            assert host.send("cart.reload")["ok"]
            expected = player(cart, plan, root / "state.json")
            assert len(expected) == len(plan)
            elapsed = 0
            for (frames, key), other in zip(plan, expected):
                if key:
                    host.inject_key(key, frames)
                host.step(frames)
                actual = host.state()["debug"]
                elapsed += frames
                assert actual["rules"] == other["rules"], (elapsed, actual, other)
                for state in (actual, other):
                    assert state["rules"]["ticks"] == elapsed and state["rules"]["saved"] == saved, state
                    assert abs(state["seconds"] - elapsed / 60) < 1e-5 and state["fps"] == 60, state
                # Shell 的插卡闪烁允许少画几帧，主机时钟也不会在重载后清零。
                assert other["initial"] == 0 and other["draws"] == elapsed, other
                assert actual["initial"] > 0 and 0 <= actual["draws"] <= elapsed, actual
            if saved == 0:
                rules = actual["rules"]
                assert (rules["x"], rules["edges"], rules["confirms"]) == (3, 1, 2), rules
                assert actual["draws"] > 0
                print("60 steps, Shell / Player draws:", actual["draws"], other["draws"])
        # 切换到缺失的卡带后应能重新装入原卡，恢复存档但不沿用上一局的输入。
        assert not host.send("cart.load", path=str(root / "missing"))["ok"]
        assert host.send("cart.load", path=str(cart))["ok"]
        host.step(2)
        recovered = player(cart, [(2, "")], root / "recovered.json")[0]
        assert recovered["rules"]["saved"] == 3
        assert host.state()["debug"]["rules"] == recovered["rules"]


def failed_session(root):
    # init 已拿到窗口和图层接口，即使半途抛错也不能在主机中留下这些资源。
    broken = root / "broken"
    broken.mkdir()
    (broken / "manifest.lua").write_text(
        'return {id="broken",name="Broken",phos_api=16,entry="main.lua",sidebar={w=12}}', encoding="utf8")
    (broken / "main.lua").write_text("""
function init()
    phos.layer.create("stale")
    local image = phos.gfx.canvas(320,180)
    image:present("stale")
    phos.input.capture_mouse(true)
    phos.sys.capture_escape(true)
    error("expected init failure")
end
""", encoding="utf8")
    try:
        with Host(cart=str(broken), log_path=str(root / "startup.log")):
            raise AssertionError("broken init accepted on startup")
    except HostError as error:
        assert "expected init failure" in str(error), error
    with Host(cart=str(root / "probe"), log_path=str(root / "failure.log"),
              extra=("--save-dir", str(root / "failure-saves"))) as host:
        host.step(2)
        assert not host.send("cart.load", path=str(broken))["ok"]
        state = host.state()
        assert state["panel_w"] == 0 and not state["layers"], (state["panel_w"], state["layers"])
        assert host.send("cart.load", path=str(root / "probe"))["ok"]
        host.inject_key("right", 20)
        host.step(2)
        assert host.send("cart.reload")["ok"]
        host.step(1)
        assert not host.state()["debug"]["rules"]["released"]


def compare_scenes(root):
    # 同键开关、冻结、恢复和二次进入。先等插卡闪烁结束，再操作需要绘制的场景 UI。
    cart = Path("devkit/examples/scene")
    plan = [(30, ""), (1, "start"), (12, ""), (1, "a"), (6, ""), (1, "x"),
            (2, ""), (1, "x"), (3, ""), (1, "start"), (3, ""), (1, "b"), (4, "")]
    expected = player(cart, plan, root / "scene.json")
    assert [expected[i]["top"] for i in (2, 4, 5, 8, 10, 12)] == ["pause", "", "quick", "", "pause", ""]
    with Host(cart=str(cart), extra=("--seed", str(SEED), "--save-dir", str(root / "shell-saves")),
              log_path=str(root / "scene.log")) as host:
        host.step(2)
        assert host.send("cart.reload")["ok"]
        elapsed = 0
        for (frames, key), other in zip(plan, expected, strict=True):
            if key:
                host.inject_key(key, frames)
            host.step(frames)
            elapsed += frames
            actual = host.state()["debug"]
            assert actual == other, (elapsed, actual, other)


if __name__ == "__main__":
    out = Path("tests-out/host-parity").resolve()
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as folder:
        compare(Path(folder))
        failed_session(Path(folder))
        compare_scenes(Path(folder))
    print("Shell / Player input, simulation, scenes, RNG and save reload OK")
