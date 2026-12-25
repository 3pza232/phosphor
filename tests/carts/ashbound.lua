-- Run from repo root with Lua 5.4. Exercise progression through actual combat ticks.
package.path = "package/carts/ashbound/?.lua;" .. package.path
local G, F = require("game"), require("combat")
local p = G.new()
local function fight(stage)
  local f = F.new(p, stage)
  for i = 1, 5400 do
    local e = f.foes[1]
    local dx = e.x - f.x
    local result = F.step(f, 1 / 60, {
      dx = math.abs(dx) < 1 and 0 or dx > 0 and 1 or -1,
      wave = true,
      attack = true,
      heal = f.hp < f.max * 0.6,
      dash = e.wait < 0.15 and math.abs(dx) < 6,
    })
    if result then
      return result == "won"
    end
  end
  error("timeout")
end
math.randomseed(37)
for stage = 1, #G.maps do
  assert(p.stage == stage)
  for attempt = 1, 60 do
    local win = fight(stage)
    G.reward(p, stage, win, math.random)
    while G.upgrade(p, 1, true) do
    end
    while G.upgrade(p, 3, true) do
    end
    if p.relic[1] == 1 then
      G.bind(p, 1)
    end
    if p.worn == 1 then
      G.upgrade(p, 1, false)
      G.upgrade(p, 2, false)
    end
    if win then
      print(stage, p.level, attempt)
      break
    end
    assert(attempt < 60)
  end
end
assert(p.cleared and p.worn == 1)
for i = 1, 4 do
  assert(p.relic[i] > 0)
end
