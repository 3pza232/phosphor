local A = require("armory")
local G = {}
G.maps = {
  { "盐滩", "Salt Flats" },
  { "旧渡口", "Ferry" },
  { "沉钟寺", "Bell Shrine" },
  { "芦火泽", "Reedfire" },
  { "风车阵", "Windmills" },
  { "断桥关", "Broken Span" },
  { "冻潮湾", "Ice Bay" },
  { "骨灯塔", "Bone Beacon" },
  { "鲸落庭", "Whalefall" },
  { "熔沙河", "Cinder Run" },
  { "焚星台", "Star Pyre" },
  { "海心炉", "Sea Furnace" },
}
G.items = { { "潮刃", "Tideblade" }, { "鳞甲", "Scale Mail" }, { "魂灯", "Soul Lamp" } }
G.skills = { { "裂浪", "Wave" }, { "归火", "Mend" }, { "连斩", "Combo" }, { "影步", "Dash" } }
G.relics = {
  { "饮潮铃", "Tide Bell", "每次近战命中回复 3% 生命", "Slash hits restore 3% HP" },
  { "风眼印", "Gale Seal", "裂浪仅耗 14 灵", "Wave costs only 14 MP" },
  { "鲸骨符", "Whale Bone", "受到伤害减半", "Halves incoming damage" },
  { "熔星冠", "Star Crown", "攻击翻倍，生命上限减半", "Double attack, half HP" },
}
-- 战斗和传习堂共用同一组基础倍率与冷却时间。
G.breakLimit = 3
G.waveCD, G.healCD, G.healCost = 0.55, 6, 40
G.skillValue = {
  function(n)
    return 2 + 0.42 * n
  end,
  function(n)
    return 0.25 + 0.035 * n
  end,
  function(n)
    return 0.31 - 0.012 * n
  end,
  function(n)
    return 1.6 - 0.08 * n
  end,
}
function G.bind(p, i)
  if p.relic[i] == 0 then
    return false
  end
  if p.relic[i] == 1 then
    if p.ore < 12 or p.core < 4 then
      return false
    end
    p.ore, p.core = p.ore - 12, p.core - 4
    p.relic[i] = 2
  end
  p.worn = p.worn == i and 0 or i
  return true
end

function G.new()
  local p = {
    v = 2,
    trials = 0,
    level = 1,
    xp = 0,
    stage = 1,
    cycle = 0,
    ore = 0,
    core = 0,
    points = 1,
    gear = { 0, 0, 0 },
    forge = { 0, 0, 0 },
    book = { 0, 0, 0 },
    skill = { 0, 0, 0, 0 },
    wins = 0,
    seals = 0,
    worn = 0,
    relic = { 0, 0, 0, 0 },
  }
  A.prepare(p)
  return p
end

-- 存档读回的数值可能为浮点数，坐标和数组索引需要整型。
local function nat(x)
  return type(x) == "number" and x >= 0 and x % 1 == 0
end
function G.normalize(p)
  if type(p) ~= "table" then
    return false
  end
  if p.v == 1 and A.migrate(p) then
    p.trials = 0
  end
  if p.v ~= 2 then
    return false
  end
  if p.seals == nil then
    p.seals = 0
  end
  for k, v in pairs(G.new()) do
    if type(v) == "table" then
      if type(p[k]) ~= "table" then
        return false
      end
      for i = 1, #v do
        if not nat(p[k][i]) then
          return false
        end
        p[k][i] = math.floor(p[k][i])
      end
    elseif not nat(p[k]) then
      return false
    else
      p[k] = math.floor(p[k])
    end
  end
  return A.valid(p)
    and p.worn <= #G.relics
    and (p.worn == 0 or p.relic[p.worn] == 2)
    and p.stage >= 1
    and p.stage <= #G.maps
    and p.level >= 1
end

function G.sealed(p, stage)
  return p.seals & (1 << (stage - 1)) ~= 0
end

function G.sealCount(p)
  local n = 0
  for i = 1, #G.maps do
    if G.sealed(p, i) then
      n = n + 1
    end
  end
  return n
end

function G.stats(p, slot, preview)
  local function power(i)
    return (i == slot and p.rack[A.id(i, preview)] or p.gear[i]) + p.forge[i] * 2
  end
  local hp, atk = 90 + p.level * 10 + power(2) * 7, 10 + p.level * 2 + power(1) * 2
  local seals = G.sealCount(p)
  hp, atk = hp + seals * 5, atk + seals
  local count, traits = A.bonus(p, slot, preview)
  hp = hp + 18 * traits[2]
  atk = atk + 3 * traits[1]
  if count[1] >= 2 then
    atk = atk * 115 // 100
  end
  if count[3] >= 2 then
    hp = hp * 125 // 100
  end
  if p.worn == 4 then
    hp, atk = hp // 2, atk * 2
  end
  return hp, atk, 6 + power(3) * 0.6 + traits[3] + (count[2] >= 2 and 4 or 0)
end

function G.need(p)
  return 24 + p.level * 8
end
function G.cost(p, i)
  local n = p.forge[i]
  return 4 + 3 * n, 1 + n // 3
end
function G.upgrade(p, i, skill)
  if skill then
    if p.points < 1 or p.skill[i] >= 10 then
      return false
    end
    p.points = p.points - 1
    p.skill[i] = p.skill[i] + 1
  else
    local ore, core = G.cost(p, i)
    if p.book[i] == 0 or p.ore < ore or p.core < core then
      return false
    end
    p.ore, p.core = p.ore - ore, p.core - core
    p.forge[i] = p.forge[i] + 1
  end
  return true
end

function G.settle(p, f, won, random)
  local loot = f.trial and G.trialReward(p, won, random) or G.reward(p, f.stage, won, random, f.elite)
  loot.parries = f.parries
  loot.bonus = won and math.min(f.parries, 3) or 0
  p.ore, loot.ore = p.ore + loot.bonus, loot.ore + loot.bonus
  return loot
end

function G.reward(p, stage, victory, random, elite)
  local tier = stage + #G.maps * p.cycle
  local boss = stage % 3 == 0
  local slot = (stage - 1) % 3 + 1
  local r = {
    ore = victory and 3 + tier // 3 or 1,
    core = victory and (boss and 3 or 1) or 0,
    xp = victory and 28 + tier * 6 or 5,
    slot = slot,
  }
  if victory and elite then
    r.ore, r.core, r.xp = r.ore * 2, r.core * 2, r.xp * 2
    r.seal = not G.sealed(p, stage)
    p.seals = p.seals | (1 << (stage - 1))
  end
  p.ore, p.core, p.xp = p.ore + r.ore, p.core + r.core, p.xp + r.xp
  while p.xp >= G.need(p) do
    p.xp = p.xp - G.need(p)
    p.level = p.level + 1
    p.points = p.points + 1
  end
  if victory then
    p.wins = p.wins + 1
    if boss and p.relic[stage // 3] == 0 then
      r.plan = stage // 3
      p.relic[r.plan] = 1
    end
    if p.book[slot] == 0 and (p.wins == 1 or boss or random(1, 3) == 1) then
      p.book[slot] = 1
      r.book = true
    end
    local roll = random(1, 100)
    r.quality = roll <= 6 and 4 or roll <= 25 and 3 or roll <= 60 and 2 or 1
    r.rating = tier + r.quality - 1 + (elite and 2 or 0)
    r.set = A.family(stage, random)
    A.store(p, r, random)
    if stage == p.stage and stage < #G.maps then
      p.stage = stage + 1
    end
    if stage == #G.maps then
      p.cleared = true
    end
  end
  return r
end
function G.trialReward(p, won, random)
  if not won then
    return { ore = 0, core = 0, xp = 0 }
  end
  p.trials = p.trials + 1
  local r = {
    ore = 16,
    core = 6,
    xp = 0,
    quality = 4,
    slot = (p.trials - 1) % 3 + 1,
    set = random(1, 3),
    rating = 12 * p.cycle + 10 + math.min(9, p.trials),
  }
  p.ore, p.core = p.ore + r.ore, p.core + r.core
  A.store(p, r, random)
  return r
end
return G
