-- 只比较同一策略下的相对表现。按关卡固定随机种子，围剿使用满天赋。
package.path = "package/carts/leviathan/?.lua;" .. package.path
local Game, E = require("game"), require("evolution")
local siege = arg[1] == "siege"
local seed = tonumber(arg[2]) or 0
local function run(route, stage)
  math.randomseed(stage + seed)
  local p = E.load({ route = route, earned = siege and 30 or (stage - 1) * 4 + 3 })
  for i = 1, p.earned do
    assert(E.buy(p, 1 + (i - 1) % #E.nodes))
  end
  local g = Game.new(math.random, p, stage, siege)
  local id = g.form.id
  local range = (id == "prism" or id == "rhino") and 65 or id == "flare" and 32 or 14
  for _ = 1, 60 * 90 do
    local b, d = Game.nearest(g)
    local aligned = b and math.cos(math.atan(b.x - g.x, b.z - g.z) - g.yaw) > 0.99
    Game.step(
      g,
      1 / 60,
      { turn = 0, forward = 1, lock = true, claw = true, beam = aligned and d < range, rush = aligned
        and d > 12 }
    )
    if g.mode == "won" or g.mode == "lost" then break end
  end
  return string.format("%s%2d/%3d", g.mode == "won" and "+" or "-", math.floor(g.time), math.floor(g.hp))
end
print("form       S1      S2      S3      S4      S5      S6    (+/- seconds/HP)")
for route, f in ipairs(E.forms) do
  local stats = {}
  for stage = 1, 6 do
    stats[stage] = run(route, stage)
  end
  print(string.format("%-9s", f.id) .. table.concat(stats, " "))
end
