-- A seeded twelve-table cup. Route choices are stable across restarts.
local R = require("rules")
local L = require("gardens")
local M = {}
function M.begin(p, seed)
  local max = ({ 16, 11, 8 })[p.diff] + ((p.one == 1 or p.two == 1) and 2 or 0)
  p.run = { seed = seed, max = max, hp = max, energy = 2, index = 1, score = 0 }
end
function M.offer(r, i)
  local z = (r.index - 1) // 2
  local t = (r.seed + r.index * 7321) % 65521
  local base = (t * t // 31) % 4
  local n = z * 10 + 1 + base + (r.index % 2 == 0 and 1 or 0)
  if i == 2 then n = n + 4 end
  if r.index % 4 == 0 or r.index == 12 then n = z * 10 + 10 end
  return n
end
function M.board(p, i)
  local r = p.run
  local n = M.offer(r, i)
  local b = R.new(n, p)
  b.max = r.max
  b.hp = math.min(b.max, r.hp + (i == 1 and 2 or 0))
  b.energy = math.min(5, r.energy + (i == 2 and 2 or 0) + ((p.one == 4 or p.two == 4) and 2 or 0))
  b.route = i
  if i == 2 then
    for _, o in ipairs(b.items) do
      if o.hp > 0 then o.cd = math.max(1, o.cd - 1) end
    end
  end
  -- Alternate north/south orientation independent of the difficulty mirror.
  if (r.seed + r.index) % 2 == 0 then
    b.y = 376 - b.y
    for _, o in ipairs(b.items) do
      o.y = 376 - o.y
    end
  end
  return b
end
function M.finish(p, b)
  local r = p.run
  if b.hp > 0 then
    r.score = r.score + (b.route == 1 and 100 or 180) + math.max(0, L[b.n].par + 1 - b.turn) * 20
    r.index = r.index + 1
    r.hp, r.energy = b.hp, b.energy
  end
  p.records[p.diff] = math.max(p.records[p.diff], r.score)
  if r.index > 12 or b.hp == 0 then
    p.run = nil
    return r
  end
end
return M
