-- 局部坐标中鼻尖朝 +Z。截面环共用相邻顶点，硬边明暗保留低多边形轮廓。
local C = phos.color
local mesh = phos.gfx.mesh
local sin, cos = math.sin, math.cos
local Beast = {}
local ink = C.rgb(13, 26, 43)
local plate = C.rgb(29, 61, 78)
local rim = C.rgb(68, 111, 124)
local edge = C.rgb(163, 167, 151)
local jade = C.rgb(16, 164, 164)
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
  horn(m, x, y + 0.52 * k, z - 0.4 * k, 0.39 * k, 1.06 * k, tilt, -0.92 * k, C.cyan, pearl)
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
        C.cyan
      )
    end
  end
  for _, s in ipairs({ -1, 1 }) do
    fin(m, s * 1.7, 5, 0.08, 1.1, s * 0.93)
    horn(m, s * 2, 4.7, 0.68, 0.62, 1.12, s * 1.58, -0.46, plate, rim)
  end
  return m
end

local function head()
  local m = mesh()
  shell(m, {
    { -0.68, 0, 0, 0, 0.4 },
    { -0.5, 1.06, 1.36, 0, 0.55, plate },
    { 0.1, 1.19, 1.58, 0, 0.56, rim },
    { 0.77, 1.04, 1.27, 0, 0.22, rim },
    { 1.12, 0, 0, 0, 0.2, edge },
  }, 8, ink)
  m:box(0, -0.34, 1.64, 1.68, 0.43, 1.6, ink, ink, rim)
  m:box(0, -0.62, 1.61, 1.5, 0.21, 1.54, rim, plate, ink)
  m:box(0, -0.28, 2.45, 1.33, 0.1, 0.03, C.orange)
  for _, s in ipairs({ -1, 1 }) do
    horn(m, s * 0.74, 0.54, -0.04, 0.54, 1.64, s * 0.88, -1.44, edge, C.white)
    horn(m, s * 0.91, 0.08, 0.12, 0.45, 0.64, s * 1.09, -1.02, jade, C.cyan)
    m:box(s * 0.81, 0.19, 1.44, 0.43, 0.19, 0.65, C.yellow, C.orange, C.white)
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
    horn(m, 0, -1, -0.28, 0.51, 0.42, 0, -1.31, jade, C.cyan)
  else
    m:box(0, -1.89, 0.31, 1.65, 0.56, 1.92, plate, ink, plate)
  end
  return m
end

function Beast.new()
  local tail = mesh()
  shell(tail, {
    { -0.74, 0, 0, 0, 0 },
    { 0, 1, 1.15, 0, 0, plate },
    { 0.7, 0.64, 0.72, 0, 0, rim },
    { 0.85, 0, 0, 0, 0, plate },
  }, 7, ink)
  fin(tail, 0, 0.42, 0, 0.58, 0)
  return { body = trunk(), head = head(), arm = limb(true), leg = limb(false), tail = tail }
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
  local stride = sin(g.walk)
  local pulse = 0.09 * sin(g.time * 3) + 0.13 * math.abs(stride)
  local lunge = g.dash > 0 and 0.22 or 0
  local swipe = sin(g.swing / 0.44 * math.pi)
  local twist = (g.chain == 1 and 1 or -1) * swipe
  part(parts.body, 0, pulse, 0, lunge, -stride * 0.04, twist * 0.28)
  part(
    parts.head,
    twist * 0.6,
    6.07 + pulse - lunge * 3,
    1.3 + lunge * 5,
    g.beam and -0.18 or 0.05,
    -stride * 0.09,
    twist * 0.4
  )
  for _, s in ipairs({ -1, 1 }) do
    local strike = (g.chain == 3 or (s == 1) == (g.chain == 1)) and swipe or 0
    part(
      parts.arm,
      s * (2.16 - strike * 0.46),
      4.66 + pulse - lunge * 2,
      0.26 + strike * 1.5 + lunge * 4,
      -0.39 + s * stride * 0.26 - strike * 1.06,
      s * (0.27 + strike * 0.51)
    )
    part(parts.leg, s, 2.17 + math.max(0, s * stride) * 0.45, s * stride * 0.83 - 0.42, -s * stride * 0.18)
  end
  local x, z = 0, -1.23
  for i = 1, 9 do
    local k = 1.1 - i * 0.092
    local turn = sin(g.time * 2 - i * 0.46) * 0.51 + swipe * 0.72
    x, z = x + sin(turn) * k * 1.26, z - cos(turn) * k * 1.26
    part(parts.tail, x, 0.53 + 1.9 * k * k, z, 0, 0, -turn, k)
  end
end

return Beast
