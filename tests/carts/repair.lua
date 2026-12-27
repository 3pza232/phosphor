-- 从仓库根运行 lua tests/carts/repair.lua，验证抢修范围、治疗上限和支援冷却。
package.path = "package/carts/towerdef/?.lua;" .. package.path
local Game = require("game")
local function tower(x, hp) return { x = x, y = 10, hp = hp, max_hp = 100 } end
local towers = { tower(10, 90), tower(17, 20), tower(18, 1), tower(12, 0) }
local game = setmetatable({
  cx = 10,
  cy = 10,
  towers = towers,
  phase = "build",
  airstrike_cd = 0,
  fx = {},
  heal_count = 0,
}, Game)
assert(not game:repair() and game.airstrike_cd == 0)
game.phase = "combat"
assert(game:repair() and game.airstrike_cd > 0 and game.heal_count == 2)
assert(towers[1].hp == 100 and towers[2].hp == 60)
assert(towers[3].hp == 1 and towers[4].hp == 0)
assert(not game:repair() and towers[2].hp == 60)
game.airstrike_cd = 0
towers[2].hp = 100
assert(not game:repair() and game.airstrike_cd == 0)
print("Tower repairs passed")
