local Combat = { range = 65 }
local sin, cos, abs, sqrt = math.sin, math.cos, math.abs, math.sqrt
local function distance(a, b) return sqrt((a.x - b.x) ^ 2 + (a.z - b.z) ^ 2) end
local function effect(g, a, b, r, life)
  table.insert(g.fx, {
    x = a.x,
    z = a.z,
    y = a.h or 3,
    tx = b and b.x,
    tz = b and b.z,
    ty = b and b.h,
    r = r,
    life = life,
    max = life,
  })
end
local function area(g, pt, r, power, hit, status)
  effect(g, pt, nil, r, 0.4)
  for _, b in ipairs(g.victims) do
    if b.hp > 0 and distance(pt, b) < r + b.w * 0.5 then
      if status and b.unit then b[status] = g.tier >= 5 and 2.3 or 1.3 end
      hit(g, b, power, true)
    end
  end
end
local function chain(g, hit, power)
  local source, used = g, {}
  for i = 1, g.tier >= 1 and 6 or 4 do
    local nearest, limit = nil, i == 1 and 32 or g.tier >= 2 and 24 or 18
    for _, b in ipairs(g.victims) do
      if b.hp > 0 and not b.shield and not used[b] and distance(source, b) < limit then
        nearest, limit = b, distance(source, b)
      end
    end
    if not nearest then break end
    effect(g, source, nearest, 0.18 + 0.05 * g.tier, 0.36)
    if nearest.unit and g.tier == 6 then nearest.stun = 1.5 end
    hit(g, nearest, power, true)
    source, used[nearest], power = nearest, true, power * (g.tier >= 4 and 0.95 or 0.82)
  end
end
local function field(g, d, r, power, count)
  table.insert(
    g.fields,
    { x = g.x + d * sin(g.yaw), z = g.z + d * cos(g.yaw), r = r, power = power, n = count, t = 0 }
  )
end
-- 光炮沿地面方向贯穿，准星只预报主束，侧束复用同一碰撞判定。
local function inBeam(g, b, sx, sz)
  if b.hp <= 0 or b.shield then return false end
  local x, z = b.x - g.x, b.z - g.z
  local d = x * sx + z * sz
  local width = g.tier >= 1 and 3.5 or 2.5
  return d > 0 and d < Combat.range and abs(x * sz - z * sx) < width + b.w / 2
end
function Combat.aimed(g)
  local sx, sz = sin(g.yaw), cos(g.yaw)
  for _, b in ipairs(g.victims) do
    if inBeam(g, b, sx, sz) then return true end
  end
  return false
end
local function beam(g, hit)
  local yaw = g.yaw
  g.beam = { x = g.x, z = g.z, yaw = yaw, life = 0.42 }
  local n = g.tier == 6 and 1 or 0
  local struck = {}
  for j = -n, n do
    local a = yaw + j * 0.31
    local sx, sz = sin(a), cos(a)
    if j ~= 0 then
      effect(g, g, { x = g.x + Combat.range * sx, z = g.z + Combat.range * sz, h = 5 }, 0.64, 0.42)
    end
    for _, b in ipairs(g.victims) do
      if not struck[b] and inBeam(g, b, sx, sz) then
        g.beam.hit = true
        struck[b] = true
        hit(g, b, g.tier >= 3 and 190 or 155, true)
        if b.unit and g.tier >= 5 then area(g, b, 6, 38, hit) end
      end
    end
  end
end
local function gust(g, hit)
  local reach = g.tier >= 1 and 32 or 26
  local sx, sz = sin(g.yaw), cos(g.yaw)
  for i = -5, 5 do
    local angle = g.yaw + i * 0.13
    effect(
      g,
      g,
      { x = g.x + sin(angle) * reach, z = g.z + cos(angle) * reach, h = 1 },
      0.19 + 0.05 * g.tier,
      0.4
    )
  end
  for _, b in ipairs(g.victims) do
    local x, z = b.x - g.x, b.z - g.z
    local d = x * sx + z * sz
    if d > 0 and d < reach and abs(x * sz - z * sx) < b.w / 2 + d * 0.7 then
      if b.unit then
        b.stun = 1.4
        b.push = g.tier >= 4 and 18 or 9
      end
      hit(g, b, g.tier >= 3 and 115 or 90, true)
    end
  end
  if g.tier == 6 then
    field(g, 14, 15, 44, 1)
    g.fields[#g.fields].t = 0.42
  end
end
local function special(g, hit)
  local id, l = g.form.id, g.tier
  g.power, g.cast, g.events.beam = g.power - g.cost, 0.5, true
  if id == "quake" then
    area(g, g, l >= 1 and 19 or 15, 143, hit, "stun")
    if l >= 4 then field(g, 0, 15, 50, 2) end
  elseif id == "arc" then
    chain(g, hit, 108)
  elseif id == "flux" then
    field(g, 12, l >= 1 and 18 or 14, l >= 2 and 37 or 27, l >= 4 and 7 or 5)
  elseif id == "flare" then
    field(g, 22, l >= 1 and 14 or 11, l >= 3 and 40 or 31, l >= 4 and 7 or 5)
    if l == 6 then
      field(g, 8, 9, 24, 4)
      field(g, 36, 9, 24, 4)
    end
  elseif id == "prism" then
    beam(g, hit)
  elseif id == "gale" then
    gust(g, hit)
  elseif id == "blade" then
    field(g, 0, 9, 34, 3)
  else
    area(g, g, id == "spine" and 14 or 11, id == "rhino" and 124 or 102, hit, "stun")
  end
end
function Combat.dash(g)
  local id = g.form.id
  g.dash = id == "arc" and 0.15 or id == "gale" and 0.55 or 0.43
  g.cool, g.events.rush = g.cooldown - (id == "gale" and g.tier >= 5 and 0.4 or 0), true
  g.dashHits = {}
  if id == "prism" then g.power = math.min(100, g.power + (g.tier >= 2 and 24 or 12)) end
  if id == "flux" and g.tier >= 5 then field(g, 12, 12, 14, 3) end
  if id == "quake" and g.tier == 6 then field(g, 0, 14, 86, 1) end
  if id == "flare" then g.fireTrail = 0 end
  if id == "arc" then
    g.phase = 0.38
    if g.tier >= 5 then g.discharge = true end
  end
end
function Combat.ram(g, b, hit)
  if g.dashHits[b] then return end
  g.dashHits[b] = true
  local id = g.form.id
  if b.unit and id == "quake" then b.stun = 2 end
  hit(g, b, id == "rhino" and 142 or id == "quake" and (g.tier >= 2 and 175 or 120) or 80)
end
function Combat.step(g, dt, input, hit)
  local id = g.form.id
  for i = #g.fx, 1, -1 do
    local e = g.fx[i]
    e.life = e.life - dt
    if e.life <= 0 then table.remove(g.fx, i) end
  end
  for i = #g.fields, 1, -1 do
    local f = g.fields[i]
    f.t = f.t - dt
    if f.t <= 0 then
      if id == "gale" then
        for _, u in ipairs(g.units) do
          if distance(u, f) < f.r then
            u.push = nil
            u.x, u.z = (u.x + g.x) / 2, (u.z + g.z) / 2
          end
        end
      end
      if id == "blade" then
        f.x, f.z = g.x, g.z
      end
      if id == "flux" then
        for _, u in ipairs(g.units) do
          if distance(u, f) < f.r then
            local k = g.tier >= 3 and 0.55 or 0.28
            u.x, u.z = u.x + (f.x - u.x) * k, u.z + (f.z - u.z) * k
            if g.tier >= 3 then u.stun = 0.4 end
          end
        end
      end
      area(g, f, f.r, f.power, hit)
      f.n, f.t = f.n - 1, 0.32
      if f.n == 0 then
        if id == "flux" and g.tier == 6 then area(g, f, 19, 82, hit) end
        table.remove(g.fields, i)
      end
    end
  end
  if g.dash > 0 then
    local radius = id == "gale" and (g.tier >= 2 and 10 or 7) or id == "blade" and 7 or 4
    for _, b in ipairs(g.victims) do
      if b.hp > 0 and distance(g, b) < radius + b.w * 0.5 then Combat.ram(g, b, hit) end
    end
    if id == "flare" and g.tier >= 2 then
      g.fireTrail = g.fireTrail - dt
      if g.fireTrail <= 0 then
        field(g, 0, g.tier >= 5 and 8 or 4, 13, 3)
        g.fireTrail = 0.14
      end
    end
  elseif g.discharge then
    g.discharge = nil
    chain(g, hit, 57)
  end
  if input.beam and g.power >= g.cost and g.cast == 0 then special(g, hit) end
  if input.claw and g.swing == 0 then
    g.chain = g.chain % 3 + 1
    g.swing, g.chainTime, g.events.claw = g.form.period, 1.15, true
    local fin = g.chain == 3
    if fin and id == "quake" then
      area(g, g, g.tier >= 3 and 17 or 12, 105, hit, "stun")
      g.events.blast = true
      return
    end
    if fin and id == "arc" and g.tier >= 3 then chain(g, hit, 34) end
    for _, b in ipairs(g.victims) do
      local forward = (b.x - g.x) * sin(g.yaw) + (b.z - g.z) * cos(g.yaw)
      local reach = 6.4 + (id == "gale" and 2 or 0)
      if b.hp > 0 and distance(g, b) < b.w * 0.5 + reach and (forward > 0 or fin or id == "blade") then
        local power = g.form.period * (fin and 183 or 102)
        hit(g, b, power)
      end
    end
  end
end
return Combat
