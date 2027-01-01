-- Each host slot owns one profile and one settled turn. Commit both in one transaction.
local S, R, D = phos.save, require("rules"), require("data")
local M = require("relay")
local J = {}
function J.new()
  local p = {
    version = 1,
    cleared = 0,
    n = 1,
    diff = 2,
    bee = 1,
    one = 1,
    two = 2,
    badges = string.rep("0", 60),
    best = {},
    records = { 0, 0, 0 },
  }
  for i = 1, 180 do
    p.best[i] = 0
  end
  return p
end
local function valid(i, a, b) assert(type(i) == "number" and i >= a and i <= b and i % 1 == 0) end
local function check(p, b)
  assert(p.version == 1)
  valid(p.cleared, 0, 60)
  valid(p.n, 1, math.min(60, p.cleared + 1))
  valid(p.diff, 1, 3)
  valid(p.bee, 1, #D.bees)
  valid(p.one, 1, #D.gear)
  valid(p.two, 1, #D.gear)
  assert(p.one ~= p.two and p.cleared >= math.max(D.bees[p.bee][4], D.gear[p.one][3], D.gear[p.two][3]))
  for i = 1, 180 do
    valid(p.best[i], 0, 3999)
  end
  p.badges = p.badges or string.rep("0", 60)
  assert(type(p.badges) == "string" and #p.badges == 60 and not p.badges:find("[^01]"))
  p.records = p.records or { 0, 0, 0 }
  for i = 1, 3 do
    valid(p.records[i], 0, 100000)
  end
  if p.run then
    local r = p.run
    valid(r.index, 1, 12)
    valid(r.seed, 1, 65520)
    valid(r.score, 0, 100000)
    valid(r.max, 8, 18)
    valid(r.hp, 1, r.max)
    valid(r.energy, 0, 5)
    if b ~= false then valid(b.route, 1, 2) end
  end
  if b == false then return end
  local ref = p.run and M.board(p, b.route) or R.new(p.n, p)
  for _, k in ipairs({ "diff", "bee", "one", "two", "n", "max" }) do
    assert(b[k] == ref[k])
  end
  valid(b.hp, 1, b.max)
  valid(b.energy, 0, 5)
  valid(b.power, 1, 3)
  valid(b.peak, 0, 1000)
  valid(b.turn, 0, 99999)
  assert(b.x >= 30 and b.x <= 450 and b.y >= 54 and b.y <= 322 and math.abs(b.angle) < 10)
  assert(#b.items <= 48)
  local gates = 0
  for _, o in ipairs(b.items) do
    local t = D.types[o.k]
    assert(t and o.k ~= "bee" and not o.dead)
    valid(o.x, 16, 464)
    valid(o.y, 40, 336)
    valid(o.hp, math.min(1, t[2]), t[2])
    valid(o.cd, math.min(1, t[2]), 99999)
    if o.k == "gate" then gates = gates + 1 end
  end
  assert((gates == 0 or gates == 2) and R.count(b) > 0)
end
-- API 13 的 JSON 读档会把坐标还原为浮点数，旧主机仍需转换。
local function normalize(t)
  if type(t) ~= "table" then return end
  for k, v in pairs(t) do
    if type(v) == "number" then
      t[k] = math.tointeger(v) or v
    elseif type(v) == "table" then
      normalize(v)
    end
  end
end
-- 切槽会重读磁盘。保留玩家选档时的基准，区分新文件与从旧地图生成的进度。
local versions = {}
function J.load(slot)
  versions[slot] = nil
  if not S.slot(slot) then return nil, nil, "无法读取" end
  versions[slot] = S.export()
  local p, b = S.read("garden"), S.read("turn")
  if p == nil and b == nil then return end
  if not S.measure then
    normalize(p)
    normalize(b)
  end
  if not pcall(check, p, b) then return nil, nil, "数据异常或版本不符" end
  return p, b
end
local function commit(slot, write)
  if not S.slot(slot) then return false end
  if versions[slot] ~= S.export() then return false, "存档已变化，请返回选档重新读取" end
  if not write() then return false end
  versions[slot] = S.export()
  return true
end
function J.store(slot, p, b)
  return commit(slot, function() return S.write_many({ garden = p, turn = b or false }) end)
end
function J.clear(slot)
  return commit(slot, function() return S.erase_many({ "garden", "turn" }) end)
end
function J.record(p, b, par)
  if b.stamp then p.badges = p.badges:sub(1, b.n - 1) .. "1" .. p.badges:sub(b.n + 1) end
  local i = b.n + 60 * (b.diff - 1)
  local old = p.best[i]
  local stars = 1 + (b.turn <= par and 1 or 0) + ((b.peak >= math.min(3, par) or b.turn == 1) and 1 or 0)
  local turns = math.min(999, b.turn)
  if old > 0 then turns = math.min(turns, old % 1000) end
  p.best[i] = 1000 * math.max(old // 1000, stars) + turns
  p.cleared = math.max(p.cleared, b.n)
  p.n = math.min(60, b.n + 1)
  return stars
end
return J
