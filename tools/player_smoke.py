"""独立游戏导出、异目录启动、真实帧读回与存档隔离。"""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import zipfile

from PIL import Image, ImageChops

from export_game import BUILD, export_game

OUT = BUILD / "tests-out/player"
PLAYER = BUILD / "phosphor-player.exe"


def play(exe, cwd, label, *args, gl=False):
    path = OUT / (label + ".png")
    report = OUT / (label + ".json")
    for file in (path, report):
        file.unlink(missing_ok=True)
    cmd = [exe, "--frames", "60", "--cell", "12", "--report", report,
           "--screenshot", path, "--save-dir", cwd / "saves", *args]
    if not gl:
        cmd.append("--headless")
    env = os.environ.copy()
    if os.name == "nt":
        env["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32")
    subprocess.run(cmd, cwd=cwd, env=env, check=True, timeout=45)
    state = json.loads(report.read_text(encoding="utf8"))
    with Image.open(path) as img:
        assert img.size == (960, 540) and img.convert("L").getextrema()[1] > 160
        return state, img.convert("RGB")


def scenario(root):
    probe = root / "inputs.phos"
    with zipfile.ZipFile(probe, "w") as archive:
        archive.writestr("manifest.lua", 'return {id="inputs",name="Test",phos_api=16,entry="main.lua"}')
        archive.writestr("main.lua", """
local presses, releases, held, combo = 0, 0, 0, 0
function init()
  phos.observe({counts=function() return {presses, releases, held, combo} end})
end
function update()
  if phos.input.pressed("a") then presses = presses + 1 end
  if phos.input.released("a") then releases = releases + 1 end
  if phos.input.down("a") then
    held = held + 1
    if phos.input.down("right") then combo = combo + 1 end
  end
end
function draw() end
""")
    report = root / "trace.json"
    cmd = [PLAYER, "--cart", probe, "--headless", "--report", report, "--save-dir", root / "saves"]
    for bad in (["--step", "0"], ["--step", "2:a+a"], ["--step", "1:+"],
                ["--step", "3600", "--step", "1"], ["--capture"], ["--step", "1", "--key", "a"],
                ["--step", "1", "--frames", "3"], ["--step", "1", "--capture"] * 13):
        assert subprocess.run(cmd + bad, cwd=root, capture_output=True, timeout=5).returncode == 1
        assert not report.exists()
    subprocess.run(cmd + ["--step", "3:a", "--step", "2:a+right", "--capture", "--step", "1",
                          "--step", "1:a", "--seed", "17"], cwd=root, check=True, timeout=15)
    data = json.loads(report.read_text(encoding="utf8"))
    assert data["seed"] == 17 and data["debug"] == data["steps"][-1]["debug"]
    assert all(0 <= s["step_ms"]["p95"] <= s["step_ms"]["peak"] for s in data["steps"])
    assert [s["frame"] for s in data["steps"]] == [3, 5, 6, 7]
    assert [s["debug"]["counts"] for s in data["steps"]] == [
        [1, 0, 3, 0], [1, 0, 5, 2], [1, 1, 5, 2], [2, 1, 6, 2]]
    assert list(root.glob("trace.json.*.png")) == [root / "trace.json.5.png"]


def verify(root, gl):
    src = BUILD / "devkit/examples/orbit"
    base, expected = play(PLAYER, root, "reference", "--cart", src)
    assert base["debug"]["mode"] == "orbit" and not base["audio"]
    folder = root / "one file"
    folder.mkdir()
    icon = root / "test.png"
    Image.new("RGBA", (128, 64), (240, 180, 90, 255)).save(icon)
    one = export_game(src, folder / "test game.exe", single=True, title="星轨 · Orbit",
                      cell=16, lang="zh", icon=icon, fullscreen=True)
    if gl:
        win, image = play(PLAYER, root, "window", "--cart", src, "--profile", gl=True)
        timings = win["window_ms"]
        assert timings["samples"] == 29
        for phase in ("step", "submit", "swap", "frame"):
            t = timings[phase]
            assert 0 <= t["p50"] <= t["p95"] <= t["p99"] <= t["max"]
        assert win["debug"] == base["debug"]
        assert not ImageChops.difference(image, expected).getbbox()
        state, embedded = play(one, root, "single-window", "--windowed", gl=True)
        assert state["debug"] == base["debug"] and not state["fullscreen"]
        assert not ImageChops.difference(embedded, expected).getbbox()
        print("player GL OK, audio device", win["audio"])
        return

    scenario(root)
    report = root / "launch.json"
    notice = root / "notice.txt"
    subprocess.run([one, "--notices", notice], cwd=root, check=True, timeout=10)
    assert "sol2" in notice.read_text(encoding="utf8")
    temp = root / "private"
    temp.mkdir()
    env = dict(os.environ, TMP=str(temp), TEMP=str(temp))
    subprocess.run([one, "--headless", "--frames", "2", "--report", report,
                    "--save-dir", root / "saves"], env=env, cwd=root, check=True, timeout=30)
    launch = json.loads(report.read_text(encoding="utf8"))
    assert launch["build_mode"] == "release"
    debug = export_game(src, root / "debug.exe", single=True, mode="debug", cell=24)
    subprocess.run([debug, "--headless", "--frames", "2", "--report", report,
                    "--save-dir", root / "debug-saves"], cwd=root, check=True, timeout=30,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    probe = json.loads(report.read_text(encoding="utf8"))
    assert probe["build_mode"] == "debug" and probe["cell"] == 24 and probe["debug"] == launch["debug"]
    assert launch["cell"] == 16 and launch["fullscreen"] and launch["title"] == "星轨 · Orbit"
    assert not list(temp.iterdir()) and list(folder.iterdir()) == [one]
    state, embedded = play(one, root, "single", "--windowed")
    assert state["debug"] == base["debug"] and state["cell"] == 12 and not state["fullscreen"]
    assert not ImageChops.difference(embedded, expected).getbbox()
    package = export_game(src, root / "game.zip")
    try:
        export_game(src, package)
    except FileExistsError:
        pass
    else:
        raise AssertionError("export overwrote an existing archive")
    with zipfile.ZipFile(package) as z:
        assert z.testzip() is None
        assert {n for n in z.namelist() if n.endswith(".exe")} == {"orbit/orbit.exe"}
        assert all("/saves/" not in n and "/carts/" not in n and "/devkit/" not in n
                   for n in z.namelist())
        z.extractall(root / "stand alone")
    game = root / "stand alone/orbit"
    actual, image = play(game / "orbit.exe", root, "standalone")
    assert base == actual
    assert not ImageChops.difference(image, expected).getbbox()
    assert not (game / "saves").exists()

    # 不经过开发版控制通道，直接验证独立宿主的存档持久化及包内资源。
    cart = root / "probe.phos"
    for revision in ("first", "second"):
        with zipfile.ZipFile(cart, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.lua", 'return {id="probe",name="Probe",phos_api=15,save=true,entry="main.lua"}')
            z.writestr("label.lua", 'return "' + revision + '"')
            z.writestr("main.lua", """
local label = require("label")
function init()
  local n = (phos.save.read("counter") or 0) + 1
  assert(phos.save.write("counter",n))
  phos.observe({n=function()return n end, label=function()return label end})
end
function update() end
function draw() phos.screen.print(2,2,label,phos.color.white) end
""")
        state, _ = play(game / "orbit.exe", root, "save-" + revision, "--cart", cart)
        assert state["debug"] == {"label": revision, "n": 1 if revision == "first" else 2}
    cart.write_bytes(b"invalid archive")
    result = subprocess.run([PLAYER, "--cart", cart, "--headless", "--frames", "1",
                             "--save-dir", root / "saves"], timeout=10, capture_output=True)
    assert result.returncode == 1
    print("standalone export / saves / package replacement OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gl", action="store_true")
    gl = parser.parse_args().gl
    if gl:
        OUT = OUT / "gl"
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as temp:
        verify(Path(temp), gl)
