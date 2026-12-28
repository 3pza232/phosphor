"""API 10 / 12 图形验收。构建目录下运行，--gl 额外核对真实窗口。"""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image

from phos import Host, cell_rect, screen_crop


# 独立探针用固定色验证合成顺序，主题热更新由 prism 示例覆盖。
PROBE = """
local gfx, S, C = phos.gfx, phos.screen, phos.color
local red, green, blue = C.rgb(255,0,0), C.rgb(0,255,0), C.rgb(0,0,255)
local seen, visible = 0, true
local base, overlay, region, pixels, fx
function init()
  local grid = phos.collision.grid({"..#", "..."})
  local hit,t,nx,ny,x,y = grid:cast(.5,.5,3,0)
  assert(hit and t==.5 and nx==-1 and ny==0 and x==2 and y==0 and grid:blocked(2,0))
  assert(phos.collision.boxes(0,0,1,1,1,0,2,2))
  assert(not phos.collision.circles(0,0,1,3,4,3))
  hit,t,nx,ny = phos.collision.segment_box(0,0,10,0,5,-1,2,2)
  assert(hit and t==.5 and nx==-1 and ny==0)
  local M = phos.math
  assert(M.clamp(-1,0,1)==0 and M.lerp(3,5,.5)==4 and M.smoothstep(0,2,1)==.5)
  assert(M.distance(0,0,3,4)==5)
  local u,v = M.normalize(0,0)
  assert(u==0 and v==0)
  local cam = gfx.camera(320,180)
  cam.x,cam.y,cam.zoom=30,25,2
  u,v=cam:screen(33,22)
  assert(u==166 and v==84)
  u,v=cam:world(u,v)
  assert(u==33 and v==22)
  local idx,done = gfx.frame(.5,8,4,false)
  assert(idx==4 and done and gfx.frame(.5,8,4)==1)
  assert(not pcall(gfx.canvas,961,540))
  assert(not pcall(gfx.canvas,960,541))
  assert(not pcall(gfx.canvas,0,1))
  assert(not gfx.png("missing.png") and not gfx.png("main.lua"))
  local img = assert(gfx.png("atlas.png"))
  assert(img.width==2 and img.height==1)
  local c,a = img:get(1,0)
  assert(c.g==255 and math.abs(a-128/255)<.001)
  local small = gfx.canvas(8,4)
  small:blit(img,0,0,{scale=2,flip=true})
  c,a=small:get(0,1)
  assert(c.g==255 and a>.49 and a<.51)
  small:sprite(2,1,{"..目"},{["目"]=blue})
  assert(small:get(4,1).b==255)
  assert(not pcall(small.indexed,small,"xx",{}))
  small:indexed(string.rep(string.char(0,255),16),{[0]=green,[255]=blue})
  assert(small:get(0,0).g==255 and small:get(1,0).b==255)
  assert(not pcall(small.indexed,small,string.rep("a",32),{[1.5]=green}))
  assert(small:get(0,0).g==255)
  local camera = gfx.camera3d(8,4,math.pi/2,.1,40)
  local model = gfx.mesh()
  model:box(0,0,0,2,2,2,C.rgb(255,255,255))
  camera:look_at(0,0,-3,0,0,0)
  small:clear(red)
  camera:draw(small,model,0,0,0,{texture=img})
  assert(small:depth(3,2)==math.huge and small:get(3,2).r==255 and small:get(4,2).g==255)
  local depth = small:depth(4,2)
  local wx,wy,wz = camera:unproject(4.5,2.5,depth)
  local px,py,pz,on = camera:project(wx,wy,wz)
  assert(on and math.abs(px-4.5)<1e-6 and math.abs(py-2.5)<1e-6 and math.abs(pz-2)<1e-6)
  local dx,dy,dz = camera:ray(4,2)
  assert(dx==0 and dy==0 and dz==1)
  assert(not pcall(camera.draw,camera,small,model,0,0,0,{texture=small}))
  assert(not pcall(camera.draw,camera,img,model,0,0,0))
  assert(not pcall(model.triangle,model,{0,1},{1,0,0},{0,0,1},red))
  assert(not pcall(gfx.camera3d,8,4,1,4,3))
  assert(not pcall(camera.look_at,camera,1,1,1,1,1,1))
  small:clear()
  assert(small:depth(4,2)==math.huge)
  local quota={}
  for i=1,7 do quota[i]=gfx.canvas(640,360) end
  assert(not pcall(gfx.canvas,640,360))
  phos.layer.create("base",{z=1})
  fx=phos.layer.create("fx",{z=2})
  region=phos.ui.region(40,18,5,5,{layer="fx"})
  base,overlay=gfx.canvas(320,180),gfx.canvas(160,90)
  pixels=S.pixels()
  assert(not pcall(base.present,base,"absent"))
  assert(not pcall(pixels.flush,pixels,"absent"))
  phos.layer.create("tmp")
  local stale=phos.ui.region(0,0,4,4,{layer="tmp"})
  phos.layer.remove("tmp")
  assert(not pcall(pixels.flush,pixels,stale))
  phos.observe({seen=function() return seen end})
end
function update()
  if phos.input.pressed("a") then visible=not visible end
  if phos.input.pressed("b") then fx.visible=not fx.visible end
end
function draw()
  S.clear()
  S.print(0,0,"<<<")
  phos.ui.render{kind="hint",rect={x=1,y=1,w=14,h=2},overflow="wrap",fg="accent",
                 bindings={{"a","ONE"},{"space","TWO"}},input=false}
  local _,ink=S.get(1,1)
  assert(ink.r==C.accent.r and ink.g==C.accent.g and ink.b==C.accent.b)
  base:clear(red)
  base:present("base")
  base:clear(green)
  overlay:clear()
  overlay:rect(0,0,80,45,blue,.5)
  overlay:rect(80,45,80,45,green)
  if visible then overlay:present("fx") end
  for j=0,1 do for i=0,1 do pixels:plot(i,j,blue) end end
  assert(pixels:flush(region)==0)
  pixels:plot(22,20,green)
  assert(pixels:flush("fx")==0)
  assert(S.get(40,18)==" " and S.get(11,10)==" ")
  seen=seen+1
end
"""


def check(cart, gl, out):
    with Host(cart=cart.as_posix(), headless=not gl, timeout=30,
              log_path=str(out / "host.log")) as host:
        host.step(45)
        state = host.state()
        assert state.get("mode") == "PLAYING" and state["debug"]["seen"] > 0, state
        payload = host.send("screen.read")
        row, col = next((y, line.index("<<<")) for y, line in enumerate(payload["lines"]) if "<<<" in line)
        grid = (payload["width"], payload["height"])
        assert "[A] ONE" in payload["lines"][row+1]
        assert "[SPACE] TWO" in payload["lines"][row+2]

        def shot(name):
            path = out / (name + ".png")
            host.send("frame.read" if gl else "screenshot", path=path.as_posix())
            with Image.open(path) as image:
                return screen_crop(image.convert("RGB"), state["viewport"])

        def sample(image, x, y):
            a, b, c, d = cell_rect(col + x, row + y, image.size, grid)
            return image.getpixel((int((a+c)/2), int((b+d)/2)))

        full = shot("visible")
        r, g, b = sample(full, 8, 8)
        assert min(r, b) > 60 and g < 8 and abs(r-b) < 38, (r,g,b)
        assert sample(full, 60, 32)[1] > 140
        assert sample(full, 60, 8)[0] > 140
        assert sample(full, 40, 18)[2] > 120
        host.key("b")
        hidden = shot("hidden")
        assert sample(hidden, 60, 32)[0] > 140 and sample(hidden, 40, 18)[2] < 10
        host.key("b")
        host.key("a")
        assert sample(shot("not-submitted"), 60, 32)[0] > 140


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gl", action="store_true")
    args = parser.parse_args()
    out = Path("tests-out/graphics", "gl" if args.gl else "cpu").resolve()
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        cart = Path(tmp) / "probe"
        cart.mkdir()
        (cart / "manifest.lua").write_text('return {id="probe",name="Probe",entry="main.lua",phos_api=12}')
        (cart / "main.lua").write_text(PROBE, encoding="utf-8")
        atlas = Image.new("RGBA", (2, 1))
        atlas.putpixel((1, 0), (0, 255, 0, 128))
        atlas.save(cart / "atlas.png")
        packed = Path(tmp) / "probe.phos"
        subprocess.run(["./phosphor-shell.exe", "--pack", cart, "--out", packed], check=True, timeout=20)
        check(packed, args.gl, out)
    with Host(cart="devkit/examples/prism", log_path=str(out / "prism.log")) as host:
        host.step(45)
        host.key("a")
        paused = host.state()["debug"]
        host.step(12)
        assert not paused["running"] and host.state()["debug"] == paused
        host.key("left")
        host.key("b")
        changed = host.state()["debug"]
        assert not changed["lamp"] and changed["angle"] != paused["angle"]
    print("API 10 / 12 graphics OK")


if __name__ == "__main__":
    main()
