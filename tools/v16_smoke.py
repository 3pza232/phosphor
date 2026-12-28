"""API 16 运行时契约，在 build 下运行。"""

import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from phos import Host

OUT = Path("tests-out/v16").resolve()
SOURCE = r"""
local G,C = phos.gfx,phos.color
local phase, group = 0, nil
local function contracts()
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
    phase=2
  end
end
function draw() end
"""


def exercise(root):
    path = root / "nextgen"
    path.mkdir()
    (path / "manifest.lua").write_text(
        'return {id="nextgen",name="API",entry="main.lua",phos_api=16}', encoding="utf8")
    (path / "main.lua").write_text(SOURCE, encoding="utf8")
    for name in ("a", "b"):
        Image.new("RGBA", (8, 8), (40, 56, 73, 255)).save(path / (name + ".png"))
    packed = root / "nextgen.phos"
    subprocess.run(["./phosphor.exe", "--pack", path, "--out", packed], check=True)
    for item in (path, packed):
        with Host(cart=item.as_posix(), log_path=str(OUT / "api.log")) as host:
            for _ in range(3):
                host.send("cart.reload")
            for _ in range(100):
                host.step(4)
                state = host.state()
                assert state.get("debug"), state.get("error")
                if state["debug"]["phase"] == 2:
                    break
            else:
                raise AssertionError("preload never finished")
        print(item.name, "OK")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as temp:
        exercise(Path(temp))
