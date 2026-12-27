-- 只调用规则层。模拟输入不依赖显示、音频或控制通道。
package.path = "package/carts/leviathan/?.lua;" .. package.path
local Game = require("game")
local Interceptor = require("interceptor")
local function low(a) return a end
local g = Game.new(low)
local function step(actions)
  actions = actions or {}
  actions.turn, actions.forward = 0, 0
  Game.step(g, 1 / 60, actions, low)
end

step({ accept = true })
g.strikes = { { x = g.x, z = g.z, t = 0.01 }, { x = g.x, z = g.z, t = 0.01 } }
step()
assert(g.hp == 80, "simultaneous impacts only hurt once")
g.hurt = 0
g.strikes = { { x = g.x, z = g.z, t = 0.01 } }
step({ rush = true })
assert(g.hp == 80 and g.dash > 0)
g.mode = "evolve"
step({ accept = true })
assert(g.stage == 2 and g.max == 140)

local function incoming() g.jet = { x = g.x, z = g.z + 2, y = 4, yaw = math.pi, t = 2 } end
incoming()
Interceptor.step(g, 1 / 60)
assert(g.hp == 112 and not g.jet)
incoming()
g.dash = 0.25
Interceptor.step(g, 1 / 60)
assert(g.score == 800 and g.hp == 112)
g.dash = 0
g.jet = { x = g.x, z = g.z + 32, y = 19, yaw = math.pi, t = 0.5 }
g.power = 100
step({ beam = true })
assert(g.score == 1600 and g.events.intercept and g.beam.arc and not g.jet)

g.mode = "evolve"
step({ accept = true })
local core = g.targets[3]
g.x, g.z = 0, core.z - 7
step({ claw = true, beam = true })
assert(core.hp == core.max and core.shield and Game.nearest(g) ~= core)
for i = 1, 2 do
  local target = g.targets[i]
  g.x, g.z = target.x, target.z - 7
  for _ = 1, 230 do
    step({ claw = true })
  end
  assert(target.hp == 0)
end
assert(g.remaining == 1 and not core.shield and Game.nearest(g) == core)
print("LANDFALL rules OK")
