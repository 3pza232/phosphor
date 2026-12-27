-- CIRCUIT：电路板通电
-- 一批正交走线（带拐角）从左侧起逐段点亮，"电流"亮点沿线流到末端；焊盘闪一下，
-- 全板通电后中央打出产品名。
local t = 0
local W, H = 80, 45
do
  local _, _, pw, ph_ = phos.screen.playfield()
  if pw and pw > 8 then
    W, H = pw, ph_
  end
end
local LOGO = phos.sys.product()
local TXT = { zh = { title = "通电自检" }, en = { title = "POWER RAIL" } }
local L = phos.lang.dict(TXT)

-- 生成 6 条正交走线：一串电平/垂直段的坐标，最后一段朝右
local wires = {}
do
  local rnd = phos.sys.random
  for w = 1, 6 do
    local x, y = 3 + rnd(0, 6), 4 + (w - 1) * 7 + rnd(0, 3)
    local pts = { { x, y } }
    for _ = 1, 4 do
      x = math.min(W - 4, x + 8 + rnd(0, 10))
      table.insert(pts, { x, y })
      y = math.min(H - 3, math.max(3, y + (rnd(0, 1) == 0 and -3 or 3)))
      table.insert(pts, { x, y })
    end
    wires[w] = pts
  end
end

local function seg_len(wire)
  local n = 0
  for i = 2, #wire do
    n = n + math.abs(wire[i][1] - wire[i - 1][1]) + math.abs(wire[i][2] - wire[i - 1][2])
  end
  return n
end
local LENS = {}
for i, w in ipairs(wires) do
  LENS[i] = seg_len(w)
end

function update(dt) t = t + dt end

-- 按走线累计长度裁切亮段。跨拐点时，拖尾留在上一段。
local function trace(d, wire, start, stop, color, alpha)
  local offset = 0
  for j = 2, #wire do
    local a, b = wire[j - 1], wire[j]
    local dx, dy = b[1] - a[1], b[2] - a[2]
    local len = math.abs(dx) + math.abs(dy)
    local lo, hi = math.max(0, start - offset), math.min(len, stop - offset)
    if len > 0 and hi >= lo then
      local function at(u)
        return math.floor(8 * (a[1] + dx * u / len) + 4), math.floor(8 * (a[2] + dy * u / len) + 4)
      end
      local x, y = at(lo)
      local u, v = at(hi)
      d:line(x, y, u, v, color, alpha)
      if lo == 0 then d:disc(x, y, 2, color, alpha) end
      if offset + len >= stop then return u, v end
    end
    offset = offset + len
  end
end

local film
function init()
  phos.layer.create("film")
  film = phos.gfx.canvas(640, 360)
end

function draw()
  film:clear()
  local S, C = phos.screen, phos.color
  S.clear()
  local pad = C.mix(C.background, C.accent, 0.12)
  for y = 5, H - 4, 5 do
    for x = 4, W - 4, 6 do
      S.back(x, y, pad)
    end
  end
  S.back_rect(3, 1, 74, 1, C.surface)
  S.print(3, 1, L.title, C.muted)

  for i, wire in ipairs(wires) do
    local total = LENS[i]
    local prog = t * (total / 2.4) - i * 2 -- 各线略有先后
    trace(film, wire, 0, total, C.muted, 0.32)
    if prog > 0 then
      trace(film, wire, 0, math.min(prog, total), C.green, 0.78)
      local head = prog % total
      local x, y = trace(film, wire, head - 5, head, C.warning, 1)
      if x then
        film:glow(x, y, 15, C.warning, 0.5)
        film:disc(x, y, 2, C.text)
      end
    end
  end

  if t > 3.0 then
    local lit = math.floor((t - 3.0) * 12)
    local lx = W // 2 - #LOGO // 2
    for k = 1, math.min(lit, #LOGO) do
      S.put(lx + k - 1, H - 4, LOGO:sub(k, k), C.white)
    end
  end

  film:present("film")
end

duration = 5.0 -- 本动画自报时长（秒）
