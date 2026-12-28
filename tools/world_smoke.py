"""API 11 图集、动画、地图、光源与粒子回归。在 build 下运行。"""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops

from phos import DEFAULT_CONFIG, Host


OUT = Path("tests-out/world").resolve()
PROBE = """
local G, C = phos.gfx, phos.color
local ok = false

function init()
  local a = G.atlas("tiles.png", 2, 2)
  local b = G.atlas("tiles.png", 1, 1)
  assert(a.count == 2 and b.count == 8 and a.width == 2 and a.height == 2)
  local stats = G.resources()
  assert(stats.pixels == 8 and stats.cached == 1 and stats.hits == 1)
  local dst = G.canvas(32, 16)
  local independent = G.png("tiles.png")
  independent:clear(C.rgb(0,255,0))
  a:draw(dst, 2, 0, 0)
  assert(dst:get(0, 0).b == 255)
  local live = G.atlas(independent, 2, 2)
  live:draw(dst, 2, 0, 0)
  assert(dst:get(0, 0).g == 255)
  independent:clear(C.rgb(255,0,0))
  live:draw(dst, 1, 0, 0)
  assert(dst:get(0, 0).r == 255)
  assert(not pcall(G.atlas,"missing.png",1,1))
  assert(not pcall(G.atlas,independent,3,1))
  assert(not pcall(a.draw,a,dst,0,0,0))
  local map = G.tilemap(a, {"a#..","..#."}, {a=1,["#"]=2,["."]=0})
  assert(map.width == 4 and map.height == 2)
  assert(map:draw(dst,1,0) == 3 and map:draw(dst,8,0) == 0)
  assert(map:get(1,0) == 2 and not pcall(map.get,map,-1,0))
  local walls = map:collision({2})
  map:set(1,0,0)
  assert(walls:blocked(1,0) and not map:collision({2}):blocked(1,0))
  assert(not pcall(G.tilemap,a,{"A"},{}))
  assert(not pcall(G.tilemap,a,{false},{}))
  assert(not pcall(G.animation,{false}))
  assert(not pcall(G.animation,{{frame=1}}))
  local clip = G.animation({{frame=1,time=.1,event="a"},{frame=2,time=.1,event="b"}},false)
  clip.paused = true
  assert(#clip:update(1) == 0 and clip.frame == 1)
  clip.paused = false
  local events = clip:update(.25)
  assert(clip.finished and clip.frame==2 and table.concat(events)=="ab")
  assert(#clip:update(.5)==0)
  clip:reset()
  assert(not clip.finished and clip.frame==1)
  assert(not pcall(G.animation,{{frame=1,time=0}}))
  local lamp = G.light(walls,8,16)
  dst:clear()
  lamp:draw(dst,3,4,C.text)
  local _,lit=dst:get(5,4)
  local _,shadow=dst:get(18,4)
  assert(lit>0 and shadow==0)
  local another = G.light(phos.collision.grid({"....","...."}),8,16)
  another:draw(dst,18,4,C.text,{angle=0,arc=1,view_x=2})
  local _,right=dst:get(19,4)
  assert(right>0)
  local p=G.particles(4,42)
  assert(p:emit(5,4,8,C.accent,{speed=5,life=.3,gravity=10})==4)
  assert(p.count==4 and p:emit(0,0,1,C.text)==0)
  p:update(.1)
  p:draw(dst)
  p:update(.3)
  assert(p.count==0)
  assert(type(C.key())=="string")
  ok=true
  phos.observe({ok=function()return ok end})
end
function update() end
function draw() end
"""


def cli(*args):
    p = subprocess.run(["./phosphor-shell.exe", *args], capture_output=True, timeout=30)
    if p.returncode:
        raise RuntimeError((p.stdout + p.stderr).decode("utf-8", errors="replace"))


def probe():
    with TemporaryDirectory(dir=OUT) as tmp:
        path = Path(tmp) / "world"
        path.mkdir()
        (path / "manifest.lua").write_text('return {id="world",name="World",entry="main.lua",phos_api=11}')
        (path / "main.lua").write_text(PROBE, encoding="utf-8")
        tiles = Image.new("RGBA", (4,2), (255,0,0,255))
        tiles.paste((0,0,255,255), (2,0,4,2))
        tiles.save(path / "tiles.png")
        packed = Path(tmp) / "world.phos"
        cli("--pack", path, "--out", packed)
        for target in [path, packed]:
            with Host(cart=target.as_posix(), log_path=str(OUT/"probe.log")) as h:
                h.step(40)
                state = h.state()
                assert state.get("debug", {}).get("ok"), state
    print("world probe OK")


def play(cart, skin, language):
    cfg = OUT / f"tour-{skin}.json"
    theme = dict(DEFAULT_CONFIG["theme"], skin=skin, language=language)
    cfg.write_text(json.dumps(dict(DEFAULT_CONFIG, theme=theme)), encoding="utf-8")
    with Host(cart=cart.as_posix(), config=str(cfg), log_path=str(cfg.with_suffix(".log"))) as h:
        def shot(name):
            path = OUT / f"{skin}-{name}.png"
            h.send("screenshot", path=path.as_posix())
            with Image.open(path) as img:
                return img.convert("RGB")

        h.step(40)
        h.send("cart.reload")
        h.step(20)
        assert h.state()["debug"]["lamp"]
        lit = shot("on")
        h.key("b")
        assert not h.state()["debug"]["lamp"]
        assert ImageChops.difference(lit, shot("off")).getbbox()
        h.key("b")
        h.key("a")
        assert h.state()["debug"]["mode"] == "walk"
        for i, frames in enumerate([64, 166, 185], 1):
            h.inject_key("right", frames)
            h.step(frames)
            state = h.state()["debug"]
            assert state["near"] == i, state
            h.key("a")
            h.step(16)
            state = h.state()["debug"]
            assert state["mode"] == "repair" and state["sparks"] > 0, state
            h.step(35)
            state = h.state()["debug"]
            assert state["online"] == i, state
        assert state["mode"] == "online", state
        h.key("a")
        state = h.state()["debug"]
        assert state["mode"] == "walk" and state["online"] == 0 and state["x"] == 111, state
    print(f"relay {skin}/{language} OK")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    probe()
    source = Path("devkit/examples/relay")
    packed = OUT / "relay.phos"
    cli("--check-cart", source)
    cli("--pack", source, "--out", packed)
    cli("--check-cart", packed)
    play(source, "default", "zh")
    play(packed, "inkstone", "en")


if __name__ == "__main__":
    main()
