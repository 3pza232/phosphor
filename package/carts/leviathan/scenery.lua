local City = require("city")
local Game = require("game")
local C, G = phos.color, phos.gfx
local sin, cos, pi = math.sin, math.cos, math.pi
local Scenery = {}
local ink = C.rgb(26, 34, 54)
local concrete = C.rgb(74, 85, 102)
local coral = C.rgb(255, 125, 85)
local sun = C.rgb(255, 228, 161)
local skies = {
  { top = C.rgb(111, 77, 125), bottom = coral, haze = C.rgb(228, 132, 112) },
  { top = C.rgb(33, 34, 69), bottom = C.rgb(166, 105, 152), haze = C.rgb(128, 103, 157) },
  { top = C.rgb(11, 23, 45), bottom = C.rgb(68, 123, 139), haze = C.rgb(51, 93, 118) },
  { top = C.rgb(65, 93, 129), bottom = C.rgb(235, 187, 123), haze = C.rgb(205, 163, 139) },
  { top = C.rgb(55, 54, 66), bottom = C.rgb(178, 121, 84), haze = C.rgb(137, 111, 108) },
  { top = C.rgb(18, 19, 36), bottom = C.rgb(160, 63, 86), haze = C.rgb(94, 64, 96) },
}

local function quad(m, x, z, y, w, d, ink)
  local a, b = { x - w / 2, y, z - d / 2, 0, 1 }, { x + w / 2, y, z - d / 2, 1, 1 }
  local c, e = { x + w / 2, y, z + d / 2, 1, 0 }, { x - w / 2, y, z + d / 2, 0, 0 }
  m:triangle(a, b, c, ink)
  m:triangle(a, c, e, ink)
end

local function road()
  local map = G.canvas(96, 96)
  map:clear(C.rgb(44, 51, 68))
  for i = 0, 95 do
    map:plot((i * 23) % 96, i, ink)
    if i % 12 < 5 then
      map:plot(i, 0, C.yellow)
      map:plot(0, i, C.yellow)
    end
  end
  map:rect(13, 13, 70, 70, concrete)
  map:rect(14, 14, 68, 68, C.dark_gray)
  map:rect(15, 15, 66, 66, C.rgb(59, 64, 78))
  for i = 2, 10, 2 do
    map:rect(i, 12, 1, 4, C.gray)
    map:rect(12, i, 4, 1, C.gray)
  end
  local m = G.mesh()
  for j = -3, 3 do
    for i = -3, 3 do
      quad(m, i * City.step, j * City.step, 0, City.step, City.step, C.rgb(255, 255, 255))
    end
  end
  return m, map
end

local function facade(kind)
  local tex = G.canvas(36, 54)
  local shades = { C.rgb(78, 92, 112), C.rgb(91, 78, 92), C.rgb(50, 79, 95), C.rgb(99, 48, 55) }
  tex:clear(shades[kind])
  for j = 1, 10 do
    local y = 5 * j - 2
    tex:rect(2, y, 32, 3, ink)
    for i = 1, 6 do
      local n = (i * 29 + j * 13 + i * j * 5 + kind * 17) % 19
      local bright = kind == 4 and C.orange or (kind == 3 and C.cyan or sun)
      tex:rect(i * 5 - 2, y, kind == 2 and 4 or 3, 2, n < 6 and bright or C.dark_gray)
    end
    tex:rect(0, y + 3, 36, 1, ink, 0.4)
  end
  if kind == 4 then
    tex:rect(13, 0, 10, 54, ink)
    tex:rect(16, 0, 4, 54, C.orange)
    tex:rect(17, 0, 2, 54, C.white)
  else
    tex:rect(2, 0, 2, 54, ink)
    tex:rect(32, 0, 2, 54, ink)
    if kind == 1 then tex:rect(14, 0, 3, 54, ink) end
  end
  return tex
end

local function ring(c)
  local m = G.mesh()
  for i = 1, 36 do
    local u, v = i * pi / 18, (i + 0.88) * pi / 18
    local function corner(a, k) return { sin(a) * k, 0, cos(a) * k } end
    local a, b, d, e = corner(u, 1), corner(v, 1), corner(v, 0.93), corner(u, 0.93)
    m:triangle(a, b, d, c)
    m:triangle(a, d, e, c)
  end
  return m
end

local function cube(c, side, top)
  local m = G.mesh()
  m:box(0, 0.5, 0, 1, 1, 1, c, side, top)
  return m
end

function Scenery.new()
  local m = {

    tex = {},
    shadow = G.mesh(),
    footprint = G.mesh(),
    water = G.mesh(),
    skyline = G.mesh(),
    roof = G.mesh(),
    tower = G.mesh(),
  }
  m.ground, m.asphalt = road()
  for i = 1, 4 do
    m.tex[i] = facade(i)
  end
  m.jet = G.mesh()
  m.jet:box(0, 0, 0, 1.62, 1.34, 4.9, ink, C.dark_gray, concrete)
  m.jet:box(0, 0.65, 0.92, 1.24, 0.7, 2, C.orange, C.red, C.yellow)
  m.jet:box(0, 0, 2.5, 1.31, 0.36, 0.25, C.red)
  for _, s in ipairs({ -1, 1 }) do
    m.jet:triangle({ 0, 0, 2 }, { 0, 0, -1.9 }, { s * 4.5, 0, -2.55 }, concrete)
    m.jet:box(s * 2, 0, -1, 1, 0.85, 2.2, C.orange, ink, C.gray)
    m.jet:box(s * 2, 0, -2.5, 0.64, 0.56, 1, C.red, C.orange, C.yellow)
  end
  m.block = cube(C.rgb(255, 239, 224), C.rgb(153, 167, 203), C.white)
  m.rubble = cube(C.dark_gray, ink, concrete)
  m.fire = cube(C.orange, C.red, sun)
  m.arc = cube(C.cyan, C.cyan, C.white)
  m.danger, m.shield, m.flare = ring(C.red), ring(C.cyan), ring(C.white)
  for i = 1, 20 do
    local a, b = i * pi / 10, (i + 1) * pi / 10
    m.footprint:triangle(
      { 0, 0, 0 },
      { sin(a) * 0.55, 0, cos(a) * 0.55 },
      { sin(b) * 0.55, 0, cos(b) * 0.55 },
      C.rgb(24, 33, 48)
    )
  end
  quad(m.shadow, 0, 0, 0, 1, 1, C.rgb(24, 33, 48))
  quad(m.water, 0, 0, -0.24, 600, 600, C.rgb(59, 100, 119))
  for i = 1, 96 do
    local a = i * pi / 48
    local dist = 88 + i * 71 % 36
    local h = 9 + (i * 31) % 26
    m.skyline:box(sin(a) * dist, h / 2, cos(a) * dist, 6 + i % 8, h, 8, concrete, ink, C.gray)
  end
  m.roof:box(0, 0, 0, 1.04, 0.42, 1.04, ink, ink, concrete)
  m.roof:box(-0.12, 0.48, 0, 0.55, 0.9, 0.7, concrete, ink, C.gray)
  m.roof:box(0.33, 1.08, 0.28, 0.026, 2, 0.026, ink)
  m.roof:box(0.33, 2.1, 0.28, 0.05, 0.22, 0.05, C.red)
  m.tower:box(0, 0, 0, 8.7, 0.6, 8.7, ink, ink, coral)
  m.tower:box(0, 2, 0, 2.3, 4, 2.3, C.yellow, coral, sun)
  for _, s in ipairs({ -1, 1 }) do
    m.tower:box(3 * s, 2, 0, 1.4, 5, 2, ink, concrete, C.red)
    m.tower:box(3 * s, 4.65, 0, 1.5, 0.35, 2.1, sun)
  end
  return m
end

-- 天空与太阳绕相机转动。远岸楼群则始终处在世界坐标里。
function Scenery.sky(dst, cam, yaw, eye, g)
  local sky = skies[g.stage]
  cam:fog(sky.haze, 18, 110)
  local w = dst.width
  dst:clear(ink)
  local _, horizon = cam:project(eye.x + sin(yaw) * 90, eye.y, eye.z + cos(yaw) * 90)
  horizon = math.floor(horizon)
  for y = 0, math.max(0, horizon + 12), 2 do
    local t = (y - horizon + 102) / 100
    dst:rect(0, y, w, 2, C.mix(sky.top, sky.bottom, t), 1)
  end
  local sunX = math.floor(w * 0.72 + math.sin(0.24 - yaw) * 124)
  if g.stage % 3 == 1 then
    dst:glow(sunX, horizon - 32, 72, C.orange, 0.69)
    dst:disc(sunX, horizon - 32, 31, sun)
    for i = 1, 6 do
      dst:rect(sunX - 31, horizon - 29 + i * 4, 62, 1 + i // 3, coral)
    end
  elseif g.stage % 3 == 2 then
    dst:glow(sunX, horizon - 41, 66, C.magenta, 0.5)
    dst:disc(sunX, horizon - 41, 16, C.white)
    for i = 1, 56 do
      dst:plot((i * 97 + math.floor(math.sin(yaw) * 74)) % w, i * 23 % 69, C.white, 0.5)
    end
  end
  for i = 1, 30 do
    local x = math.floor((i * 157 - sin(yaw) * 67) % (w + 77)) - 64
    local y = horizon - (i * 43 % 87)
    dst:rect(x, y, 13 + i % 6 * 9, i % 3 + 1, i % 3 == 0 and sun or ink, 0.16)
  end
end

local function building(m, cam, dst, g, b, eye)
  if g.mode == "title" and b.z < -20 and math.abs(b.x) < 24 then return end
  local w, h = b.w, b.h
  local target = b.kind ~= "block"
  if b.hp == 0 then
    if b.fall == 0 then
      cam:draw(dst, m.rubble, b.x, 0.01, b.z, { sx = w, sy = 0.58, sz = w })
      cam:draw(dst, m.rubble, b.x + 1, 0.51, b.z, { sx = w * 0.61, sy = 0.9, sz = w * 0.47, yaw = 0.25 })
      return
    end
    h = h * b.fall
  end
  -- 仅剖开穿过镜头到角色连线的建筑，玩家面前的楼仍可挡住后方目标。
  local r = w * 0.5 + 0.75
  local cut =
    phos.collision.segment_box(eye.x, eye.z, g.x - eye.x, g.z - eye.z, b.x - r, b.z - r, 2 * r, 2 * r)
  if cut then h = math.min(h, 1.45) end
  cam:draw(dst, m.shadow, b.x - h * 0.17, 0.018, b.z - h * 0.1, { sx = w + h * 0.34, sz = w + h * 0.2 })
  local flash = b.flash and b.flash > 0.045
  cam:draw(
    dst,
    flash and m.fire or m.block,
    b.x,
    0,
    b.z,
    { sx = w, sy = h, sz = w, texture = not flash and m.tex[b.skin] or nil }
  )
  if cut then return end
  if target then
    cam:draw(dst, m.tower, b.x, h, b.z, { yaw = g.time * 0.53 })
    cam:draw(dst, b.shield and m.shield or m.flare, b.x, h + 3, b.z, { sx = 5, sz = 5, yaw = g.time })
    if b.shield then
      for y = 1, 16, 3 do
        cam:draw(dst, m.shield, b.x, y, b.z, { sx = 6.2, sz = 6.2, yaw = g.time + y })
      end
    end
  else
    cam:draw(dst, m.roof, b.x, h, b.z, { sx = w, sz = w })
  end
end

function Scenery.city(m, cam, dst, g, eye)
  cam:draw(dst, m.footprint, g.x, 0.03, g.z, { sx = 5.8, sz = 5.2, yaw = g.yaw })
  for _, b in ipairs(g.buildings) do
    building(m, cam, dst, g, b, eye)
  end
  cam:draw(dst, m.ground, 0, 0, 0, { texture = m.asphalt })
  cam:draw(dst, m.skyline, 0, 0, 0)
  cam:draw(dst, m.water, 0, 0, 0)
end

function Scenery.effects(m, cam, dst, g, ray)
  for i, p in ipairs(g.chunks) do
    cam:draw(
      dst,
      i % 3 == 0 and m.fire or m.rubble,
      p.x,
      p.y,
      p.z,
      { sx = p.size, sy = p.size, sz = p.size, roll = g.time * 5, yaw = i + g.time * 4 }
    )
  end
  if g.jet then
    local j = g.jet
    cam:draw(dst, m.jet, j.x, j.y, j.z, { yaw = j.yaw, pitch = 0.42, roll = 0.22 * sin(j.t * 5) })
  end
  for _, s in ipairs(g.strikes) do
    local radius = Game.radius
    if s.fired then
      local v = 1 + s.t * 2
      cam:draw(dst, m.fire, s.x, 0, s.z, { sx = v * 4, sy = v * 33, sz = v * 4 })
      radius = radius * (2 - v)
    else
      local height = s.t * s.t * 24
      cam:draw(dst, m.fire, s.x, height, s.z, { sx = 0.68, sy = 3, sz = 0.68 })
      local inner = radius * s.t / 1.55
      cam:draw(dst, m.flare, s.x, 0.12, s.z, { sx = inner, sz = inner })
    end
    cam:draw(dst, m.danger, s.x, 0.11, s.z, { sx = radius, sz = radius, yaw = g.time })
  end
  if g.beam then
    local b = g.beam
    -- 主束沿街道穿透，击落截击机时另拉一条向上的分叉。
    if b.arc then
      local dx, dy, dz = b.arc.x - b.x, b.arc.y - 6, b.arc.z - b.z
      local flat = math.sqrt(dx * dx + dz * dz)
      local length = math.sqrt(flat * flat + dy * dy)
      cam:draw(
        dst,
        m.arc,
        b.x + dx / 2,
        6 + dy / 2,
        b.z + dz / 2,
        { yaw = math.atan(dx, dz), pitch = -math.atan(dy, flat), sx = 0.55, sy = 0.55, sz = length }
      )
    end
    local d = Game.range / 2
    cam:draw(
      dst,
      ray,
      b.x + sin(b.yaw) * d,
      5.8,
      b.z + cos(b.yaw) * d,
      { yaw = b.yaw, sx = b.life * (g.tier >= 1 and 7 or 4), sy = b.life * 4, sz = d * 2 }
    )
    cam:draw(dst, m.flare, b.x, 6.1, b.z, { sx = 4, sz = 4 })
  end
  if g.swing > 0 then
    local k = (1 - g.swing / g.form.period) * 7 + 0.15
    cam:draw(
      dst,
      m.shield,
      g.x,
      1.65,
      g.z,
      { sx = k, sz = k, yaw = g.yaw, roll = g.chain == 3 and 0 or 0.23 }
    )
  end
end
-- 屏幕空间发光先读世界深度，避免远处碎片透过近景楼体。
function Scenery.atmosphere(cam, dst, g)
  local function glow(x, y, z, r, ink)
    local u, v, d, on = cam:project(x, y, z)
    if not on then return end
    u, v = math.floor(u), math.floor(v)
    if d <= dst:depth(u, v) + 1.3 then dst:glow(u, v, math.min(28, math.ceil(r / d)), ink, 0.67) end
  end
  for i, p in ipairs(g.chunks) do
    if i % 3 == 0 then glow(p.x, p.y + 0.4, p.z, 260, C.orange) end
  end
  if g.jet then glow(g.jet.x, g.jet.y, g.jet.z, 390, C.red) end
  for _, s in ipairs(g.strikes) do
    if s.t > 0 then glow(s.x, s.t * s.t * 24, s.z, 240, C.orange) end
  end
  if g.stage % 3 == 0 then
    for i = 1, 72 do
      local x = math.floor((i * 131 - g.time * 80) % dst.width)
      local y = math.floor((i * 197 + g.time * 375) % dst.height)
      dst:line(x, y, x - 2, y + 8, C.gray, 0.29)
    end
  end
end
return Scenery
