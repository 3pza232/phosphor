"""Exercise the shipped control client against an installed and packed Bumble."""
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path("devkit").resolve()))
from phos import Host

OUT = Path("tests-out/bumble")


def campaign(host, label):
    def state():
        s = host.state()
        assert s.get("debug"), s.get("error")
        return s["debug"]

    def shot(name):
        host.send("screenshot", path=str(OUT / f"{label}-{name}.png"))

    host.step(35)
    assert state()["mode"] == "title"
    shot("title")
    host.mouse(70, 40)
    host.key("mouse1")
    assert state()["mode"] == "title"
    host.mouse(10, 23)
    host.key("mouse1")
    assert state()["mode"] == "slots"
    shot("slots")
    for mode in ("map", "aim"):
        host.key("a")
        assert state()["mode"] == mode
        shot(mode)
    host.mouse(24, 33.5, wheel=-1)
    host.step(2)
    board = state()["board"]
    assert board["power"] == 2 and math.isclose(board["angle"], math.pi / 4, abs_tol=1e-5), board
    host.mouse(42, 23.5, wheel=1)
    host.step(2)
    assert state()["board"]["power"] == 3
    host.key("mouse1")
    host.step(100)
    assert state()["mode"] == "win" and state()["profile"]["cleared"] == 1, state()
    shot("win")
    host.key("a")
    assert state()["board"]["n"] == 2 and not state()["failed"]
    host.send("cart.reload")
    host.step(35)
    host.key("a")
    host.key("a")
    assert state()["mode"] == "aim" and state()["board"]["n"] == 2
    host.key("mouse2")
    assert state()["mode"] == "pause"
    host.key("b")
    assert state()["mode"] == "aim"


def api_probe(temp):
    cart = temp / "probe"
    cart.mkdir()
    (cart / "manifest.lua").write_text(
        'return {id="probe",name="Probe",entry="main.lua",save=true,phos_api=14}', encoding="utf8")
    (cart / "main.lua").write_text("""
local S = phos.save
function init()
  local a = S.status()
  assert(a.available and a.writable and a.limit == 256)
  local bytes, limit = S.measure("蜂")
  assert(bytes == 3 and limit == a.value_limit)
  assert(S.measure({1,2}) == 5 and S.measure(function() end) == -1)
  assert(S.measure(string.rep("x",limit+1)) > limit)
  local v = S.read("test")
  if not v then
    assert(S.write("test",{coords={12,-4,0.125}, huge=2^54}))
  else
    assert(math.type(v.coords[1]) == "integer" and math.type(v.coords[2]) == "integer")
    assert(v.coords[3] == 0.125 and math.type(v.huge) == "float")
    phos.gfx.canvas(32,32):rect(v.coords[1],1,3,5,phos.color.white)
  end
  local c=phos.gfx.canvas(160,135)
  phos.observe({loaded=function() return v~=nil end, pointer=function()
    local x,y,inside=c:mouse()
    local m=phos.input.mouse()
    return {x,y,inside,m.dx,m.dy,m.wheel}
  end})
end
function update(dt) end
function draw() end
""", encoding="utf8")
    with Host(cart=str(cart), log_path=str(OUT / "probe.log")) as host:
        host.step(5)
        assert not host.state()["debug"]["loaded"]
        host.send("cart.reload")
        host.step(5)
        assert host.state()["debug"]["loaded"]
        assert not host.send("input.mouse", x=1)["ok"]
        host.mouse(10.25, 20.5, dx=1, dy=-2, wheel=3)
        assert host.state()["debug"]["pointer"] == [20.5, 61.5, True, 1, -2, 3]
        host.step(1)
        assert host.state()["debug"]["pointer"][3:] == [0, 0, 0]
        host.mouse(80, 0)
        assert not host.state()["debug"]["pointer"][2]


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as tmp:
        temp = Path(tmp)
        api_probe(temp)
        packed = temp / "bumble.phos"
        subprocess.run(["./phosphor.exe", "--pack", "carts/bumble", "--out", packed], check=True)
        with zipfile.ZipFile(packed) as archive:
            pngs = [n for n in archive.namelist() if n.endswith(".png")]
            assert len(pngs) == 9 and all(n.startswith("resources/") for n in pngs)
        for label, cart in (("source", "carts/bumble"), ("packed", str(packed))):
            with Host(cart=cart, log_path=str(OUT / f"{label}.log")) as host:
                campaign(host, label)
            print(label, "OK")
