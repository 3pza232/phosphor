"""在 build/ 下对照同一张卡带的 Shell 控制通道与独立 Player 分段执行结果。"""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from perf_budget import peak_working_set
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
    if input.down("right") then
        assert(math.abs(input.duration("right") - (ticks - 1) / 60) < 1e-5)
        x = x + 1
    else
        assert(input.duration("right") == 0)
    end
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
    args = ["./phosphor-player.exe", "--headless", "--offline", "--mute", "--seed", str(SEED),
            "--cart", cart, "--report", report, "--save-dir", report.parent / "player-saves"]
    for frames, key in plan:
        args.extend(["--step", str(frames) + (":" + key if key else "")])
    subprocess.run(args, check=True, timeout=20)
    return [step["debug"] for step in json.loads(report.read_text(encoding="utf8"))["steps"]]


def manifest_fields(root):
    # 合法的 Lua 浮点整数、异常字段和正常卡带混放，扫描不能因单卡错误中断。
    shelf = root / "manifests"
    cases = {
        "old": ("", ""),
        "decimal": ("phos_api=16.0,sidebar={w=12.0}", ""),
        "fraction": ("phos_api=16.5", "phos_api"),
        "nan": ("phos_api=0/0", "phos_api"),
        "future": ("phos_api=4294967297", "needs phos API"),
        "width": ("sidebar={w=1.5}", "sidebar.w"),
        "label": ('name=setmetatable({}, {__index=function() error("bad label") end})', "bad label"),
    }
    for name, (fields, _) in cases.items():
        folder = shelf / name
        folder.mkdir(parents=True)
        (folder / "manifest.lua").write_text(
            f'return {{id="{name}",entry="main.lua",{fields}}}', encoding="utf8")
        (folder / "main.lua").write_text(
            "function debug_state() return {width=phos.panel.size()} end", encoding="utf8")
    scan = subprocess.run(["./phosphor-shell.exe", "--scan", shelf, "--json"],
                          capture_output=True, timeout=10)
    assert scan.returncode == 0, scan.stderr
    entries = {Path(c["path"]).name: c.get("error") or "" for c in json.loads(scan.stdout)["carts"]}
    for name, (_, expected) in cases.items():
        assert (expected in entries[name] if expected else not entries[name]), entries
    assert player(shelf / "decimal", [(1, "")], root / "decimal.json")[0]["width"] == 12
    with Host(cart=str(shelf / "old"), log_path=str(root / "manifest.log")) as host:
        for name, (_, expected) in cases.items():
            if expected:
                response = host.send("cart.load", path=str(shelf / name))
                assert not response["ok"] and expected in str(response), response
                assert host.send("cart.load", path=str(shelf / "decimal"))["ok"]
                assert host.state()["debug"]["width"] == 12
        (shelf / "old/main.lua").write_text(
            'setmetatable(_G, {__index=function(_,key) error("missing "..key) end})', encoding="utf8")
        response = host.send("cart.load", path=str(shelf / "old"))
        assert not response["ok"] and "missing init" in str(response), response
        assert host.send("cart.load", path=str(shelf / "decimal"))["ok"]
    assert host.exited_cleanly


def compare(root):
    cart = root / "probe"
    cart.mkdir()
    (cart / "manifest.lua").write_text(
        'return {id="probe",name="Probe",entry="main.lua",phos_api=16,save=true}', encoding="utf8")
    (cart / "main.lua").write_text(PROBE, encoding="utf8")
    with Host(cart=str(cart), extra=("--seed", str(SEED), "--save-dir", str(root / "shell-saves")),
              log_path=str(root / "host.log")) as host:
        assert host.state()["frame"] == 0
        # 主机时钟继续走，重装只重置游戏自身的时钟。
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
    # 拉长初始化阶段，控制通道不能在看门狗判定失败前先给客户端发送 hello。
    slow = root / "slow"
    slow.mkdir()
    (slow / "manifest.lua").write_text(
        'return {id="slow",name="Slow",phos_api=16,entry="main.lua"}', encoding="utf8")
    (slow / "main.lua").write_text("function init() while true do end end", encoding="utf8")
    try:
        with Host(cart=str(slow), log_path=str(root / "slow.log")):
            raise AssertionError("control connected before init completed")
    except HostError as error:
        assert "watchdog" in str(error) and "slow/main.lua" in str(error), error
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


def audio_sessions(root):
    from PIL import Image

    cart = root / "sound"
    cart.mkdir()
    (cart / "manifest.lua").write_text(
        'return {id="sound",name="Sound",entry="main.lua",phos_api=16}', encoding="utf8")
    entry = cart / "main.lua"
    probe = """
local a = phos.audio
function debug_state()
    return {a.volume(), a.music_volume(), a.sfx_volume(), a.ui_volume(), a.paused()}
end
function update()
    if phos.input.pressed("a") then a.paused(true) end
    if phos.input.pressed("b") then a.paused(false) end
    if phos.input.pressed("x") then assert(phos.scene.push{audio_pause=true}) end
    if phos.input.pressed("y") then assert(phos.scene.pop()) end
end
"""
    entry.write_text(probe, encoding="utf8")
    Image.new("RGBA", (960, 540), (23, 42, 58, 255)).save(cart / "stage.png")
    with Host(cart=str(cart), log_path=str(root / "audio.log")) as host:
        host.step(2)
        initial = host.state()["debug"]
        assert initial[0] > 0 and not initial[-1], initial
        # 失败后立刻重开同一卡带。关闭 Lua 时的写入也不能泄漏到新会话。
        for phase in ("entry", "init"):
            entry.write_text("""
local function fail()
    local a = phos.audio
    a.volume(0)
    a.music_volume(0)
    a.sfx_volume(0)
    a.paused(true)
    sentinel = setmetatable({}, {__gc=function() a.ui_volume(0) end})
    batch = phos.gfx.preload({"stage.png"})
    error("audio session failure")
end
""" + ("fail()" if phase == "entry" else "function init() fail() end"), encoding="utf8")
            failed = host.send("cart.reload")
            assert not failed["ok"] and "audio session failure" in str(failed) and "main.lua:" in str(failed), failed
            process = subprocess.run(
                ["./phosphor-player.exe", "--headless", "--mute", "--offline", "--cart", cart,
                 "--save-dir", root / "sound-saves", "--frames", "1"],
                capture_output=True, timeout=10)
            assert process.returncode == 1 and b"audio session failure" in process.stderr, process
            assert b"main.lua:" in process.stderr and b"stack traceback" in process.stderr, process.stderr
            entry.write_text(probe, encoding="utf8")
            assert host.send("cart.load", path=str(cart))["ok"]
            actual = host.state()["debug"]
            assert actual == initial, (phase, initial, actual)

        for keys, expected in [(("a", "x", "y"), True), (("b", "x", "b"), True),
                               (("escape", "escape"), True), (("y",), False)]:
            for key in keys:
                host.key(key)
            actual = host.state()["debug"][-1]
            assert actual == expected, (keys, expected, actual)

        entry.write_text("phos.audio.volume(0)\n" + probe, encoding="utf8")
        assert host.send("cart.reload")["ok"] and host.state()["debug"][0] == 0
        assert host.send("cart.load", path=str(root / "probe"))["ok"]
        entry.write_text(probe, encoding="utf8")
        assert host.send("cart.load", path=str(cart))["ok"] and host.state()["debug"] == initial


def modules(root):
    cart = root / "modules"
    (cart / "ui").mkdir(parents=True)
    (cart / "manifest.lua").write_text(
        'return {id="modules",name="Modules",entry="main.lua",phos_api=16}', encoding="utf8")
    (cart / "ui/init.lua").write_text('return require("ui.panel")', encoding="utf8")
    (cart / "ui/panel.lua").write_text('return {}', encoding="utf8")
    (cart / "empty.lua").write_text('error("", 0)', encoding="utf8")
    (cart / "nontext.lua").write_text('error({})', encoding="utf8")
    (cart / "falsy.lua").write_text('return false, 2', encoding="utf8")
    (cart / "cycle.lua").write_text('require("cycle")', encoding="utf8")
    (cart / "retry.lua").write_text('if not tried then tried=true error("retry") end', encoding="utf8")
    (cart / "main.lua").write_text("""
local ui = require("ui")
assert(type(ui) == "table" and ui == require("ui.init"))
assert(ui == require("ui.panel") and ui == require("ui/panel"))
assert(not pcall(require, "cycle"))
assert(not pcall(require, "empty") and not pcall(require, "nontext"))
assert(require("falsy") == false and require("falsy") == false)
assert(not pcall(require, "retry") and require("retry") == true)
assert(require("optional") == nil)
function debug_state() return {loaded=true} end
""", encoding="utf8")
    assert player(cart, [(1, "")], root / "modules.json")[0]["loaded"]
    with Host(cart=str(cart), log_path=str(root / "modules.log"),
              extra=("--save-dir", str(root / "module-saves"))) as host:
        host.step(1)
        assert host.state()["debug"]["loaded"]
        (cart / "ui/init.lua").write_text("local x = )", encoding="utf8")
        failed = host.send("cart.reload")
        assert not failed["ok"] and "ui/init.lua" in str(failed), failed
        (cart / "ui/init.lua").write_text('return require("ui/panel")', encoding="utf8")
        assert host.send("cart.load", path=str(cart))["ok"]

    # 深层错误不可逐层累积 traceback，输出量应与一次短堆栈相当。
    for index in range(33):
        (cart / f"m{index}.lua").write_text(f'return require("m{index+1}")', encoding="utf8")
    (cart / "main.lua").write_text('require("m0")', encoding="utf8")
    process = subprocess.run(
        ["./phosphor-player.exe", "--headless", "--mute", "--offline", "--cart", cart,
         "--save-dir", root / "module-saves", "--frames", "1"],
        capture_output=True, timeout=10)
    assert process.returncode and b"require depth exceeds 32" in process.stderr, process.stderr[:300]
    assert len(process.stderr) < 8192, len(process.stderr)


def observations(root):
    cart = root / "observation"
    cart.mkdir()
    (cart / "manifest.lua").write_text(
        'return {id="observation",name="Observation",entry="main.lua",phos_api=16}', encoding="utf8")
    (cart / "main.lua").write_text(r"""
local calls = 0
local sparse = setmetatable({[1]="first",[3]="last"}, {
    __len = function() calls=calls+1 return 2 end,
    __index = function() calls=calls+1 return "fallback" end,
})
local cycle = {}
cycle.self = cycle
function debug_state()
    return {calls=calls, sparse=sparse, cycle=cycle, big=math.maxinteger, low=math.mininteger,
            fraction=0.123456789123, nan=0/0, inf=math.huge}
end
""", encoding="utf8")
    report = root / "observation.json"
    expected = dict(calls=0, sparse={"1": "first", "3": "last"}, cycle={"self": {"__table": 0}},
                    big=2**63-1, low=-(2**63), fraction=0.123456789123, nan=None, inf=None)
    assert player(cart, [(1, ""), (1, "")], report) == [expected, expected]
    with Host(cart=str(cart), log_path=str(root / "observe.log"),
              extra=("--save-dir", str(root / "observe-saves"))) as host:
        host.step(2)
        assert host.state()["debug"] == expected and host.state()["debug"] == expected

    # 注册表在 getter 内换掉也不影响同一次快照，其变化从下一次观测开始生效。
    (cart / "main.lua").write_text(r"""
local spec = {steady=3, failing=function() error("expected") end}
spec["x\0y"] = function()
    spec.steady=nil
    phos.observe({next=true})
    return 9
end
phos.observe(spec)
""", encoding="utf8")
    assert player(cart, [(1, ""), (1, "")], report) == [{"steady": 3, "x\0y": 9}, {"next": True}]

    (cart / "main.lua").write_text("""
local data = string.rep("x", 4096)
local list = {}
for i=1,80 do list[i]=data end
function debug_state() return list end
""", encoding="utf8")
    assert player(cart, [(1, "")], report) == [{"__truncated": True}]


def print_failures(root):
    # 打印后面的实参报错时，前面已经转换的文本也必须释放。
    cart = root / "printing"
    cart.mkdir()
    (cart / "manifest.lua").write_text(
        'return {id="printing",name="Printing",entry="main.lua",phos_api=16}', encoding="utf8")
    (cart / "main.lua").write_text("""
local bad = setmetatable({}, {__tostring=function() error("expected conversion failure") end})
local text = string.rep("x", 65536)
local count = 0
function update()
    if phos.input.down("a") then
        for i=1,16 do
            assert(not pcall(print, text, bad))
            count = count + 1
        end
        collectgarbage("collect")
        if count == 512 then print("recovered", count, true, nil) end
    end
end
function debug_state() return {count=count} end
""", encoding="utf8")
    output = root / "print.log"
    with Host(cart=str(cart), log_path=str(root / "stderr.log"),
              extra=("--log", str(output), "--save-dir", str(root / "print-saves"))) as host:
        host.step(2)
        before = peak_working_set(host.pid)
        host.inject_key("a", 32)
        host.step(32)
        assert host.state()["debug"]["count"] == 512
        after = peak_working_set(host.pid)
        if before is not None and after is not None:
            print(f"512 failed conversions, peak working set growth {after - before:.2f} MiB")
            assert after - before < 16, (before, after)
    assert b"[cart] recovered\t512\ttrue\tnil" in output.read_bytes()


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
        manifest_fields(Path(folder))
        compare(Path(folder))
        failed_session(Path(folder))
        audio_sessions(Path(folder))
        modules(Path(folder))
        observations(Path(folder))
        print_failures(Path(folder))
        compare_scenes(Path(folder))
    print("Shell / Player input, simulation, scenes, RNG and save reload OK")
