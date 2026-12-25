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

local A = require("armory")
local legacy = G.new()
legacy.v, legacy.gear = 1, { 9.0, 7.0, 3.0 }
legacy.rack, legacy.traits, legacy.set, legacy.lock, legacy.trials = nil, nil, nil, nil, nil
assert(G.normalize(legacy) and legacy.v == 2)
assert(legacy.rack[2] == 7 and A.bonus(legacy)[1] == 3)
assert(A.wear(legacy, 1, 1))
local function first(lo)
  return lo
end
A.store(legacy, { slot = 1, set = 2, rating = 12 }, first)
assert(legacy.gear[1] == 9 and legacy.rack[4] == 12)
legacy.ore = 6
assert(A.roll(legacy, 1, 2, first))
local trait = legacy.traits[4]
A.store(legacy, { slot = 1, set = 2, rating = 13 }, first)
A.auto(legacy, 1)
assert(legacy.gear[1] == 13 and legacy.traits[4] == trait)
assert(not A.roll(legacy, 1, 2, first))
local boss = F.new(p, 1, false, true)
for i = 1, 4 do
  assert(boss.foes[1].kind == i + 2)
  boss.foes[1].hp = 0
  local outcome = F.step(boss, 1 / 60, { dx = 0 })
  assert((outcome == "won") == (i == 4))
end
assert(G.trialReward(p, false, first).ore == 0 and p.trials == 0)
for slot = 1, 3 do
  assert(G.trialReward(p, true, first).slot == slot)
end
