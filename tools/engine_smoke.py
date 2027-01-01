"""API 15 资源、文字、变换、存档和独立运行库回归。在 build 下运行。"""

import argparse
import json
import os
import subprocess
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops

from phos import DEFAULT_CONFIG, Host, screen_crop

OUT = Path("tests-out/engine").resolve()
MAIN = r"""
local G,C,S = phos.gfx,phos.color,phos.save
local dst,saved
local images={}
function init()
  local n = 9007199254740993
  saved = S.read("numbers")
  if saved then
    assert(saved[1]==n and saved[2]==math.maxinteger and saved[3]==math.mininteger)
  else
    assert(S.write_many({numbers={n,math.maxinteger,math.mininteger,0.25}}))
    local code=S.export()
    assert(S.erase("numbers") and S.import(code))
    local t=S.read("numbers")
    assert(t[1]==n and t[2]==math.maxinteger and t[3]==math.mininteger and t[4]==0.25)
  end
  assert(S.measure(n)==16)
  -- 引用共享子表时仍按展开后的 JSON 计费，测量不该为每个引用复制整棵树。
  local row, grid = {}, {}
  local text = string.rep("x",4096)
  for i=1,64 do row[i]=text end
  for i=1,96 do grid[i]=row end
  local row_bytes = 1 + 64 * (4096 + 3)
  assert(S.measure(grid)==1 + 96 * (row_bytes + 1))
  assert(not S.write("grid",grid))
  local child={x=1}
  local shared={child,child}
  assert(S.measure(shared)==17 and S.write("shared",shared))
  local deep={}; local node=deep
  for i=2,8 do node[1]={};node=node[1] end
  assert(S.measure(deep)==16 and S.write("deep",deep))
  node[1]={}
  assert(S.measure(deep)==-1 and not S.write("deep",deep))
  local cycle={};cycle[1]=cycle
  assert(S.measure(cycle)==-1 and not S.write("cycle",cycle))
  local near={string.rep("x",4092)}
  assert(S.measure(near)==4096 and S.write("near",near))
  near[1]=near[1].."x"
  assert(S.measure(near)==4097 and not S.write("near",near))
  local bad={[string.char(255)]=1,[string.char(254)]=2}
  local keys={["X\0A"]=1,["X\0B"]=2,[1.333333]=3,[1.333334]=4,[0.1]=5}
  assert(S.write("keys",keys))
  local prior=S.export()
  assert(S.measure(bad)==-1 and not S.write("bad",bad))
  assert(not S.write_many({numbers=false,bad=bad}) and S.export()==prior)
  assert(S.slot(0) and S.read("shared")[2].x==1 and #S.read("near")[1]==4092)
  keys=S.read("keys")
  assert(keys["X\0A"]==1 and keys["X\0B"]==2 and keys["0.1"]==5)
  assert(keys["1.333333"]==3 and keys["1.333334"]==4)
end

-- 冷启动时一次打开 129 个独立文件容易触发单次调用的 100 ms 看门狗。
-- 按帧分摊磁盘读取，保留全部引用，继续验证超过 128 张时的缓存与释放。
function update()
  if dst then return end
  for i=#images+1,math.min(#images+8,129) do images[i]=G.image(i..".png") end
  if #images<129 then return end
  local a=G.atlas("129.png",2,2)
  local b=G.atlas(images[129],2,2)
  assert(G.resources().decodes==129 and G.resources().hits==1)
  for _,img in ipairs(images) do img:release(); img:release() end
  local map=G.tilemap(a,{"x"},{x=1})
  a:release(); b:release()
  assert(G.resources().pixels==8)
  local tmp=G.canvas(4,4)
  assert(map:draw(tmp)==1)
  assert(not pcall(a.draw,a,tmp,1,0,0))
  map:release()
  assert(G.resources().cached==0)
  local source=G.png("1.png")
  local live=G.atlas(source,2,2)
  source:release()
  assert(not pcall(source.clear,source))
  live:draw(tmp,1,0,0)
  live:release()
  tmp:triangle(0,0,1,4,0,1,4,4,1,C.white)
  assert(G.resources().depth_bytes==128)
  tmp:release()
  assert(G.resources().pixels==0)
  for i=1,12 do local transient=G.canvas(640,360); transient=nil end
  collectgarbage("collect")
  local pinned={}
  for i=1,8 do pinned[i]=G.canvas(640,360) end
  assert(not pcall(G.canvas,1,1))
  for _,img in ipairs(pinned) do img:release() end
  assert(G.resources().pixels==0 and G.resources().failures==1)

  local src=G.image("1.png")
  dst=G.canvas(160,90)
  local sprite=G.atlas(src,2,2)
  sprite:draw(dst,1,10,10,{angle=math.pi/2,pivot_x=1,pivot_y=1,opacity=0.5})
  local c,alpha=dst:get(10,9)
  assert(c.r==255 and c.g==0 and math.abs(alpha-128/255)<0.001)
  assert(dst:get(10,10).g==255 and dst:get(9,9).b==255)
  dst:blit(src,15,15,{w=2,h=2,flip_y=true,multiply=C.rgb(255,255,120)})
  assert(dst:get(15,15).b==120)
  dst:blit(src,18.5,15.5,{w=2,h=2,sx=1.5,sy=0.5,tint=C.rgb(47,55,83)})
  assert(dst:get(18,15).r==47 and dst:get(20,15).b==83)
  assert(not pcall(dst.blit,dst,src,0,0,{angle=0/0}))
  assert(not pcall(dst.blit,dst,src,0,0,{scale=0}))
  assert(not pcall(dst.blit,dst,src,0,0,{pivot_x=1,anchor_x=0}))
  local opts={size=15,line_height=19,align="center",valign="baseline",
              outline={width=1,color=C.rgb(255,40,10)},
              shadow={dx=3,dy=3,color=C.rgb(20,255,30),opacity=0.75}}
  local m=G.measure_text("A蜂g\n42",opts)
  assert(m.width>15 and m.lines==2 and m.baseline==0 and m.height==34)
  assert(m.bounds.w==m.ink_bounds.w+4 and m.bounds.x<0 and m.bounds.y<0)
  assert(G.measure_text(" ").width>0 and G.measure_text(" ").ink_bounds.w==0)
  assert(not pcall(G.measure_text,"x",{size=0}))
  assert(not pcall(G.measure_text,"x",{align="bad"}))
  dst:text(80,36,"A蜂g\n42",C.rgb(255,255,255),opts)
  local colors={0,0,0}
  for y=12,70 do for x=45,115 do
    local v,t=dst:get(x,y)
    if t>0 then
      assert(x>=80+m.bounds.x and x<80+m.bounds.x+m.bounds.w)
      assert(y>=36+m.bounds.y and y<36+m.bounds.y+m.bounds.h)
      local i=v.g>v.r and 1 or v.r>v.g and 2 or 3
      colors[i]=colors[i]+1
    end
  end end
  assert(colors[1]>0 and colors[2]>0 and colors[3]>0)
  dst:text(-1,88,"边缘",C.white)
  phos.layer.create("test")
  phos.observe({ok=function()return true end, saved=function()return saved~=nil end})
end
function draw() if dst then dst:present("test") end end
"""

WINDOW = """
local page=0
function init()
  local sample=phos.audio.sample("trial.wav")
  phos.observe({audio=phos.audio.available, sample=function()return sample end})
end
function update() if phos.input.pressed("a") then page=page+1 end end
function draw()
  if page==0 or page==6 then phos.screen.print(12,12,"? ? ? ?",phos.color.white)
  elseif page==5 then phos.screen.print(12,12,"鲸麟龟鹰",phos.color.white)
  else
    for j=0,15 do
      local s=""
      for i=0,39 do s=s..utf8.char(0x4e00+(page-1)*640+40*j+i) end
      phos.screen.print(0,j,s,phos.color.white)
    end
  end
end
"""


def cart(root, name, script):
    path = root / name
    path.mkdir()
    (path / "manifest.lua").write_text(
        'return {id="' + name + '",name="Trial",entry="main.lua",phos_api=15,save=true}')
    (path / "main.lua").write_text(script, encoding="utf8")
    return path


def window_test(root):
    a = cart(root, "good", WINDOW)
    b = cart(root, "bad", WINDOW)
    with wave.open(str(a / "trial.wav"), "wb") as f:
        f.setparams((1, 2, 44100, 4410, "NONE", "not compressed"))
        f.writeframes(bytes(8820))
    (b / "trial.wav").write_bytes(b"invalid WAV")
    cfg = root / "config.json"
    cfg.write_text(json.dumps(dict(DEFAULT_CONFIG, crt_level=0, sfx_volume=0, music_volume=0)))
    with Host(cart=b.as_posix(), headless=False, config=str(cfg),
              log_path=str(OUT / "window.log")) as h:
        h.step(35)
        assert h.state()["debug"]["sample"] == 0
        h.send("cart.load", path=a.as_posix())
        h.step(35)
        state = h.state()["debug"]
        if os.getenv("PHOS_TEST_AUDIO") == "null":
            assert state["audio"], "测试音频后端未启动"
        if state["audio"]:
            assert state["sample"] > 0
        else:
            print("skipped audio assertion: no device")
        h.send("cart.load", path=b.as_posix())
        h.step(35)
        assert h.state()["debug"]["sample"] == 0
        frames = []
        for i in range(6):
            h.key("a")
            file = OUT / f"page{i}.png"
            h.send("frame.read", path=file.as_posix())
            if i >= 4:
                view = screen_crop(Image.open(file).convert("RGB"), h.state()["viewport"])
                w, y = view.width / 80, view.height / 45
                frames.append(view.crop((11*w, 11*y, 21*w, 14*y)))
        assert ImageChops.difference(*frames).getbbox(), "GL glyph atlas stayed full"


def exercise(root, gl):
    path = cart(root, "drawing", MAIN)
    img = Image.new("RGBA", (4, 2), (255, 0, 0, 255))
    img.putpixel((1, 0), (0, 255, 0, 255))
    img.putpixel((0, 1), (0, 0, 255, 255))
    for i in range(1, 130):
        img.save(path / f"{i}.png")
    targets = [path]
    if not gl:
        packed = root / "drawing.phos"
        subprocess.run(["./phosphor-shell.exe", "--pack", path, "--out", packed], check=True)
        targets.append(packed)
    for target in targets:
        with Host(cart=target.as_posix(), headless=not gl, extra=["--log", str(OUT / "host.log")],
                  log_path=str(OUT / "test.log")) as h:
            h.step(30)
            assert h.state()["debug"]["ok"]
            h.send("cart.reload")
            h.step(30)
            state = h.state()
            assert state["debug"]["saved"]
            file = OUT / ("gl.png" if gl else "cpu.png")
            h.send("frame.read" if gl else "screenshot", path=file.as_posix())
            view = screen_crop(Image.open(file).convert("RGB"), state["viewport"])
            region = view.crop((view.width*.35, view.height*.2, view.width*.65, view.height*.72))
            assert max(region.convert("L").getextrema()) > 128


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--gl", action="store_true")
    gl = parser.parse_args().gl
    if gl:
        OUT = OUT / "gl"
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as temp:
        if gl:
            window_test(Path(temp))
        else:
            subprocess.run(["./phosphor-engine-tests.exe"], check=True)
        exercise(Path(temp), gl)
    print("engine API 15 OK")
