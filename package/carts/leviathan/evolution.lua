local E = {}
-- 存档以形态名为键，展示顺序由树决定。
E.tree = { { "rhino", "prism", "flare" }, { "spine", "quake", "flux" }, { "blade", "arc", "gale" } }
E.cost = { 3, 5, 8, 12, 17, 23 }
E.common = {
  { "厚皮", "Hide", "生命 +8", "HP +8" },
  { "强力", "Force", "伤害 +4%", "Damage +4%" },
  { "步幅", "Stride", "移速 +4%", "Speed +4%" },
  { "代谢", "Charge", "近战回能 +1", "Energy/hit +1" },
  { "爆发", "Burst", "冲刺冷却 -0.1s", "Dash CD -0.1s" },
}
local function form(name, en, color, hp, attack, speed, period, skill, spell, cost, dash, steps)
  return {
    name = name,
    en = en,
    color = color,
    hp = hp,
    attack = attack,
    speed = speed,
    period = period,
    skill = skill,
    spell = spell,
    cost = cost,
    dash = dash,
    steps = steps,
  }
end
E.forms = {
  base = form("幼兽", "Cub", "cyan", 140, 100, 12, 0.45, "咆哮", "Roar", 35, "冲刺"),
  rhino = form("强攻", "Force", "orange", 119, 124, 11, 0.48, "重击", "Smash", 38, "顶撞"),
  spine = form("重甲", "Armor", "blue", 193, 89, 10, 0.53, "震地", "Stomp", 37, "重撞"),
  blade = form("迅捷", "Swift", "green", 118, 94, 16, 0.33, "回旋", "Spin", 32, "突进"),
  prism = form("光喉", "Prism", "yellow", 103, 124, 10, 0.49, "光炮", "Laser", 54, "聚能", {
    { "光束加宽 2 米", "Beam width +2m" },
    { "冲刺回能 +12", "Dash energy +12" },
    { "光炮伤害 +35", "Beam damage +35" },
    { "耗能降低 8 点", "Energy cost -8" },
    { "命中部队引爆", "Detonate troops" },
    { "双侧分裂光束", "Twin side beams" },
  }),
  flare = form("火翼", "Flare", "orange", 112, 119, 11, 0.48, "燃烧弹", "Napalm", 47, "火径", {
    { "火场半径 +3 米", "Fire radius +3m" },
    { "冲刺留下火径", "Leave a fire trail" },
    { "每次灼烧伤害 +9", "Burn damage +9" },
    { "灼烧多持续两次", "Two extra burns" },
    { "火径宽度翻倍", "Wider fire trail" },
    { "前方追加两处火场", "Two extra fires" },
  }),
  quake = form("岩甲", "Quake", "red", 226, 82, 9, 0.56, "地震", "Quake", 44, "重撞", {
    { "震地半径 +4 米", "Radius +4m" },
    { "重撞伤害 +55", "Ram damage +55" },
    { "第三击范围 +5 米", "Finisher reach +5m" },
    { "震地追加余震", "Secondary tremor" },
    { "震晕延长 1 秒", "Stun +1s" },
    { "冲刺起点引发地震", "Dash triggers quake" },
  }),
  flux = form("磁暴", "Flux", "blue", 185, 84, 10, 0.49, "磁场", "Vortex", 45, "吸附", {
    { "磁场半径 +4 米", "Radius +4m" },
    { "脉冲伤害 +10", "Pulse damage +10" },
    { "增强牵引并眩晕", "Stronger pull and stun" },
    { "增加两次脉冲", "Two extra pulses" },
    { "冲刺产生磁场", "Dash vortex" },
    { "磁场结束时爆裂", "Final implosion" },
  }),
  arc = form("雷爪", "Arc", "cyan", 114, 99, 15, 0.34, "连锁电弧", "Chain", 43, "闪现", {
    { "闪电多跳两次", "Two more jumps" },
    { "跳跃距离 +6 米", "Jump range +6m" },
    { "第三击触发电弧", "Arcing finisher" },
    { "减弱跳跃衰减", "Less arc decay" },
    { "闪现后放电", "Discharge on dash" },
    { "电弧麻痹部队", "Arcs stun troops" },
  }),
  gale = form("风翼", "Gale", "green", 116, 91, 17, 0.36, "风暴", "Gust", 40, "滑翔", {
    { "风压射程 +6 米", "Gust range +6m" },
    { "滑翔横扫 +3 米", "Wing sweep +3m" },
    { "风压伤害 +25", "Gust damage +25" },
    { "风压击退翻倍", "Double knockback" },
    { "滑翔冷却 -0.4 秒", "Glide CD -0.4s" },
    { "逆风回卷再打一次", "Returning gust" },
  }),
}
for id, f in pairs(E.forms) do
  f.id = id
end
for _, row in ipairs(E.tree) do
  for i, id in ipairs(row) do
    local f = E.forms[id]
    f.parent = i == 1 and "base" or row[1]
    f.price = i == 1 and 2 or 4
  end
end
local function value(v, limit) return math.max(0, math.min(limit, math.floor(tonumber(v) or 0))) end
local function at(t, k)
  if type(t) == "table" then return t[k] end
end
function E.load(raw)
  local old = type(raw) == "table" and raw or {}
  local p = {
    version = 3,
    route = "base",
    owned = { base = true },
    levels = {},
    common = {},
    records = {},
    stage = math.max(1, value(old.stage, 6)),
    sensitivity = math.max(1, value(old.sensitivity or 3, 5)),
    difficulty = math.max(1, value(old.difficulty or 2, 3)),
    best = value(old.best, 99999999),
    talent = value(old.talent, 9999),
    dna = value(old.dna, 9999999),
  }
  local legacy = old.version ~= 3
  if legacy then p.dna = value(old.earned, 300) end
  for i = 1, 5 do
    p.common[i] = value(at(old.common, i), 5)
  end
  for d = 1, 3 do
    local r = legacy and (d == 2 and old.records or d == 3 and old.siege or {}) or at(old.records, d)
    p.records[d] = {}
    for i = 1, 6 do
      p.records[d][i] = value(at(r, i), 99999999)
    end
  end
  for _, row in ipairs(E.tree) do
    for _, id in ipairs(row) do
      local f = E.forms[id]
      if p.owned[f.parent] and at(old.owned, id) == true then
        p.owned[id] = true
        if f.steps then p.levels[id] = value(at(old.levels, id), #E.cost) end
      end
    end
  end
  if p.owned[old.route] then p.route = old.route end
  return p
end
function E.price(p, id)
  local f = E.forms[id]
  if not p.owned[id] then return f.price end
  if p.route == id and f.steps then return E.cost[(p.levels[id] or 0) + 1] or 0 end
  return 0
end
function E.choose(p, id)
  local f = E.forms[id]
  if not f or (f.parent and not p.owned[f.parent]) then return false end
  local cost = E.price(p, id)
  if p.dna < cost or (cost == 0 and p.route == id) then return false end
  p.dna = p.dna - cost
  if p.route == id then p.levels[id] = p.levels[id] + 1 end
  p.route, p.owned[id] = id, true
  if f.steps then p.levels[id] = p.levels[id] or 0 end
  return true
end
-- 同一前置形态可以解锁两个分支，按已购节点逐个退款，避免重复计费。
function E.invested(p)
  local total = 0
  for id in pairs(p.owned) do
    total = total + (E.forms[id].price or 0)
    for i = 1, p.levels[id] or 0 do
      total = total + E.cost[i]
    end
  end
  return total
end
function E.reset(p)
  local refund = E.invested(p)
  if refund == 0 then return false end
  p.dna = p.dna + refund
  p.route, p.owned, p.levels = "base", { base = true }, {}
  return true
end
function E.buy(p, i)
  local r = p.common[i]
  if not r or r == 5 or p.talent < r + 1 then return false end
  p.common[i], p.talent = r + 1, p.talent - r - 1
  return true
end
function E.energy(f, tier) return f.cost - (f.id == "prism" and tier >= 4 and 8 or 0) end
function E.apply(g, p)
  local f, r = E.forms[p.route], p.common
  g.form, g.tier = f, p.levels[p.route] or 0
  g.max = f.hp + 8 * r[1]
  g.hp, g.damage, g.speed = g.max, f.attack * 0.01 * (1 + 0.04 * r[2]), f.speed * (1 + 0.04 * r[3])
  g.charge, g.cooldown = 4 + r[4], 2.5 - 0.1 * r[5]
  g.cost = E.energy(f, g.tier)
end
function E.reward(p, g)
  local r = p.records[g.difficulty]
  local win = g.mode == "won"
  local first = win and r[g.stage] == 0
  local gain = math.min(4, (g.kills + g.ruins) // 12)
  local talent = win and g.difficulty + (first and 1 or 0) or 0
  if win then
    gain = gain + g.difficulty + g.stage // 2 + (first and 2 or 0)
    p.stage = math.max(p.stage, math.min(6, g.stage + 1))
    r[g.stage] = math.max(g.score, r[g.stage])
  end
  p.best = math.max(g.score, p.best)
  p.dna, p.talent = p.dna + gain, p.talent + talent
  g.gain, g.bonus = gain, talent
end
return E
