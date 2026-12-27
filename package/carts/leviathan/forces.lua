local C, mesh = phos.color, phos.gfx.mesh
local F = {}
local function bolt(v, e, t)
  local x, y, z = e.x, e.y, e.z
  for i = 1, 6 do
    local u = i / 6
    local jitter = i < 6 and math.sin(i * 42 + t * 39) * 0.9 or 0
    local a, b, c = e.x + (e.tx - e.x) * u + jitter, e.y + (e.ty - e.y) * u - jitter, e.z + (e.tz - e.z) * u
    local dx, dy, dz = a - x, b - y, c - z
    local len = math.sqrt(dx * dx + dy * dy + dz * dz)
    if len > 0.001 then
      v.cam:draw(v.dst, v.parts.ray, (x + a) * 0.5, (y + b) * 0.5, (z + c) * 0.5, {
        yaw = math.atan(dx, dz),
        pitch = -math.atan(dy, math.sqrt(dx * dx + dz * dz)),
        sx = e.r,
        sy = e.r,
        sz = len,
      })
    end
    x, y, z = a, b, c
  end
end
local steel = C.rgb(88, 108, 122)
local dark = C.rgb(39, 41, 57)
local function model(kind)
  local m = mesh()
  local function box(x, y, z, w, h, d, c)
    m:box(x, y, z, w, h, d, c, C.mix(c, dark, 0.45), C.mix(c, C.white, 0.32))
  end
  local ace = kind == "hero"
  local armor = ace and C.red or kind == "medic" and C.green or steel
  if kind == "tank" or kind == "medic" then
    for s = -1, 1, 2 do
      box(s * 1, 0.5, 0, 0.7, 0.95, 3.9, dark)
      for i = -2, 2 do
        box(s * 1.34, 0.45, i * 0.7, 0.1, 0.55, 0.48, steel)
      end
    end
    box(0, 0.9, 0, 2.5, 0.66, 3.4, armor)
    box(0, 1.45, 0.15, 1.84, 0.8, 1.84, armor)
    if kind == "tank" then
      box(0, 1.65, 1.8, 0.3, 0.3, 2.8, dark)
      box(0, 1.65, 3.1, 0.44, 0.44, 0.5, C.orange)
    else
      box(0, 1.9, 0, 1, 0.12, 0.3, C.white)
      box(0, 1.9, 0, 0.3, 0.12, 1, C.white)
    end
  else
    local small = kind == "rifle" or kind == "rocket"
    for s = -1, 1, 2 do
      box(s * 0.47, 0.99, 0, 0.57, 1.9, 0.78, dark)
      box(s * 0.47, 0.4, 0.1, 0.73, 0.74, 1, armor)
      box(s * 1.07, 2.7, 0, 0.68, 1.35, 0.95, armor)
      if not small then
        box(s * 1.21, 3.27, 0, 0.95, 0.8, 1.3, ace and C.white or C.orange)
        box(s * 1.1, 2.3, 0.98, 0.55, 0.55, 1.6, dark)
        if ace then box(s * 1.1, 4.02, -0.32, 0.21, 1.5, 0.38, C.yellow) end
      end
    end
    box(0, 2.46, 0, 1.58, 1.55, 1.1, armor)
    box(0, 3.61, 0, 0.97, 0.84, 0.93, dark)
    box(0, 3.63, 0.49, 0.9, 0.25, 0.16, C.red)
    if small then
      local w = kind == "rocket" and 0.65 or 0.28
      box(0.95, 3.19, 0.75, w, w, 3.4, dark)
      box(0.95, 3.19, 2.44, w, w, 0.39, C.orange)
    end
  end
  return m
end
function F.new()
  local m = { shot = mesh(), stun = mesh() }
  for _, k in ipairs({ "hero", "tank", "medic", "rocket", "walker", "rifle" }) do
    m[k] = model(k)
  end
  m.shot:box(0, 0, 0, 0.28, 0.28, 1.7, C.yellow, C.orange, C.white)
  m.stun:box(0, 0, 0, 1, 1, 1, C.cyan, C.blue, C.white)
  return m
end
function F.draw(v, g)
  local m, c, d = v.forces, v.cam, v.dst
  local color = C[g.form.color]
  for _, u in ipairs(g.units) do
    if u.hp > 0 then
      local k = (u.kind == "tank" or u.kind == "medic") and 1 or u.h / 4
      c:draw(d, m[u.kind], u.x, 0, u.z, { sx = k, sy = k, sz = k, yaw = u.yaw })
      if u.stun > 0 then c:draw(d, m.stun, u.x, u.h * 0.06, u.z, { sx = u.w, sy = 0.1, sz = u.w }) end
      local x, y, _, ok = c:project(u.x, u.h + 0.7, u.z)
      if ok then
        x, y = math.floor(x), math.floor(y)
        local ink = u.stun > 0 and C.cyan
          or u.flash > 0 and C.white
          or (u.heal > 0 or u.kind == "medic") and C.green
          or C.red
        d:rect(x - 4, y, 9, 1, C.black)
        d:rect(x - 4, y, math.ceil(9 * u.hp / u.max), 1, ink)
        if u.aim and u.stun == 0 then d:glow(x, y, 7, C.orange, 0.92) end
      end
    end
  end
  for _, s in ipairs(g.shots) do
    c:draw(d, m.shot, s.x, s.y, s.z, { yaw = math.atan(s.dx, s.dz) })
  end
  if g.form.id == "flux" then
    for _, f in ipairs(g.fields) do
      local a = g.time * 4
      for j = 1, 2 + g.tier // 2 do
        local r = f.r * (0.52 + 0.4 * math.sin(a + j))
        c:draw(d, v.art.shield, f.x, j * 0.8, f.z, { sx = r, sz = r, roll = math.sin(a + j) * 0.22, yaw = a })
      end
    end
  end
  for _, e in ipairs(g.fx) do
    local t = 1 - e.life / e.max
    if e.tx and g.form.id == "arc" then
      bolt(v, e, t)
    elseif e.tx then
      local x, y, z = e.tx - e.x, e.ty - e.y, e.tz - e.z
      c:draw(d, v.parts.ray, e.x + x / 2, e.y + y / 2, e.z + z / 2, {
        yaw = math.atan(x, z),
        pitch = -math.atan(y, math.sqrt(x * x + z * z)),
        sx = e.r,
        sy = e.r,
        sz = math.sqrt(x * x + y * y + z * z),
      })
    else
      local r = e.r * (0.25 + 0.75 * t)
      local h = (1 - t) * (2.4 + g.tier * 0.54)
      c:draw(d, v.parts.shock, e.x, 0, e.z, { sx = r, sy = h, sz = r, yaw = t * 0.45 })
      local x, y, _, ok = c:project(e.x, 1, e.z)
      if ok then d:glow(math.floor(x), math.floor(y), 28, color, 0.35 * (1 - t)) end
    end
  end
end
return F
