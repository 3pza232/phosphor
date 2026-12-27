-- 同一分支的两种形态共享骨架。天赋点按形态分配，可整条退还。
local E = {}
E.forms = {
  {
    id = "quake",
    family = "重甲",
    name = "岩甲",
    skill = "地震",
    dash = "重撞",
    color = "orange",
    hp = 155,
    period = 0.54,
    cost = 45,
    tip = "第三击砸地，震晕附近部队",
    en = "Quake",
    spell = "Tremor",
    help = "Ring smash on third hit",
  },
  {
    id = "rhino",
    family = "重甲",
    name = "角龙",
    skill = "穿甲炮",
    dash = "顶撞",
    color = "yellow",
    hp = 142,
    period = 0.46,
    cost = 52,
    tip = "直线贯穿，冲撞撞碎重甲",
    en = "Rhino",
    spell = "Railgun",
    help = "Piercing shots and rams",
  },
  {
    id = "arc",
    family = "电能",
    name = "雷爪",
    skill = "连锁闪电",
    dash = "闪现",
    color = "cyan",
    hp = 106,
    period = 0.34,
    cost = 40,
    tip = "电弧沿邻近目标跳跃",
    en = "Arc",
    spell = "Chain",
    help = "Arcs jump between targets",
  },
  {
    id = "flux",
    family = "电能",
    name = "磁暴",
    skill = "磁力场",
    dash = "牵引",
    color = "blue",
    hp = 125,
    period = 0.44,
    cost = 45,
    tip = "吸拢部队，持续放电",
    en = "Flux",
    spell = "Vortex",
    help = "Pull troops into a vortex",
  },
  {
    id = "gale",
    family = "飞翼",
    name = "风翼",
    skill = "风暴",
    dash = "滑翔",
    color = "green",
    hp = 109,
    period = 0.38,
    cost = 37,
    tip = "扇形击退，滑翔横扫",
    en = "Gale",
    spell = "Gust",
    help = "Fan blast and wing sweep",
  },
  {
    id = "flare",
    family = "飞翼",
    name = "火翼",
    skill = "燃烧弹",
    dash = "火径",
    color = "red",
    hp = 116,
    period = 0.43,
    cost = 46,
    tip = "轰炸前方，留下火海",
    en = "Flare",
    spell = "Napalm",
    help = "Bombs leave burning ground",
  },
  {
    id = "frost",
    family = "冰晶",
    name = "霜牙",
    skill = "冰雾",
    dash = "冰封",
    color = "white",
    hp = 127,
    period = 0.42,
    cost = 32,
    tip = "扇形冻结，爪击碎冰",
    en = "Frost",
    spell = "Mist",
    help = "Freeze then shatter",
  },
  {
    id = "spine",
    family = "冰晶",
    name = "棘背",
    skill = "冰锥",
    dash = "裂冰",
    color = "purple",
    hp = 134,
    period = 0.51,
    cost = 49,
    tip = "三排突刺，切开街区",
    en = "Spine",
    spell = "Spikes",
    help = "Three rows of ice spikes",
  },
  {
    id = "blade",
    family = "捕食",
    name = "刃尾",
    skill = "回旋斩",
    dash = "旋身",
    color = "magenta",
    hp = 112,
    period = 0.31,
    cost = 39,
    tip = "尾刃连扫，命中回血",
    en = "Blade",
    spell = "Whirl",
    help = "Spin to drain health",
  },
  {
    id = "prism",
    family = "捕食",
    name = "光喉",
    skill = "光炮",
    dash = "聚能",
    color = "yellow",
    hp = 104,
    period = 0.4,
    cost = 50,
    tip = "远射贯穿，冲刺充能",
    en = "Prism",
    spell = "Laser",
    help = "Long beam, dash to charge",
  },
}
E.signature = {
  { "余震", "Aftershock", "+1 quake" },
  { "扩孔", "Bore", "+1.5m width" },
  { "跳电", "Relay", "+2 targets" },
  { "磁阱", "Trap", "+1 pulse" },
  { "风墙", "Squall", "+5m range" },
  { "烈焰", "Blaze", "+2m radius" },
  { "深冻", "Glacier", "+0.8s freeze" },
  { "分裂", "Split", "+2 rows" },
  { "吸血", "Drain", "+1 HP/unit hit" },
  { "蓄电", "Capacitor", "+6 EN/dash" },
}
E.nodes = {
  { "厚皮", "Hide", "+8 HP" },
  { "利爪", "Claw", "+6% ATK" },
  { "长肢", "Reach", "+0.6 m" },
  { "步幅", "Stride", "+5% SPD" },
  { "回能", "Charge", "+2 EN/hit" },
  { "节能", "Reserve", "-3 EN" },
  { "加速", "Rush", "-0.2s CD" },
  { "撞击", "Ram", "+15% DMG" },
  false, -- 第五层左侧由形态决定
  { "再生", "Regen", "+1 HP/unit" },
}
function E.node(route, i) return i == 9 and E.signature[route] or E.nodes[i] end
function E.load(raw)
  local function num(v, limit) return math.min(limit, math.max(0, math.floor(tonumber(v) or 0))) end
  local p = type(raw) == "table" and raw or {}
  local data = {
    sensitivity = math.max(1, num(p.sensitivity or 3, 5)),
    earned = 3 + num((tonumber(p.earned) or 3) - 3, 297),
    best = num(p.best, 99999999),
    stage = math.max(1, num(p.stage, 6)),
    route = math.max(1, num(p.route, #E.forms)),
    ranks = {},
    records = {},
    siege = {},
  }
  for i = 1, 6 do
    data.siege[i] = num(type(p.siege) == "table" and p.siege[i], 99999999)
    data.records[i] = num(type(p.records) == "table" and p.records[i], 99999999)
  end
  local left = data.earned
  for i = 1, #E.forms do
    local row = type(p.ranks) == "table" and p.ranks[i]
    local r = {}
    data.ranks[i] = r
    for j = 1, #E.nodes do
      local a = (j - 1) // 2 * 2
      r[j] = a > 0 and r[a] + r[a - 1] == 0 and 0 or num(type(row) == "table" and row[j], math.min(left, 3))
      left = left - r[j]
    end
  end
  return data
end
function E.free(p)
  local left = p.earned
  for _, row in ipairs(p.ranks) do
    for _, r in ipairs(row) do
      left = left - r
    end
  end
  return left
end
function E.tier(row)
  for i = 10, 1, -1 do
    if row[i] > 0 then return (i + 1) // 2 end
  end
  return 0
end
function E.buy(p, node)
  local r = p.ranks[p.route]
  if E.free(p) == 0 or r[node] >= 3 or (node + 1) // 2 > E.tier(r) + 1 then return false end
  r[node] = r[node] + 1
  return true
end
function E.reset(p)
  for i = 1, 10 do
    p.ranks[p.route][i] = 0
  end
end
function E.apply(g, p)
  local f, r = E.forms[p.route], p.ranks[p.route]
  g.form, g.rank, g.tier = f, r, E.tier(r)
  g.max = f.hp + r[1] * 8
  g.hp, g.damage, g.cost = g.max, 1 + 0.06 * r[2], f.cost - 3 * r[6]
end
function E.reward(p, g)
  local win = g.mode == "won"
  local records = g.siege and p.siege or p.records
  local first = win and records[g.stage] == 0
  local gain = math.min(
    300 - p.earned,
    (win and (g.siege and 6 or 2) + g.stage // 2 or 0)
      + (first and 3 or 0)
      + math.min(3, (g.ruins + g.kills) // 10)
  )
  p.earned = p.earned + gain
  p.best = math.max(g.score, p.best)
  if win then
    p.stage = math.max(p.stage, math.min(6, g.stage + 1))
    records[g.stage] = math.max(g.score, records[g.stage])
  end
  return gain
end
return E
