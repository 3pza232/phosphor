-- 全球链路。经纬网和陆地共用正交投影，卫星在背面时被球体遮挡。
duration = 5.6
local S, C = phos.screen, phos.color
local t, film = 0
local cx, cy, radius = 320, 165, 114
local cos, sin, floor = math.cos, math.sin, math.floor
local land = {}
local title = phos.lang.pick({ zh = "全球链路", en = "UPLINK" })

function init()
  phos.layer.create("orbit")
  film = phos.gfx.canvas(640, 360)
  for lat = -1.44, 1.45, 0.045 do
    for lon = 0, 2 * math.pi, 0.045 / cos(lat) do
      -- 低频轮廓叠加海岸碎片，固定在球面坐标上。
      local h = cos(lon * 3 + lat * 4)
        + sin(5 * lon - 3 * lat)
        + 0.5 * cos(9 * lat + lon)
        + 0.3 * sin(13 * lon + 11 * lat)
        + 0.2 * cos(27 * lat - 17 * lon)
      if h > 0.35 then land[#land + 1] = { lon = lon, y = sin(lat), r = cos(lat), high = h > 1.45 } end
    end
  end
end

function update(dt) t = t + dt end

local function orbit(angle)
  local x = 234 * cos(angle)
  return floor(cx + x), floor(cy + 47 * sin(angle) - 0.26 * x)
end

local function satellite(a)
  local x, y = orbit(a)
  film:glow(x, y, 23, C.warning, 0.58)
  film:rect(x - 12, y - 3, 25, 7, C.background)
  film:rect(x - 11, y - 2, 7, 5, C.warning)
  film:rect(x + 5, y - 2, 7, 5, C.warning)
  film:rect(x - 2, y - 4, 5, 9, C.text)
end

function draw()
  S.clear()
  film:clear()
  local a = t * 1.24
  local spin = 0.55 * t
  for i = 1, 155 do
    film:plot((i * 137) % 640, (i * i * 23) % 353, C.muted, 0.45 + 0.32 * sin(t + i))
  end
  film:glow(cx, cy, 163, C.cyan, 0.48)
  for i = 180, 359 do
    local x, y = orbit(i * math.pi / 180)
    film:plot(x, y, C.muted)
  end
  if sin(a) < 0 then satellite(a) end
  film:disc(cx, cy, radius + 1, C.cyan)
  film:disc(cx, cy, radius, C.background)
  for j = -radius, radius do
    local r = floor(math.sqrt(radius * radius - j * j))
    film:line(cx - r, cy + j, cx + r, cy + j, C.cyan, 0.035 + 0.12 * (1 - j / radius))
    if j % 19 == 0 then film:line(cx - r, cy + j, cx + r, cy + j, C.cyan, 0.44) end
    for k = 0, 8 do
      film:plot(cx + floor(r * sin(spin + k * math.pi / 9)), cy + j, C.cyan, 0.5)
    end
  end
  for _, p in ipairs(land) do
    local lon = p.lon + spin
    local z = cos(lon)
    if z > 0 then
      local x, y = floor(cx + radius * p.r * sin(lon)), floor(cy + radius * p.y)
      film:rect(x - 1, y - 1, 3, 3, p.high and C.text or C.green, 0.36 + 0.62 * z)
    end
  end
  for i = 0, 180 do
    local x, y = orbit(i * math.pi / 180)
    film:plot(x, y, C.text, 0.9)
  end
  if sin(a) >= 0 then satellite(a) end
  S.print(4, 3, title, C.text)
  S.print(65, 3, string.format("LAT %+03d", floor(sin(a) * 60)), C.cyan)
  local label = t < 3 and "P-01  /  RX" or phos.sys.product()
  S.print(40 - #label // 2, 39, label, C.text)
  film:rect(228, 328, 184, 2, C.muted, 0.35)
  film:rect(228, 328, floor(184 * math.min(1, t / 3)), 2, C.warning)
  film:present("orbit")
end
