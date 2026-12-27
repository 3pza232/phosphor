-- 从仓库根运行。仅使用规则层，不依赖窗口、存档与音频。
package.path = "package/carts/leviathan/?.lua;" .. package.path
local Game, E, Army = require("game"), require("evolution"), require("army")
local function low(a) return a end
local function step(g, input)
  input = input or {}
  input.turn, input.forward = 0, input.forward or 0
  Game.step(g, 1 / 60, input)
end
local p = E.load()
assert(not E.buy(p, 9))
assert(E.buy(p, 1) and E.buy(p, 4) and E.buy(p, 5))
assert(E.tier(p.ranks[1]) == 3 and not E.buy(p, 7))
E.reset(p)
assert(E.free(p) == 3 and E.tier(p.ranks[1]) == 0)
local g = Game.new(low, p, 1)
g.strikes = { { x = g.x, z = g.z, t = 0.01 }, { x = g.x, z = g.z, t = 0.01 } }
step(g)
assert(g.hp == 135, "simultaneous impacts")
g.hurt = 0
g.strikes = { { x = g.x, z = g.z, t = 0.01 } }
step(g, { rush = true })
assert(g.hp == 135 and g.dash > 0)
g = Game.new(low, p, 1)
step(g, { side = -1, look = math.pi / 2, pitch = 1 })
assert(g.z > -45 and g.pitch == 1)
g = Game.new(low, p, 3)
local core = g.targets[3]
g.x, g.z = 0, core.z - 7
g.power = 100
step(g, { claw = true, beam = true })
assert(core.hp == core.max and core.shield and Game.nearest(g) ~= core)
for i = 1, 2 do
  local target = g.targets[i]
  g.x, g.z = target.x, target.z - 7
  for _ = 1, 190 do
    step(g, { claw = true })
  end
  assert(target.hp == 0)
end
assert(g.remaining == 1 and not core.shield and Game.nearest(g) == core)

g = Game.new(low, p, 1, true)
for wave = 1, 3 do
  assert(g.wave == wave)
  g.kills = #g.units
  assert(Army.secured(g, 0) == (wave == 3))
end
g.mode, g.score = "won", 1000
local gain = E.reward(p, g)
assert(gain > 0 and p.siege[1] == 1000 and p.records[1] == 0)
assert(E.reward(p, g) == gain - 3)
for route = 1, #E.forms do
  local save = E.load({ earned = 30, route = route })
  for i = 1, 10 do
    for _ = 1, 3 do
      assert(E.buy(save, i))
    end
    assert(not E.buy(save, i))
  end
  local a = Game.new(low, E.load(save), 2)
  assert(a.tier == 5 and E.free(save) == 0)
  a.power = a.cost - 1
  step(a, { beam = true })
  assert(not a.events.beam)
  a.power = a.cost
  step(a, { beam = true })
  assert(a.events.beam and a.cast > 0)
  step(a, { rush = true })
  assert(a.events.rush)
end
print("CATACLYSM rules OK")
