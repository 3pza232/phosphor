local A = {}
A.sets = {
  { "强攻", "Assault", "攻击 +15%", "ATK +15%", "第三斩四倍伤害", "Third slash x4" },
  { "回魔", "Focus", "回魔 +4/s", "MP +4/s", "刀气伤害 +50%", "Wave +50%" },
  { "重甲", "Armor", "生命 +25%", "HP +25%", "每波恢复 20% 生命", "Heal 20% per wave" },
}
A.traits = {
  { "锐", "Edge", "攻击 +3", "ATK +3" },
  { "韧", "Vital", "生命 +18", "HP +18" },
  { "泉", "Flow", "回魔 +1/s", "MP +1/s" },
}
function A.id(slot, set)
  return (set - 1) * 3 + slot
end
function A.family(stage, random)
  if stage > 9 then
    return random(1, 3)
  end
  return 1 + (stage - 1) // 3
end
function A.prepare(p)
  p.rack, p.traits, p.set, p.lock = {}, {}, { 0, 0, 0 }, { 0, 0, 0 }
  for i = 1, 9 do
    p.rack[i], p.traits[i] = 0, 0
  end
end
function A.migrate(p)
  A.prepare(p)
  if type(p.gear) ~= "table" then
    return false
  end
  for i = 1, 3 do
    local n = p.gear[i]
    if type(n) ~= "number" then
      return false
    end
    if n > 0 then
      p.rack[i], p.set[i], p.traits[i] = n, 1, i
    end
  end
  p.v = 2
  return true
end
function A.valid(p)
  for i = 1, 9 do
    if p.traits[i] > 3 or (p.rack[i] == 0) ~= (p.traits[i] == 0) then
      return false
    end
  end
  for i = 1, 3 do
    local set = p.set[i]
    if set > 3 or p.lock[i] > 1 or (set == 0) ~= (p.gear[i] == 0) then
      return false
    end
    if set > 0 and p.rack[A.id(i, set)] ~= p.gear[i] then
      return false
    end
  end
  return true
end

function A.bonus(p, slot, preview)
  local count, traits = { 0, 0, 0 }, { 0, 0, 0 }
  for i = 1, 3 do
    local set = i == slot and preview or p.set[i]
    if set > 0 then
      local trait = p.traits[A.id(i, set)]
      count[set] = count[set] + 1
      traits[trait] = traits[trait] + 1
    end
  end
  return count, traits
end
function A.wear(p, i, set)
  local n = p.rack[A.id(i, set)]
  if n == 0 then
    return false
  end
  p.set[i], p.gear[i], p.lock[i] = set, n, 1
  return true
end
function A.auto(p, i)
  for set = 1, 3 do
    if p.rack[A.id(i, set)] > p.gear[i] then
      A.wear(p, i, set)
    end
  end
  p.lock[i] = 0
end
function A.roll(p, i, set, random)
  local id = A.id(i, set)
  if p.ore < 6 or p.rack[id] == 0 then
    return false
  end
  p.ore = p.ore - 6
  p.traits[id] = (p.traits[id] - 1 + random(1, 2)) % 3 + 1
  return true
end
function A.store(p, r, random)
  local i, set = r.slot, r.set
  local id = A.id(i, set)
  if r.rating <= p.rack[id] then
    p.ore = p.ore + r.quality
    r.ore = r.ore + r.quality
    return
  end
  -- 同套升级继承重抽属性，锁定只限制跨套替换。
  if p.rack[id] == 0 then
    p.traits[id] = random(1, 3)
  end
  p.rack[id] = r.rating
  r.stored = true
  if set == p.set[i] or (p.lock[i] == 0 and r.rating > p.gear[i]) then
    p.gear[i], p.set[i] = r.rating, set
    r.equipped = true
  end
end
return A
