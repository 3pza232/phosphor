"""API 16 运行时契约，在 build 下运行。"""

import json
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops

from phos import DEFAULT_CONFIG, Host, screen_crop
from perf_budget import peak_working_set

OUT = Path("tests-out/v16").resolve()
SOURCE = r"""
local G,C = phos.gfx,phos.color
local phase, group = 0, nil
local function contracts()
  local pool=G.particles(50,42)
  local fx=G.canvas(15,2)
  local red,blue=C.rgb(255,0,0),C.rgb(0,0,255)
  local style={speed=0,life=2,end_color=blue,end_opacity=1,curve="smooth",blend="add"}
  pool:emitter(0,0,10,red,style)
  pool:update(.5,10,0)
  pool:stop()
  pool:update(.1)
  assert(pool.count==5)
  pool:draw(fx)
  local point,alpha=fx:get(2,0)
  assert(alpha==1 and point.r>0 and point.b>0)
  pool:draw(fx)
  local again=fx:get(2,0)
  assert(again.r==255 and again.b==math.min(255,point.b*2))
  local other=G.particles(50,42)
  other:emitter(0,0,10,red,style)
  for i=1,30 do other:update(1/60,i/3,0) end
  other:stop()
  other:update(.1)
  assert(other.count==pool.count)
  fx:clear()
  other:draw(fx)
  for i=1,10 do
    local c,opacity=fx:get(i,0)
    assert(opacity==1-i%2)
    if i==2 then assert(c.r==point.r and c.b==point.b) end
  end
  assert(not pcall(pool.emitter,pool,0,0,0,red))
  assert(not pcall(pool.emit,pool,0,0,1,blue,{blend="unknown"}))
  pool:update(3)
  assert(pool.count==0)
  fx:release()
  local w=phos.collision.world({cell=4})
  local a=w:add({x=-20,w=1,h=1,bounce=1})
  local b=w:add({w=.25,h=20,mass=0})
  w:impulse(a,500,0)
  local hits,left=w:step(.1)
  assert(#hits==1 and left==0 and hits[1].a==a and hits[1].b==b)
  assert(hits[1].nx==1 and hits[1].t<.04 and w:body(a).vx==-500)
  w:rotate(b,.5)
  assert(w:body(b).angle==.5 and w:remove(b) and not w:remove(b))
  assert(not pcall(w.body,w,b) and not pcall(w.add,w,{w=-1,h=2}))
  local clips={idle=G.animation({{frame=1,time=1}}),run=G.animation({{frame=2,time=.15,event="step"}},false)}
  local anim=G.animator(clips,"idle")
  assert(not anim:play("idle") and anim:play("run",.2,"smooth"))
  assert(anim.state=="run" and anim.frame==2 and anim.blend==0)
  anim.paused=true
  anim:update(1)
  assert(anim.blend==0)
  anim.paused=false
  assert(#anim:update(.1)==0 and math.abs(anim.blend-.5)<.001)
  local src,dst=G.canvas(2,1),G.canvas(1,1)
  src:plot(0,0,C.rgb(255,0,0))
  src:plot(1,0,C.rgb(0,0,255))
  local sheet=G.atlas(src,1,1)
  anim:draw(sheet,dst,0,0)
  local col,a=dst:get(0,0)
  assert(a==1 and col.r==128 and col.b==127)
  src:clear()
  src:plot(0,0,C.rgb(255,0,0))
  dst:clear()
  anim:draw(sheet,dst,0,0)
  col,a=dst:get(0,0)
  assert(col.r==255 and a>.49 and a<.51)
  assert(anim:update(.1)[1]=="step" and anim.finished and anim.blend==1)
  assert(anim:play("run",0,"linear",true) and not anim.finished)
  assert(not pcall(anim.play,anim,"unknown") and anim.state=="run")
  assert(phos.math.ease("in_quad",.5)==.25)
  sheet:release()
  src:release()
  dst:release()
end
function init()
  contracts()
  assert(not pcall(G.preload, {}))
  local batch=G.preload({"a.png","b.png"})
  batch:release()
  batch:release()
  assert(not pcall(batch.poll,batch))
  group=G.preload({"a.png","b.png","a.png"})
  assert(not pcall(G.preload, {"b.png"}))
  phos.observe({phase=function() return phase end})
end
function update()
  if phase==2 then return end
  local ready,n,total,err=group:poll()
  assert(n>=0 and n<=total)
  if phase==0 then
    assert(err=="" and total==2)
    if not ready then return end
    local image=group:image("a.png")
    local other=G.image("a.png")
    assert(G.resources().decodes==2 and image.width==8 and G.resources().pixels==128)
    assert(G.resources().pending_pixels==0 and G.resources().peak_pending_pixels==128)
    group:release()
    assert(G.resources().pixels==64)
    other:release()
    image:release()
    assert(G.resources().pixels==0)
    phase=1
    group=G.preload({"a.png","missing.png"})
  elseif err~="" then
    assert(not ready and not pcall(group.image,group,"a.png"))
    group:release()
    assert(G.resources().pixels==0)
    assert(G.resources().pending_pixels==0)
    if phase==1 then
      phase=3
      local keep=G.image("large0.png")
      group=G.preload({"large0.png","large1.png","large2.png","large3.png","large4.png"})
      keep:release()
    else
      assert(err:find("group exceeds pixel budget",1,true) and n==3 and total==5,err)
      assert(G.resources().peak_pending_pixels==2*960*540)
      phase=2
    end
  end
end
function draw() end
"""


def images(path):
    for name in ("a", "b"):
        Image.new("RGBA", (8, 8), (40, 56, 73, 255)).save(path / (name + ".png"))
    for i in range(5):
        Image.new("RGBA", (960, 540), (i, 90, 21, 255)).save(path / f"large{i}.png")


def exercise(root):
    path = root / "nextgen"
    path.mkdir()
    (path / "manifest.lua").write_text(
        'return {id="nextgen",name="API",entry="main.lua",phos_api=16}', encoding="utf8")
    (path / "main.lua").write_text(SOURCE, encoding="utf8")
    images(path)
    packed = root / "nextgen.phos"
    subprocess.run(["./phosphor-shell.exe", "--pack", path, "--out", packed], check=True)
    for item in (path, packed):
        with Host(cart=item.as_posix(), log_path=str(OUT / "api.log")) as host:
            for _ in range(3):
                host.send("cart.reload")
            for _ in range(100):
                host.step(4)
                state = host.state()
                assert state.get("debug"), state.get("last_error")
                if state["debug"]["phase"] == 2:
                    break
            else:
                raise AssertionError("preload never finished")
        print(item.name, "OK")


def released_batches(root):
    """让后台解码完成但不 poll，保留已 release 的 Lua 句柄，检查真实进程内存。"""
    path = root / "nextgen"
    (path / "main.lua").write_text("""
local G, held, batch, run = phos.gfx, {}, nil, false
function init()
    phos.observe({count=function() return #held end})
end
function update()
    if phos.input.pressed("a") then run=true end
    if not run or #held == 52 then return end
    batch = batch or G.preload({"large0.png"})
    if G.resources().pending_pixels > 0 then
        batch:release()
        held[#held+1] = batch
        batch = nil
        assert(G.resources().pending_pixels == 0)
    end
end
function draw() end
""", encoding="utf8")
    with Host(cart=str(path), log_path=str(root / "released.log")) as host:
        host.step(3)
        before = peak_working_set(host.pid)
        host.inject_key("a")
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            host.step(4)
            if host.state()["debug"]["count"] == 52:
                break
            time.sleep(.01)
        else:
            raise AssertionError("preload release timed out")
        after = peak_working_set(host.pid)
        # 52 张图约 103 MiB。留出分配器、后台线程和主机缓存的正常波动。
        if before is not None and after is not None:
            print(f"52 released handles, peak working set growth {after - before:.2f} MiB")
            assert after - before < 48, (before, after)


def play(item, skin, lang):
    cfg = OUT / f"bankshot-{skin}-{lang}.json"
    theme = dict(DEFAULT_CONFIG["theme"], skin=skin, language=lang)
    cfg.write_text(json.dumps(dict(DEFAULT_CONFIG, theme=theme)), encoding="utf8")
    with Host(cart=item.as_posix(), config=str(cfg), log_path=str(cfg.with_suffix(".log"))) as host:
        def shot(stage):
            path = OUT / f"{skin}-{lang}-{stage}.png"
            host.send("screenshot", path=path.as_posix())
            with Image.open(path) as image:
                return screen_crop(image.convert("RGB"), host.state()["viewport"])

        host.step(3)
        assert host.state()["debug"]["mode"] == "aim"
        host.key("b")
        host.step(60)
        assert host.state()["debug"]["mode"] == "miss"
        shot("miss")
        for key in ("b", "a", "right", "right", "a", "b"):
            host.key(key)
        host.step(60)
        mid = host.state()["debug"]
        assert mid["mode"] == "flight" and mid["turns"] == 2 and mid["particles"] > 0, mid
        flight = shot("flight")
        host.step(60)
        final = host.state()["debug"]
        assert final["mode"] == "win" and final["turns"] == 3 and final["beacon"] == "lit", final
        assert final["particles"] > 0
        shot("win")
        host.key("b")
        reset = host.state()["debug"]
        assert reset["mode"] == "aim" and reset["selected"] == 1 and reset["particles"] == 0
        print(item.name, skin, lang, "miss / win / replay OK")
        return flight


def bankshot(root):
    src, packed = Path("devkit/examples/bankshot"), root / "bankshot.phos"
    subprocess.run(["./phosphor-shell.exe", "--pack", src, "--out", packed], check=True)
    for item in (src, packed):
        subprocess.run(["./phosphor-shell.exe", "--check-cart", item], check=True)
    ref = play(src, "default", "zh")
    actual = play(packed, "inkstone", "zh")
    assert not ImageChops.difference(ref, actual).getbbox()
    play(packed, "inkstone", "en")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as temp:
        exercise(Path(temp))
        released_batches(Path(temp))
        bankshot(Path(temp))
