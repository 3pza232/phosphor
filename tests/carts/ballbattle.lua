-- 同帧收集超过配额时只触发一次奖励。
local Game = dofile("package/carts/ballbattle/game.lua")
math.randomseed(17)
local g = Game.new(math.random)
g.energy = 0
local me = g.blobs[1]
me.merge_t = 4
g.food = {}
for i = 1, 7 do
  table.insert(g.food, { x = me.x, y = me.y, gold = true, m = 0.85, vx = 0, vy = 0 })
end
local ev = g:update(1 / 60)
assert(ev.recharged and g.tide.gold == 7 and me.merge_t == 0)
assert(g.energy >= 85 and g.energy < 86)
g:bloom()
assert(g.tide.gold == 0)
print("Tide reward and quota reset passed")
