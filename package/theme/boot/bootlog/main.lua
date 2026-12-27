-- BOOT LOG：开机自检（逐行 POST + 右侧读数 + 进度条 → 全部 OK 后打出产品名）
local t = 0
local LOGO = phos.sys.product()
local TXT = {
  zh = { title = "开机自检", pass = "自检通过" },
  en = { title = "POWER-ON SELF-TEST", pass = "SELF-TEST PASSED" },
}
local L = phos.lang.dict(TXT)

local LINES = {
  "CPU    4 MHz",
  "RAM    64K CHECK",
  "CRT    RASTER 80x45",
  "CART   SLOT BUS",
  "SOUND  AY 3-CH",
  "CLOCK  VSYNC 60Hz",
  "UART   LOOPBACK",
  "BIOS   PHOSPHOR v" .. phos.sys.version(),
}

local NAME_W = 26
local X, ROW0 = 6, 10
local STEP, DELAY = 0.30, 0.40
local shown, next_at, ready = 0, DELAY, false

local function rnd(a, b) return phos.sys.random(a, b) end

local function pad(name)
  local n = NAME_W - phos.text.width(name)
  if n < 1 then n = 1 end
  return name .. string.rep(".", n)
end

-- 每行右侧一个读数（十六进制），让自检看起来真的在量东西
local vals = {}
for i = 1, #LINES do
  vals[i] = string.format("%04X", rnd(1, 65535))
end

function update(dt)
  t = t + dt
  if shown < #LINES and t >= next_at then
    shown = shown + 1
    next_at = next_at + STEP
    phos.audio.beep(680, 0.025, { wave = "square", volume = 0.09 })
  end
  if not ready and shown >= #LINES and t >= next_at + 0.35 then
    ready = true
    phos.audio.note("C5", { wave = "sine", dur = 0.45, sweep = 1180, volume = 0.12 })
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
  S.print(X, 4, L.title, C.text)
  S.print(62, 4, string.format("POST %02d/%02d", shown, #LINES), C.cyan)
  film:rect(48, 54, 544, 2, C.muted, 0.6)
  for i, name in ipairs(LINES) do
    local row = ROW0 + (i - 1) * 3
    local y = row * 8 + 4
    local active = i <= shown
    local current = i == shown and not ready
    S.back_rect(X, row - 1, 68, 3, C.mix(C.background, C.cyan, current and 0.15 or i % 2 * 0.045))
    S.print(X + 1, row, string.format("%02d", i), C.muted)
    S.print(X + 6, row, pad(name), active and C.text or C.muted)
    if active then S.print(39, row, vals[i], C.cyan) end
    S.print(69, row, active and "OK" or "--", active and C.green or C.muted)
    local level = active and 5 + (i * 13) % 16 or 0
    for j = 1, 20 do
      film:rect(390 + j * 7, y - 3, 5, 6, j <= level and C.green or C.muted, j <= level and 0.85 or 0.22)
    end
    if current then
      film:glow(43, y, 13, C.warning, 0.45)
      film:disc(43, y, 3, C.warning)
    end
  end
  film:rect(48, 282, 544, 3, C.muted, 0.3)
  film:rect(48, 282, math.floor(544 * math.min(1, math.max(0, (t - DELAY) / (#LINES * STEP)))), 3, C.green)
  S.print(X, 38, LOGO, C.text)
  if ready then S.print(74 - phos.text.width(L.pass), 38, L.pass, C.green) end
  film:present("film")
end

duration = 4.6
