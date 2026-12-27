local Army = {}
-- 生命、射程、射击间隔、伤害、行进速度、高度
local types = {
  rifle = { 23, 21, 2.4, 4, 4, 1.5 },
  rocket = { 32, 32, 4, 10, 3, 1.7 },
  tank = { 88, 30, 3.8, 12, 4, 2 },
  walker = { 135, 12, 2.9, 13, 6, 4 },
  hero = { 310, 28, 3.1, 16, 5, 6 },
  medic = { 54, 24, 4, 0, 5, 2 },
}
local sin, cos, sqrt = math.sin, math.cos, math.sqrt
local function spawn(g, kind, x, z)
  local t = types[kind]
  local hp = t[1] * (1 + 0.08 * (g.stage - 1)) * (g.siege and 1.55 or 1)
  local u = {
    kind = kind,
    unit = true,
    hp = hp,
    max = hp,
    x = x,
    z = z,
    h = t[6],
    w = t[6] * 0.72,
    yaw = math.pi,
    timer = (g.siege and 0.95 or 1.4) + #g.units % 7 * (g.siege and 0.24 or 0.41),
    freeze = 0,
    stun = 0,
    flash = 0,
    heal = 0,
  }
  table.insert(g.units, u)
  table.insert(g.victims, u)
  if kind == "hero" then g.hero = u end
end
function Army.deploy(g)
  g.units, g.shots, g.kills, g.hero = {}, {}, 0, nil
  g.victims = { table.unpack(g.buildings) }
  local kinds = { "tank", "rocket", "rifle", "walker", "medic", "rocket", "tank", "walker" }
  for i = 1, 6 + g.stage * 3 do
    local x = ((i - 1) % 6 - 2.5) * 16
    local z = ((i - 1) // 6 - 2.5) * 16
    spawn(g, kinds[(i - 1) % #kinds + 1], x, z)
  end
  if g.stage >= 3 or g.siege then spawn(g, "hero", 8, 24) end
  g.wave, g.nextWave = 1, 12
end
-- 围剿在指定时间或清场后增援，保留死者计数用于结算。
function Army.secured(g, dt)
  g.nextWave = g.nextWave - dt
  local alive = #g.units - g.kills
  if g.wave == 3 then return alive == 0 end
  if alive > 0 and g.nextWave > 0 then return false end
  g.wave, g.nextWave = g.wave + 1, 14
  local z = g.wave == 2 and 40 or -24
  for i = -2, 2 do
    spawn(g, i == 0 and "hero" or i % 2 == 0 and "walker" or "rocket", i * 16 + 8, z)
    spawn(g, i % 2 == 0 and "tank" or "rifle", i * 16 + 8, z - 16)
  end
  g.events.siren = true
  return false
end
local function blocked(g, x, z, r)
  for _, b in ipairs(g.buildings) do
    if b.hp > 0 and math.abs(x - b.x) < b.w / 2 + r and math.abs(z - b.z) < b.w / 2 + r then return true end
  end
end
local function fire(g, u, t)
  if u.kind == "medic" then
    local ally
    for _, a in ipairs(g.units) do
      if a.hp > 0 and a.hp < a.max and (a.x - u.x) ^ 2 + (a.z - u.z) ^ 2 < 225 then
        ally = a
        break
      end
    end
    if ally then
      ally.hp = math.min(ally.max, ally.hp + 30)
      ally.heal = 0.45
    end
    return
  end
  local n = u.kind == "hero" and 2 or u.kind == "walker" and 1 or 0
  for j = -n, n do
    local speed = u.kind == "rifle" and 32 or 19
    table.insert(g.shots, {
      x = u.x,
      z = u.z,
      y = u.h * 0.76,
      dx = sin(u.aim + j * 0.19) * speed,
      dz = cos(u.aim + j * 0.19) * speed,
      life = 2,
      damage = t[4] + (g.siege and 2 or 0),
    })
  end
  g.events.fire = true
end
function Army.step(g, dt)
  for _, u in ipairs(g.units) do
    if u.hp > 0 then
      u.flash = math.max(0, u.flash - dt)
      u.freeze = math.max(0, u.freeze - dt)
      u.stun = math.max(0, u.stun - dt)
      u.heal = math.max(0, (u.heal or 0) - dt)
      if u.push then
        local x, z = u.x - dt * 20 * sin(u.yaw), u.z - dt * 20 * cos(u.yaw)
        if not blocked(g, x, z, 0.8) and math.max(math.abs(x), math.abs(z)) < 54 then
          u.x, u.z = x, z
        end
        u.push = u.push > 20 * dt and u.push - 20 * dt or nil
      end
      if u.freeze + u.stun == 0 then
        local dx, dz = g.x - u.x, g.z - u.z
        local d = sqrt(dx * dx + dz * dz)
        local t = types[u.kind]
        if not u.aim then
          u.yaw = math.atan(dx, dz)
          local step = t[5] * dt / math.max(0.1, d)
          if d > t[2] * 0.6 then
            if not blocked(g, u.x + dx * step, u.z, 0.8) then u.x = u.x + dx * step end
            if not blocked(g, u.x, u.z + dz * step, 0.8) then u.z = u.z + dz * step end
          end
        end
        if d < t[2] or u.aim then
          u.timer = u.timer - dt
          if u.timer < 0.68 and not u.aim then u.aim = u.yaw end
          if u.timer <= 0 then
            fire(g, u, t)
            u.timer, u.aim = t[3], nil
          end
        end
      end
    end
  end
  for i = #g.shots, 1, -1 do
    local s = g.shots[i]
    s.x, s.z, s.life = s.x + s.dx * dt, s.z + s.dz * dt, s.life - dt
    if (g.x - s.x) ^ 2 + (g.z - s.z) ^ 2 < 6 then
      if g.hurt <= 0 and g.dash <= 0 then
        g.hp = math.max(0, g.hp - s.damage)
        g.hurt, g.shake, g.events.hurt = 0.56, 0.14, true
      end
      s.life = 0
    end
    if s.life <= 0 or blocked(g, s.x, s.z, 0) then table.remove(g.shots, i) end
  end
end
return Army
