-- 局部坐标中鼻尖朝 +Z。截面环共用相邻顶点，硬边明暗保留低多边形轮廓。
local C = phos.color
local mesh = phos.gfx.mesh
local sin, cos = math.sin, math.cos
local Beast = {}
local ink = C.rgb(13, 26, 43)
local plate, rim, edge
local jade, glint
local pearl = C.rgb(200, 255, 217)

local function shell(m, rings, n, base)
  local last
  for _, r in ipairs(rings) do
    local ring = {}
    for i = 1, n do
      local a = math.pi * 2 * i / n
      ring[i] = { r[4] + sin(a) * r[2], r[1], r[5] + cos(a) * r[3] }
    end
    if last then
      for i = 1, n do
        local j = i % n + 1
        local light = 0.46 + 0.32 * sin((i + 0.5) * math.pi * 2 / n)
        local tint = C.mix(base, r[6], light)
        m:triangle(last[i], last[j], ring[j], tint)
        m:triangle(last[i], ring[j], ring[i], C.mix(tint, r[6], 0.16))
      end
    end
    last = ring
  end
end

local function horn(m, x, y, z, w, h, dx, dz, color, shine)
  local a, b, c, d = { x - w, y, z }, { x, y, z + w }, { x + w, y, z }, { x, y, z - w }
  local tip = { x + dx, y + h, z + dz }
  m:triangle(a, b, tip, color)
  m:triangle(b, c, tip, shine)
  m:triangle(c, d, tip, shine)
  m:triangle(d, a, tip, color)
end

local function fin(m, x, y, z, k, tilt)
  horn(m, x, y, z, 0.52 * k, 1.46 * k, tilt, -1.24 * k, plate, jade)
  horn(m, x, y + 0.52 * k, z - 0.4 * k, 0.39 * k, 1.06 * k, tilt, -0.92 * k, glint, pearl)
end

local function trunk()
  local m = mesh()
  shell(m, {
    { 1.5, 0, 0, 0, -0.4 },
    { 2, 1.36, 1.37, 0, -0.5, plate },
    { 3, 1.54, 1.59, 0, -0.34, rim },
    { 4.22, 1.94, 1.55, 0, 0, plate },
    { 5.21, 2.26, 1.28, 0, 0.4, rim },
    { 6, 1.02, 0.96, 0, 0.7, edge },
    { 6.1, 0, 0, 0, 0.7, rim },
  }, 10, ink)
  for i = 0, 4 do
    local y = 2.42 + i * 0.64
    local z = -1.87 + 0.06 * i * i
    fin(m, 0, y, z, 0.64 + i * 0.14, 0)
    for _, s in ipairs({ -1, 1 }) do
      local x = s * (0.98 + i * 0.1)
      horn(m, x, y, z + 0.57, 0.48, 0.9, s * 0.32, -0.67, plate, rim)
      m:triangle(
        { x, y + 0.32, z + 0.03 },
        { x + s * 0.25, y + 0.68, z - 0.09 },
        { x + s * 0.22, y + 0.36, z + 0.1 },
        glint
      )
    end
  end
  for _, s in ipairs({ -1, 1 }) do
    fin(m, s * 1.7, 5, 0.08, 1.1, s * 0.93)
    horn(m, s * 2, 4.7, 0.68, 0.62, 1.12, s * 1.58, -0.46, plate, rim)
  end
  return m
end

local function head(id, tier)
  local m = mesh()
  shell(m, {
    { -0.68, 0, 0, 0, 0.4 },
    { -0.5, 1.06, 1.36, 0, 0.55, plate },
    { 0.1, 1.19, 1.58, 0, 0.56, rim },
    { 0.77, 1.04, 1.27, 0, 0.22, rim },
    { 1.12, 0, 0, 0, 0.2, edge },
  }, 8, ink)
  shell(m, {
    { -0.64, 0, 0, 0, 1.66 },
    { -0.47, 0.79, 1, 0, 1.59, plate },
    { -0.17, 0.95, 1.16, 0, 1.5, rim },
    { 0.12, 0.56, 0.85, 0, 1.52, edge },
    { 0.17, 0, 0, 0, 1.52, rim },
  }, 8, ink)
  m:box(0, -0.62, 1.61, 1.5, 0.21, 1.54, rim, plate, ink)
  m:box(0, -0.28, 2.45, 1.33, 0.1, 0.03, C.orange)
  for _, s in ipairs({ -1, 1 }) do
    local k = 1 + tier * 0.08
    if id == "quake" then
      horn(m, s * 0.8, 0.4, 0.1, 0.68, 0.94, s * 1.72 * k, 1.35, rim, edge)
      for j = 1, 3 do
        m:box(s * 0.72, 0.53, 0.32 * j, 0.61, 0.33, 0.22, plate, rim, edge)
      end
    elseif id == "rhino" then
      horn(m, s * 0.38, 0.51, 1.19, 0.49, 1.42 * k, s * 0.44, 2.31, edge, C.white)
      horn(m, s * 0.83, 0.41, 0.2, 0.5, 1.2, s * 1.95, -0.74, plate, jade)
    elseif id == "arc" or id == "flux" then
      for i = 0, 2 do
        horn(m, s * 0.82, 0.42, 1 - i * 0.56, 0.37, 1.41 + i * 0.43, s * k * (i + 0.6), -1.33, jade, glint)
      end
    elseif id == "gale" or id == "flare" then
      horn(m, s * 0.42, 0.82, 1, 0.32, 0.7, s * 0.25, -2.42, glint, edge)
      horn(m, s * 0.91, 0.34, 0.5, 0.56, 0.45, s * 1.57, -2.82, plate, jade)
      horn(m, s * 0.26, 0.02, 2.2, 0.37, -0.58, 0, 0.98, edge, glint)
    elseif id == "base" then
      horn(m, s * 0.76, 0.3, 0, 0.53, 0.59, s * 0.42, -0.5, glint, C.white)
    elseif id == "spine" then
      for i = 0, 4 do
        horn(
          m,
          s * 0.22 * i,
          0.48,
          0.74 - i * 0.22,
          0.36,
          (2.47 - i * 0.33) * k,
          s * i * 0.41,
          -0.94,
          jade,
          pearl
        )
      end
    elseif id == "blade" then
      horn(m, s * 0.74, 0.53, 0.12, 0.61, 1.71, s * 0.25, -1.55, plate, glint)
      horn(m, s * 0.9, -0.3, 1.37, 0.28, -0.69, s * 0.5, 1.94, jade, edge)
    else
      for j = 0, 2 do
        m:box(s * 0.95, 0.49 - j * 0.37, 1.02, 0.36, 0.22, 1.9, jade, ink, glint)
      end
      horn(m, s * 0.57, 0.74, 0.1, 0.47, 0.87, s * 0.96, -2, glint, rim)
    end
    horn(m, s * 0.91, 0.08, 0.12, 0.45, 0.64, s * 1.09, -1.02, jade, glint)
    m:triangle({ s * 0.44, 0.14, 1.86 }, { s * 1.16, 0.49, 1.05 }, { s * 1.06, 0.07, 1.46 }, glint)
    horn(m, s * 0.64, 0.32, 1.51, 0.31, 0.51, s * 0.97, -1.32, ink, rim)
    for j = 0, 3 do
      horn(m, s * (0.48 + j * 0.11), -0.36, 2.57 - j * 0.23, 0.1, -0.36, 0, 0.04, edge, C.white)
    end
    horn(m, s * 0.63, -0.08, 2.44, 0.14, -0.56, 0, 0, edge, C.white)
    horn(m, s * 0.66, 0.39, 1.56, 0.43, 0.45, s * 0.83, -1.38, plate, rim)
  end
  return m
end

local function limb(arm)
  local m = mesh()
  local r = arm and 0.81 or 1.07
  shell(m, {
    { -2.17, 0, 0, 0, 0.42 },
    { -1.92, r * 0.84, r, 0, 0.36, plate },
    { -1.05, r * 0.67, r * 0.74, 0, 0.12, rim },
    { 0, r, r, 0, 0, plate },
    { 0.62, r * 0.71, r * 0.7, 0, 0, rim },
    { 0.84, 0, 0, 0, 0, edge },
  }, 7, ink)
  for i = -1, 1 do
    horn(m, i * r * 0.52, -1.82, 1, 0.21, arm and -0.94 or -0.31, i * 0.09, 0.72, edge, C.white)
  end
  if arm then
    horn(m, 0, 0.24, 0, 0.73, 1.05, 0, -0.52, rim, edge)
    horn(m, 0, -1, -0.28, 0.51, 0.42, 0, -1.31, jade, glint)
  else
    m:box(0, -1.89, 0.31, 1.65, 0.56, 1.92, plate, ink, plate)
  end
  return m
end

local function mantle(id, s, tier)
  local m = mesh()
  local k = 1 + tier * 0.07
  if id == "base" then
    horn(m, 0, 0, 0, 0.34, 0.5, s * 0.6, -0.7, rim, edge)
    return m
  end
  if id == "gale" or id == "flare" then
    local skin = C.mix(ink, glint, 0.44)
    local root = { 0, 0, 0 }
    local wrist = { s * 2, 2.7, -0.4 }
    local last = { s * 1, -0.8, -1 }
    for i = 1, 6 do
      local notch = id == "flare" and i % 2 * 0.91 or 0
      local tip = { s * (1.1 + i * 0.88 - notch) * k, (-1.6 + i * 0.77 - notch) * k, -3.5 + i * 0.32 }
      m:triangle(wrist, last, tip, i % 2 == 0 and skin or jade)
      m:triangle(wrist, tip, { tip[1], tip[2] + 0.21, tip[3] }, glint)
      last = tip
    end
    m:triangle(root, wrist, { s * 1, -0.8, -1 }, skin)
    horn(m, 0, 0, 0, 0.52, 3, s * 2, -0.4, rim, glint)
  elseif id == "quake" or id == "flux" then
    for i = 0, 2 do
      m:box(s * (0.4 - i * 0.2), 0.65 - i * 0.5, -0.3 - i * 0.43, 2.14 - i * 0.19, 0.6, 1.48, plate, ink, rim)
      m:box(s * (0.4 - i * 0.2), 0.6 - i * 0.5, -1.06 - i * 0.43, 1.78, 0.13, 0.11, glint)
    end
    if id == "flux" then horn(m, s * 0.8, 1, 0, 0.67, 2.45, s * 0.85, -0.65, glint, pearl) end
  elseif id == "prism" then
    m:box(s * 0.5, 0.6, 0.36, 0.95, 0.98, 4, plate, ink, rim)
    m:box(s * 0.5, 0.6, 2.42, 0.68, 0.65, 0.22, glint)
    m:box(s * 0.5, 1.13, 0.36, 0.22, 0.1, 3.8, glint)
  else
    for i = 0, (id == "spine" and 7 or 3) do
      local h = (id == "blade" and 0.2 or 1.2) + 0.21 * i
      local dx = s * (id == "arc" and 2.3 or 1.4) * k
      horn(m, s * 0.2, 0.6 - i * 0.29, -i * 0.23, 0.44, h * k, dx, -1.45, jade, glint)
      if id == "arc" then
        horn(m, dx, h + 0.34 - i * 0.29, -1.3 - i * 0.23, 0.24, 1.1, -s * 0.4, 0, glint, pearl)
      end
    end
  end
  return m
end
function Beast.new(f, tier)
  glint = C.mix(C[f.color], C.white, f.id == "spine" and 0.43 or 0.09)
  plate = C.mix(C.rgb(21, 36, 52), glint, f.id == "spine" and 0.43 or 0.13)
  rim = C.mix(plate, glint, 0.29)
  edge = C.mix(rim, C.white, 0.47)
  jade = C.mix(plate, glint, 0.59)
  -- 同一环的尖刺合批，分裂冰锥无需逐根提交。
  local shock = mesh()
  for i = 1, 20 do
    local a = i * math.pi / 10
    horn(shock, sin(a), 0, cos(a), 0.075, 1 + 0.3 * sin(11 * i), 0.09 * sin(a), 0.09 * cos(a), jade, glint)
  end
  local ray = mesh()
  ray:box(0, 0, 0, 1, 1, 1, glint, jade, pearl)
  local crown, aura = mesh(), mesh()
  if tier == 6 then
    for i = 1, 12 do
      local a = i * math.pi / 6
      horn(
        crown,
        sin(a) * 1.4,
        0,
        cos(a) * 1.18,
        0.32,
        1.4 + cos(a * 3) * 0.55,
        sin(a) * 1.15,
        cos(a) * 1.21,
        jade,
        pearl
      )
      horn(
        aura,
        sin(a) * 4.2,
        sin(a * 3) * 0.65,
        cos(a) * 4.2,
        0.14,
        0.58,
        cos(a) * 0.63,
        -sin(a) * 0.63,
        glint,
        pearl
      )
    end
  end
  local tail = mesh()
  shell(tail, {
    { -0.74, 0, 0, 0, 0 },
    { 0, 1, 1.15, 0, 0, plate },
    { 0.7, 0.64, 0.72, 0, 0, rim },
    { 0.85, 0, 0, 0, 0, plate },
  }, 7, ink)
  fin(tail, 0, 0.42, 0, 0.58, 0)
  if f.id == "blade" then
    for s = -1, 1, 2 do
      horn(tail, s * 0.61, 0, 0, 0.42, 0.21, s * 1.46, -1.37, jade, glint)
    end
  end
  return {
    ray = ray,
    crown = crown,
    aura = aura,
    shock = shock,
    wings = { mantle(f.id, -1, tier), mantle(f.id, 1, tier) },
    body = trunk(),
    head = head(f.id, tier),
    arm = limb(true),
    leg = limb(false),
    tail = tail,
  }
end

function Beast.draw(parts, cam, dst, g)
  local sx, sz = sin(g.yaw), cos(g.yaw)
  local function part(m, x, y, z, pitch, roll, yaw, scale)
    cam:draw(
      dst,
      m,
      g.x + x * sz + z * sx,
      y,
      g.z - x * sx + z * sz,
      { yaw = g.yaw + (yaw or 0), pitch = pitch, roll = roll, sx = scale, sy = scale, sz = scale }
    )
  end
  local id = g.form.id
  if g.tier == 6 then
    part(parts.crown, 0, 5.74, 0, 0, 0, 0)
    part(parts.aura, 0, 2 + sin(g.time * 3) * 0.5, 0, 0, 0.17, g.time * 1.8)
  end
  local wing = id == "gale" or id == "flare"
  local heavy = id == "quake" or id == "rhino"
  local stride = sin(g.walk)
  local pulse = 0.09 * sin(g.time * 3) + 0.13 * math.abs(stride)
  local lunge = g.dash > 0 and 0.22 or 0
  local swipe = sin(g.swing / g.form.period * math.pi)
  local cast = sin(g.cast * math.pi * 2)
  local spin = id == "blade" and (g.dash > 0 and g.dash / 0.43 or g.cast * 2) * math.pi * 2 or 0
  local twist = (g.chain == 1 and 1 or -1) * swipe
  local lift = wing and (g.dash > 0 and 1.82 or 0.12) or 0
  pulse = pulse + lift
  part(parts.body, 0, pulse, 0, lunge, -stride * 0.04, twist * 0.28 + spin, heavy and 1.09 or 1)
  part(
    parts.head,
    twist * 0.6,
    6.07 + pulse - lunge * 3,
    1.3 + lunge * 5,
    g.beam and -0.18 or 0.05,
    -stride * 0.09,
    twist * 0.4 + spin,
    id == "rhino" and 1.28 or 1.05
  )
  -- 施法和挥爪同时触发时取较大的抬翼幅度，避免双翼合拢挡住准星。
  local flap = 0
  if wing then
    local liftWing = math.max(cast, swipe * 0.65)
    flap = 0.31 * sin(g.time * 3) * (1 - liftWing) + 0.78 * liftWing
  end
  for _, s in ipairs({ -1, 1 }) do
    part(parts.wings[s == -1 and 1 or 2], s * 1.82, 4.99 + pulse, -0.21, lunge, s * flap, spin)
    local strike = (g.chain == 3 or (s == 1) == (g.chain == 1)) and swipe or 0
    part(
      parts.arm,
      s * (2.16 - strike * 0.46),
      4.66 + pulse - lunge * 2 + (heavy and swipe * 1.25 or cast * 0.5),
      0.26 + strike * 1.5 + lunge * 4,
      -0.39 + s * stride * 0.26 - strike * 1.06,
      s * (0.27 + strike * 0.51 + flap),
      spin,
      heavy and 1.27 or 1
    )
    part(
      parts.leg,
      s,
      2.17 + lift + math.max(0, s * stride) * 0.45,
      s * stride * 0.83 - 0.42,
      -s * stride * 0.18
    )
  end
  local x, z = 0, -1.23
  for i = 1, 9 do
    local k = 1.1 - i * 0.092
    local turn = spin + sin(g.time * 2 - i * 0.46) * 0.51 + swipe * 0.72
    x, z = x + sin(turn) * k * 1.26, z - cos(turn) * k * 1.26
    part(parts.tail, x, 0.53 + (1.9 + lift) * k * k, z, 0, 0, -turn, id == "blade" and i > 6 and 0.96 or k)
  end
end

return Beast
