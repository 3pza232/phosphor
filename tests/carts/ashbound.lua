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

-- 战斗判定使用固定步长，独立于动画帧率。
local function tick(f, input)
  input = input or {}
  input.dx = 0
  return F.step(f, 1 / 60, input)
end
local hero = G.new()
local f = F.new(hero, 1)
f.mp = 0
f.shots = { { x = f.x + 2, v = -18 } }
tick(f, { guard = true })
assert(f.hp == f.max and f.parries == 1 and f.shots[1].v > 0)
local mp = f.mp
tick(f, { wave = true })
assert(f.mp >= mp and mp < f.waveCost and f.riposte == 0 and #f.shots == 3)
tick(f, { guard = true })
assert(f.guard == 0)

f = F.new(hero, 1)
local enemy = f.foes[1]
enemy.wait, enemy.x = 0, f.x + 4
tick(f, { guard = true })
assert(f.hp == f.max and enemy.stun > 0 and f.riposte > 0)
local before = enemy.hp
tick(f, { attack = true })
assert(before - enemy.hp == 5 * f.atk and f.riposte == 0)

f = F.new(hero, 1)
f.hazard, f.hp = { x = f.x, time = 0 }, 1
assert(tick(f, { guard = true, heal = true }) == "lost" and f.parries == 0)

f = F.new(hero, 1, false, true)
enemy = f.foes[1]
enemy.x = f.x + 4
tick(f, { jump = true })
for i = 1, 6 do
  tick(f)
end
tick(f, { dive = true })
for i = 1, 6 do
  tick(f)
end
assert(f.impact > 0 and enemy.pressure == 2 and f.y == 0)
f.combo, f.chain = 2, 1
tick(f, { attack = true })
assert(enemy.broken and enemy.stun > 1)
for i = 1, 22 do
  tick(f)
end
before = enemy.hp
tick(f, { attack = true })
assert(before - enemy.hp == 1.5 * f.atk)
for i = 1, 80 do
  tick(f)
end
assert(not enemy.broken and enemy.pressure == 0)
f.parries = 5
local payout = G.settle(hero, f, true, first)
assert(payout.bonus == 3 and hero.ore == payout.ore)
assert(G.settle(hero, f, false, first).bonus == 0)

-- 封印只减免普通裂浪，反击与破势时伤害分别独立计算。
f = F.new(hero, 1, true)
for i = 1, 2 do
  for _, foe in ipairs(f.foes) do
    foe.hp = 0
  end
  tick(f)
end
enemy = f.foes[1]
assert(enemy.ward)
local function waveDamage(counter)
  f.shots = { { x = enemy.x - 0.1, v = 50, damage = 20, counter = counter } }
  before = enemy.hp
  tick(f)
  return before - enemy.hp
end
assert(waveDamage(false) == 10 and waveDamage(true) == 20)
enemy.broken, enemy.stun = true, 1
assert(waveDamage(false) == 30)

-- 下劈命中落火预警区域，移除危险区并开启反击。
local trial = F.new(G.new(),1,false,false)
trial.hazard = {x=trial.x,time=.8}
F.step(trial,1/60,{dx=0,jump=true})
for i=1,8 do F.step(trial,1/60,{dx=0}) end
F.step(trial,1/60,{dx=0,dive=true})
for i=1,8 do F.step(trial,1/60,{dx=0}) end
assert(trial.hazard==nil and trial.riposte>2 and trial.quenched>0)
