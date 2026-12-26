-- 远景使用整格底色，轮廓、枝叶和火星落在半格上。
local L = {}
local floor, sin, cos = math.floor, math.sin, math.cos
local function tree(S, x, y, scale, c, leaf, side)
  for j = 0, scale do
    local u = x + side * floor(j * 0.27 + sin(j * 0.29) * 2)
    S.plot(u, y - j, c)
    S.plot(u + 1, y - j, c)
    if j % 5 == 4 then
      local dir = j % 2 == 0 and 1 or -1
      for k = 1, 8 do
        local v = y - j - k // 3
        S.plot(u + k * dir, v, c)
        if k >= 3 then
          S.plot(u + k * dir, v - 1, leaf)
          if k % 2 == 1 then
            S.plot(u + k * dir, v - 2, leaf)
          end
        end
      end
    end
  end
end

local function shrine(S, x, y, n, ink, light)
  S.back_rect(x - 1, y - 1, 3, 33 - y, ink)
  for i = 0, n - 1 do
    local h = y + i * 4
    local w = 3 + i
    S.back_rect(x - 2, h + 1, 5, 3, ink)
    for k = -w * 2, w * 2 do
      local v = h * 2 + math.min(3, math.abs(k) // 3)
      if math.abs(k) > w * 2 - 3 then
        v = v - 1
      end
      S.plot(x * 2 + k, v, ink)
      S.plot(x * 2 + k, v + 1, ink)
    end
    for k = -1, 1 do
      S.back_rect(x + k, h + 3, 1, 1, light)
    end
  end
  for j = 1, 5 do
    S.plot(x * 2, y * 2 - j, ink)
  end
end

function L.draw(t, stage, sun)
  local S, C = phos.screen, phos.color
  local zone = 1 + (stage - 1) // 3
  local hue = ({ C.warning, C.accent, C.blue, C.danger })[zone]
  local bg = C.background
  local function tint(n)
    return C.mix(bg, hue, n)
  end
  local moon = tint(0.78)
  local rim = tint(0.38)
  local sx = sun or 57
  for y = 6, 31 do
    local v = y - 14
    S.back_rect(0, y, 80, 1, tint(0.035 + 0.009 * (y - 6)))
    if math.abs(v) <= 6 then
      local w = floor(math.sqrt(43 - v * v))
      S.back_rect(sx - w, y, w * 2 + 1, 1, moon)
      if zone == 3 then
        S.back_rect(sx - w + 3, y, math.max(1, 2 * w - 2), 1, tint(0.10))
      end
    end
  end
  for i = 1, 6 do
    local x = floor((i * 29 + t * (0.45 + i * 0.06)) % 98) - 18
    local y = 8 + (i * 7) % 11
    S.back_rect(x, y, 11 + i, 1, tint(0.135))
    S.back_rect(x + 4, y - 1, 5, 1, tint(0.135))
  end
  for layer = 1, 3 do
    local c = tint(({ 0.31, 0.21, 0.105 })[layer])
    for x = 0, 79 do
      local peak = math.abs(sin(x * 0.116 + layer + stage)) ^ 3
      local y =
        floor(20 + layer * 3 - peak * (8 - layer) + 1.5 * sin(0.49 * x + layer * 2) + 0.5 * cos(x * 1.9))
      S.back_rect(x, y, 1, 32 - y, c)
      if layer == 1 then
        S.plot(x * 2, y * 2 - 1, rim)
      end
    end
  end
  local ink = tint(0.045)
  local lantern = C.mix(hue, C.warning, 0.65)
  local x = 9 + stage % 3 * 3
  if zone == 1 or zone == 4 then
    shrine(S, x, 12, 3, ink, lantern)
    if not sun then
      shrine(S, 69, 18, 2, ink, lantern)
    end
  elseif zone == 2 then
    for i = 0, 2 do
      local u = x + i * 10
      local height = 18 + i * 2
      S.back_rect(u, height, 1, 32 - height, ink)
      for a = 0, 3 do
        local angle = t * 0.35 + a * math.pi / 2
        for j = 0, 10 do
          S.plot(u * 2 + floor(j * cos(angle)), height * 2 + floor(j * sin(angle)), ink)
        end
      end
    end
  else
    for i = 0, 6 do
      S.back_rect(x + i * 2, 14 + i, 1, 18 - i, ink)
      for j = 0, 5 do
        S.plot(2 * x + i * 4 + j, 28 + i * 2 - j, ink)
      end
    end
  end
  tree(S, 1, 61, 34, ink, rim, 1)
  tree(S, 156, 62, 28, ink, rim, -1)
  -- 栈桥栏杆和悬灯
  S.back_rect(0, 29, 80, 1, ink)
  for i = 0, 9 do
    local u = 3 + 8 * i
    S.back_rect(u, 27, 1, 5, ink)
    if i % 3 == 0 then
      S.back_rect(u, 25, 1, 2, lantern)
      S.plot(2 * u, 49, lantern)
    end
  end
  S.back_rect(0, 32, 80, 1, rim)
  for j = 0, 15 do
    S.back_rect(j * 5, 32, 1, 1, ink)
    S.back_rect(j * 5 + 1, 33, 3, 1, tint(0.095))
  end
  for i = 1, 34 do
    local h = 14 + floor((i * 17 - t * (2 + i % 4)) % 48)
    local u = floor((i * 37 + t * 5 + 3 * sin(t + i)) % 160)
    S.plot(u, h, i % 4 == 0 and lantern or rim)
  end
end
return L
