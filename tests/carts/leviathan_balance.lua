-- 以相同的种子比较各形态。直冲和闪避只改变对炮击预警的应对。
package.path = "package/carts/leviathan/?.lua;" .. package.path
local Game, E = require("game"), require("evolution")
local d = tonumber(arg[1]) or 3
local dodge = arg[2] == "dodge"
local seed = tonumber(arg[3]) or 0
local function run(id, stage)
  math.randomseed(seed + stage)
  local p = E.load()
  p.route = id
  if id ~= "base" then
    p.common = { 5, 5, 5, 5, 5 }
    p.levels[id] = 6
  end
  local g = Game.new(math.random, p, stage, d)
  local range = id == "prism" and 65 or id == "flare" and 31 or id == "gale" and 27 or 14
  for _ = 1, 60 * 90 do
    local b, r = Game.nearest(g)
    local aligned = b and math.cos(math.atan(b.x - g.x, b.z - g.z) - g.yaw) > 0.99
    local danger = false
    if dodge then
      for _, s in ipairs(g.strikes) do
        if s.t > 0 and s.t < 0.68 and (g.x - s.x) ^ 2 + (g.z - s.z) ^ 2 < 49 then danger = true end
      end
    end
    Game.step(
      g,
      1 / 60,
      {
        lock = true,
        turn = 0,
        forward = 1,
        side = danger and 1 or 0,
        claw = true,
        beam = aligned and r < range,
        rush = danger or aligned and r > 12,
      }
    )
    if g.secured or g.mode == "lost" then break end
  end
  return string.format("%s%2d/%3d", g.secured and "+" or "-", math.floor(g.time), math.floor(g.hp))
end
print("form       S1      S2      S3      S4      S5      S6   (+/- seconds/HP)")
for _, row in ipairs(E.tree) do
  for i = 2, 3 do
    local stats = {}
    for stage = 1, 6 do
      stats[stage] = run(row[i], stage)
    end
    print(string.format("%-9s", row[i]) .. table.concat(stats, " "))
  end
end
if d < 3 then print("base", run("base", 1)) end
