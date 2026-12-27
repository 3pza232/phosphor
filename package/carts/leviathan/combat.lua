local Combat = {}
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
      if status and b.unit then b[status] = 1.3 end
      hit(g, b, power, true)
    end
  end
end
local function chain(g, hit, power)
  local source, used = g, {}
  for i = 1, 5 + 2 * g.rank[9] do
    local nearest, limit = nil, i == 1 and 32 or 19
    for _, b in ipairs(g.victims) do
      if b.hp > 0 and not b.shield and not used[b] and distance(source, b) < limit then
        nearest, limit = b, distance(source, b)
      end
    end
    if not nearest then break end
    effect(g, source, nearest, 0.28, 0.36)
    hit(g, nearest, power, true)
    source, used[nearest], power = nearest, true, power * 0.87
  end
end
local function field(g, d, r, power, count)
  table.insert(
    g.fields,
    { x = g.x + d * sin(g.yaw), z = g.z + d * cos(g.yaw), r = r, power = power, n = count, t = 0 }
  )
end
local function special(g, hit)
  local id = g.form.id
  g.power, g.cast, g.events.beam = g.power - g.cost, 0.5, true
  if id == "quake" then
    area(g, g, 17, 128, hit, "stun")
    if g.rank[9] > 0 then field(g, 0, 15, 30, g.rank[9]) end
  elseif id == "arc" then
    chain(g, hit, 98)
  elseif id == "flux" then
    field(g, 12, 17, 34, 5 + g.rank[9])
  elseif id == "flare" then
    field(g, 22, 13 + 2 * g.rank[9], 37, 5)
  elseif id == "blade" then
    field(g, 0, 11, 32, 4)
  else
    local rays = id == "spine" and 1 + g.rank[9] or 0
    local cone = id == "gale" or id == "frost"
    local reach = cone and (26 + (id == "gale" and 5 * g.rank[9] or 0)) or id == "spine" and 34 or 65
    if not cone and id ~= 8 then g.beam = { x = g.x, z = g.z, yaw = g.yaw, life = 0.42 } end
    local struck = {}
    for j = -rays, rays do
      local a = g.yaw + j * 0.45
      local sx, sz = sin(a), cos(a)
      if cone then
        for i = -5, 5 do
          local angle = a + i * 0.13
          effect(g, g, { x = g.x + sin(angle) * reach, z = g.z + cos(angle) * reach, h = 1 }, 0.36, 0.4)
        end
      elseif id == "spine" then
        for i = 1, 4 do
          effect(g, { x = g.x + sx * i * 8, z = g.z + sz * i * 8 }, nil, 4, 0.55)
        end
      end
      for _, b in ipairs(g.victims) do
        local x, z = b.x - g.x, b.z - g.z
        local d = x * sx + z * sz
        if
          d > 0
          and d < reach
          and abs(x * sz - z * sx) < b.w / 2 + (cone and d * 0.7 or 2.6 + (id == "rhino" and 1.5 * g.rank[9] or 0))
          and not struck[b]
        then
          struck[b] = true
          if b.unit and id == "frost" then b.freeze = 3 + 0.8 * g.rank[9] end
          if b.unit and id == "gale" then
            b.stun = 2
            b.push = 12
          end
          hit(
            g,
            b,
            (
              id == "frost" and 77
              or id == "gale" and 94
              or id == "spine" and 117
              or id == "prism" and 177
              or 145
            ),
            true
          )
        end
      end
    end
  end
end
function Combat.dash(g)
  local id = g.form.id
  g.dash = (id == "arc" and 0.15 or id == "gale" and 0.64 or 0.43)
  g.cool, g.events.rush = 2.4 - 0.2 * g.rank[7], true
  g.dashHits = {}
  if id == "prism" then g.power = math.min(100, g.power + 23 + 6 * g.rank[9]) end
  if id == "flux" then field(g, 12, 12, 14, 3) end
  if id == "flare" then g.fireTrail = 0 end
end
function Combat.ram(g, b, hit)
  if g.dashHits[b] then return end
  g.dashHits[b] = true
  local id = g.form.id
  if b.unit and id == "frost" then b.freeze = 2 end
  if b.unit and id == "quake" then b.stun = 2 end
  hit(g, b, (id == "rhino" and 168 or id == "quake" and 130 or 84) * (1 + 0.15 * g.rank[8]))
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
      if id == "blade" then
        f.x, f.z = g.x, g.z
      end
      if id == "flux" then
        for _, u in ipairs(g.units) do
          if distance(u, f) < f.r then
            u.x, u.z = (u.x + f.x) / 2, (u.z + f.z) / 2
          end
        end
      end
      area(g, f, f.r, f.power, hit)
      f.n, f.t = f.n - 1, 0.32
      if f.n == 0 then table.remove(g.fields, i) end
    end
  end
  if g.dash > 0 then
    local radius = id == "gale" and 10 or id == "blade" and 8 or id == "spine" and 6 or 4
    for _, b in ipairs(g.victims) do
      if b.hp > 0 and distance(g, b) < radius + b.w * 0.5 then Combat.ram(g, b, hit) end
    end
    if id == "flare" then
      g.fireTrail = g.fireTrail - dt
      if g.fireTrail <= 0 then
        field(g, 0, 5, 13, 3)
        g.fireTrail = 0.14
      end
    end
    if id == "spine" and not g.iceTrail then
      g.iceTrail = 0.1
      area(g, g, 6, 16, hit, "freeze")
    end
  elseif g.iceTrail then
    g.iceTrail = nil
  end
  if g.iceTrail and g.iceTrail <= dt then
    g.iceTrail = nil
  elseif g.iceTrail then
    g.iceTrail = g.iceTrail - dt
  end
  if input.beam and g.power >= g.cost and g.cast == 0 then special(g, hit) end
  if input.claw and g.swing == 0 then
    g.chain = g.chain % 3 + 1
    g.swing, g.chainTime, g.events.claw = g.form.period, 1.15, true
    local fin = g.chain == 3
    if fin and id == "quake" then
      area(g, g, 14, 105, hit, "stun")
      g.events.blast = true
      return
    end
    if fin and id == "arc" then chain(g, hit, 34) end
    for _, b in ipairs(g.victims) do
      local forward = (b.x - g.x) * sin(g.yaw) + (b.z - g.z) * cos(g.yaw)
      local reach = 6 + 0.6 * g.rank[3] + (id == "gale" and 2 or 0)
      if b.hp > 0 and distance(g, b) < b.w * 0.5 + reach and (forward > 0 or fin or id == "blade") then
        local power = g.form.period * (fin and 183 or 102)
        if b.unit and b.freeze > 0 then
          power = power * 2
          b.freeze = 0
        end
        hit(g, b, power)
      end
    end
  end
end
return Combat
