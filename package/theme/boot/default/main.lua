-- 上电、行同步、显像管点亮。预绘制图像只在开机时生成一次。
duration = 3.8
local t = 0
local ticks = 9
-- 声音设计：与画面三个阶段同步
--   合闸（电源接通的低频重击 + 触点噪声）
--   → 高压起振（细而高的"咝——"，带慢起振）
--   → 亮线展开（放电 zap）
--   → 自检逐行（每行一声轻微 tick，与打字节奏同一拍）
--   → 稳定锁定（低音 + 余音）
local fired = {}
local last_check_row = 0

local function once(key, fn)
  if fired[key] then return end
  fired[key] = true
  fn()
end

function update(dt)
  t = t + dt

  -- 合闸：低频重击 + 一声触点噪声
  if t >= 0 then
    once("power", function()
      phos.audio.beep(70, 0.30, { wave = "triangle", sweep = 40, volume = 0.30, release = 0.20 })
      phos.audio.beep(1600, 0.03, { wave = "noise", volume = 0.12, release = 0.02 })
    end)
  end

  -- 高压起振：细而高的长音，慢起振（显像管特有的"咝——"）
  if t >= 0.08 then
    once(
      "hv",
      function()
        phos.audio.beep(
          1800,
          1.0,
          { wave = "sine", sweep = 2140, volume = 0.015, attack = 0.30, release = 0.40 }
        )
      end
    )
  end

  -- 亮线展开：放电 zap
  if t >= 0.70 then
    once(
      "zap",
      function() phos.audio.beep(430, 0.12, { wave = "triangle", sweep = 150, volume = 0.16, release = 0.08 }) end
    )
  end

  -- 自检逐行：每行一声 tick（与画面 0.28s 一行的节奏同一拍）
  if t >= 0.70 then
    local row = math.floor((t - 0.70) / 0.28) + 1
    if row > last_check_row and row <= ticks then
      last_check_row = row
      phos.audio.beep(310 + row * 17, 0.045, { wave = "triangle", volume = 0.09, release = 0.04 })
    end
  end

  -- 稳定锁定：低音落下 + 高频余音
  if t >= 2.90 then
    once("lock", function()
      phos.audio.note("E3", { wave = "triangle", dur = 0.18, volume = 0.16 })
      phos.audio.note("B3", { wave = "sine", dur = 0.55, volume = 0.09, release = 0.45 })
    end)
  end
end

local C = phos.color
local logo = {
  "####. #...# .###. .#### ####. #...# .###. ####.",
  "#...# #...# #...# #.... #...# #...# #...# #...#",
  "#...# #...# #...# #.... #...# #...# #...# #...#",
  "####. ##### #...# .###. ####. ##### #...# ####.",
  "#.... #...# #...# ....# #.... #...# #...# #.#..",
  "#.... #...# #...# ....# #.... #...# #...# #..#.",
  "#.... #...# .###. ####. #.... #...# .###. #...#",
}

local d, image, label
local function landscape()
  local sky, earth = C.background, C.text
  local horizon = C.mix(sky, C.warning, 0.48)
  for y = 0, 359 do
    image:rect(0, y, 640, 1, C.mix(sky, horizon, 0.7 * (y / 360) ^ 3))
  end
  local rand = phos.sys.random
  for i = 1, 245 do
    image:plot(rand(8, 631), rand(8, 260), earth, rand(1, 5) / 10)
  end
  image:glow(320, 210, 159, C.warning, 0.14)
  for i = 1, 4 do
    local ridge = C.mix(horizon, sky, 0.26 * i - 0.05)
    local h = 0
    for x = 0, 639 do
      h = 0.97 * h + rand(-2, 2)
      local y = math.floor(237 + i * 21 + h + math.sin(0.018 * x + i * 9) * 14 - ((x - 320) / 69) ^ 2)
      image:rect(x, y, 1, 360 - y, ridge)
    end
  end
  for _, x in ipairs({ 63, 551 }) do
    local y = x == 63 and 201 or 179
    local col = C.mix(sky, earth, 0.11)
    image:line(x, y, x - 11, 351, col)
    image:line(x, y, x + 11, 351, col)
    for j = 1, 9 do
      local v = y + j * 14
      image:line(x - j, v, x + j, v + 14, col)
      image:line(x + j, v, x - j, v + 14, col)
    end
    for j = 1, 3 do
      local v = y + j * 13
      image:rect(x - 16, v, 33, 2, col)
      for u = -120, 120 do
        image:plot(x + u, math.floor(v + math.abs(u) * 0.56 - u * u * 0.003), col)
      end
    end
    image:glow(x, y, 8, C.danger, 0.7)
    image:rect(x - 1, y, 3, 2, C.danger)
  end
  for j, row in ipairs(logo) do
    for i = 1, #row do
      if row:sub(i, i) == "#" then
        local x, y = 132 + (i - 1) * 8, 133 + (j - 1) * 8
        image:rect(x, y + 3, 8, 8, C.warning, 0.43)
        image:rect(x, y, 8, 8, C.mix(earth, C.warning, j / 13))
        image:rect(x, y + 7, 8, 1, sky, 0.22)
      end
    end
  end
  for _, x in ipairs({ 19, 620 }) do
    for _, y in ipairs({ 17, 342 }) do
      image:line(x, y, x + (x < 320 and 13 or -13), y, C.muted)
      image:line(x, y, x, y + (y < 180 and 13 or -13), C.muted)
    end
  end
end

function init()
  phos.layer.create("signal")
  d = phos.gfx.canvas(640, 360)
  image = phos.gfx.canvas(640, 360)
  label = phos.ui.region(0, 0, 80, 45, { layer = "signal" })
  landscape()
end

function draw()
  local floor = math.floor
  local open = math.max(0, math.min(1, (t - 0.7) / 0.63))
  local h = 1 + floor(179 * (1 - (1 - open) ^ 3))
  local w = math.max(1, math.min(320, floor(620 * t)))
  d:clear(C.background)
  d:blit(image, 0, 180 - h, { y = 180 - h, w = 640, h = h * 2 })
  if open < 1 then
    if open == 0 then d:rect(0, 179, 640, 2, C.background) end
    d:rect(320 - w, 179, 2 * w, 2, C.text, 1 - open)
    for i = 1, 6 do
      local a = (1 - open) * (0.3 - i * 0.04)
      d:rect(320 - w, 179 - i, 2 * w, 1, C.cyan, a)
      d:rect(320 - w, 180 + i, 2 * w, 1, C.cyan, a)
    end
    d:glow(320, 180, 34, C.warning, 1 - open)
  else
    local stage = math.min(ticks, 1 + floor((t - 0.7) / 0.28))
    for i = 1, ticks do
      d:rect(195 + i * 23, 227, 20, 3, i <= stage and C.warning or C.surface)
    end
    local en = phos.sys.language() == "en"
    local message = stage < ticks and (en and "SIGNAL SYNC" or "正在校准信号")
      or (en and "SYSTEM READY" or "系统就绪")
    label:print(40 - phos.text.width(message) // 2, 26, message, C.text)
    label:print(4, 3, "P-01  /  CRT", C.muted)
    local version = "V " .. phos.sys.version()
    label:print(76 - #version, 3, version, C.muted)
    local y = floor((t - 1.33) * 175)
    if y < 360 then d:rect(0, y, 640, 2, C.text, 0.25) end
  end
  d:present("signal")
end
