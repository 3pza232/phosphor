-- 从仓库根运行。只使用规则层，不需要窗口和存档。
package.path = "package/carts/leviathan/?.lua;" .. package.path
local Game, E, D = require("game"), require("evolution"), require("difficulty")
local function low(a) return a end
local function step(g, input)
  input = input or {}
  input.turn, input.forward = 0, input.forward or 0
  Game.step(g, 1 / 60, input)
end
local p = E.load()
assert(p.route == "base" and p.dna == 0 and p.talent == 0)
assert(not E.choose(p, "flux") and not E.buy(p, 1))
p.dna, p.talent = 200, 15
assert(not E.choose(p, "flux"), "must unlock parent")
for rank = 1, 5 do
  assert(E.buy(p, 1))
end
assert(p.talent == 0 and p.dna == 200 and not E.buy(p, 1))
for _, row in ipairs(E.tree) do
  for j = 2, 3 do
    p.dna = 74
    local branch, id = row[1], row[j]
    assert(E.choose(p, branch))
    assert(E.choose(p, id) and p.levels[id] == 0)
    for tier, cost in ipairs(E.cost) do
      local before = p.dna
      assert(E.choose(p, id) and before - p.dna == cost)
      assert(p.levels[id] == tier)
    end
    assert(not E.choose(p, id))
    p = E.load(p)
    assert(p.route == id and p.levels[id] == 6)
    local a = Game.new(low, p, 2)
    assert(a.tier == 6 and a.max == a.form.hp + 40)
    a.power = a.cost - 1
    step(a, { beam = true })
    assert(not a.events.beam)
    a.power = a.cost
    step(a, { beam = true })
    assert(a.events.beam and a.cast > 0)
    step(a, { rush = true })
    assert(a.events.rush)
    for _ = 1, 150 do
      step(a)
    end
  end
end
-- 两个二阶形态共用的前置节点只能退一次，切回幼兽也能重置。
local refund = E.load(p)
assert(E.choose(refund, "base"))
local invested = 3 * 2 + 6 * (4 + 68)
assert(E.invested(refund) == invested)
local before = refund.dna
assert(E.reset(refund) and not E.reset(refund))
refund = E.load(refund)
assert(refund.route == "base" and refund.common[1] == 5 and refund.dna == before + invested)
assert(E.invested(refund) == 0 and not E.choose(refund, "prism"))
assert(E.choose(refund, "rhino") and E.choose(refund, "prism") and E.choose(refund, "prism"))
assert(E.invested(refund) == 9)
local Combat = require("combat")
local aim = Game.new(low, refund, 1)
local target = { x = 4, z = aim.z + 30, w = 2, hp = 500 }
aim.victims = { target }
assert(Combat.aimed(aim))
target.shield = true
assert(not Combat.aimed(aim))
target.shield, target.x = nil, 5
assert(not Combat.aimed(aim))
target.x, target.z = 0, aim.z + Combat.range
assert(not Combat.aimed(aim))
target.z, aim.power = aim.z + 30, aim.cost
assert(Combat.aimed(aim))
step(aim, { beam = true, pitch = 3 })
assert(target.hp < 500 and aim.beam.hit)
assert(E.reset(refund) and refund.dna == before + invested)

local old = E.load({ earned = 18, stage = 4, records = { 900 }, siege = { 800 }, route = 3 })
assert(old.route == "base" and old.dna == 18 and old.records[2][1] == 900 and old.records[3][1] == 800)
for i = 1, 6 do
  local prev
  for diff = 1, 3 do
    local g = Game.new(low, p, i, diff)
    local plan = D.plan(i, diff)
    assert(#g.units == plan.count and g.quota == math.ceil(#g.buildings / 2))
    if prev then assert(plan.total > prev.total and plan.armor > prev.armor and plan.attack > prev.attack) end
    if i > 1 then
      assert(plan.quota >= D.plan(i - 1, diff).quota and plan.total > D.plan(i - 1, diff).total)
    end
    prev = plan
  end
end
local g = Game.new(low, p, 1, 1)
g.strikes = { { x = g.x, z = g.z, t = 0.01 }, { x = g.x, z = g.z, t = 0.01 } }
step(g)
assert(g.hp == g.max - math.ceil(17 * g.plan.attack))
g.hurt = 0
g.strikes = { { x = g.x, z = g.z, t = 0.01 } }
step(g, { rush = true })
assert(g.dash > 0 and g.hurt == 0)
g = Game.new(low, p, 3, 1)
local core = g.targets[#g.targets]
g.x, g.z, g.power = 0, core.z - 7, 100
step(g, { claw = true, beam = true })
assert(core.shield and core.hp == core.max and Game.nearest(g) ~= core)
local function ready()
  local a = Game.new(low, p, 1, 2)
  a.remaining, a.ruins, a.kills = 0, a.quota, a.plan.quota
  a.score = 4000
  return a
end
for _, key in ipairs({ "remaining", "ruins", "kills" }) do
  local a = ready()
  a[key] = a[key] + (key == "remaining" and 1 or -1)
  step(a, { settle = true })
  assert(not a.secured and a.mode == "play", key)
end
g = ready()
step(g)
for i = 1, 100 do
  step(g)
end
assert(g.secured and g.mode == "play")
step(g, { settle = true })
assert(g.mode == "won" and g.events.finish)
step(g, { settle = true })
assert(not g.events.finish)
E.reward(p, g)
assert(p.stage == 2 and p.records[2][1] == 4000 and p.records[1][1] == 0)
local gain = g.gain
g = ready()
step(g)
g.hp = 0
step(g)
assert(g.mode == "won", "secured city must stay won")
E.reward(p, g)
assert(g.gain == gain - 2, "first clear bonus awarded twice")
print("CATACLYSM rules OK")
