-- CART LOADER：卡带装载
-- 每完成一个区块就点亮对应触点，读写头与提示音共用 progress。
local t = 0
local BLOCKS = 12

-- 文案跟随机器界面语言（与卡带同一套约定：phos.lang.dict，新增语言加一列）
local L = {
  zh = { loading = "正在装入卡带", block = "区块 %02d / %02d", ready = "卡槽就绪" },
  en = { loading = "LOADING CART", block = "BLOCK %02d / %02d", ready = "SLOT READY" },
}
local text = phos.lang.dict(L)

local started = false
local finished = false
local last_block = 0

local function progress()
  local p = (t - 0.2) / 2.8
  if p < 0 then return 0 end
  if p > 1 then return 1 end
  return p
end

function update(dt)
  t = t + dt

  -- 装载启动：低频上扫，像马达起转
  if not started and t > 0 then
    started = true
    phos.audio.beep(90, 0.35, { wave = "saw", sweep = 260, volume = 0.16, release = 0.12 })
  end

  -- 每点亮一块：一声清脆的读写头咔哒
  local block = math.floor(progress() * BLOCKS)
  if block > last_block then
    last_block = block
    phos.audio.perc("H")
  end

  -- 装载完成：三声上行确认音
  if not finished and progress() >= 1 then
    finished = true
    phos.audio.note("C5", { wave = "square", dur = 0.09, volume = 0.18 })
    phos.audio.note("E5", { wave = "square", dur = 0.09, volume = 0.18 })
    phos.audio.note("G5", { wave = "square", dur = 0.14, volume = 0.20 })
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
  local p = progress()
  local lit = math.floor(p * BLOCKS)
  local case = C.mix(C.background, C.muted, 0.42)
  local edge = C.mix(C.background, C.text, 0.45)
  -- 双层卡壳、压筋、标签和触点。
  film:rect(201, 48, 238, 137, case)
  film:rect(204, 50, 232, 131, C.surface)
  film:rect(203, 48, 234, 2, edge)
  film:rect(215, 185, 210, 23, edge)
  film:rect(217, 185, 206, 21, C.background)
  for _, x in ipairs({ 209, 408 }) do
    for y = 67, 144, 7 do
      film:rect(x, y, 23, 3, case)
      film:rect(x, y, 23, 1, edge)
    end
    film:disc(x + 11, 162, 5, case)
    film:rect(x + 8, 162, 7, 1, C.background)
  end
  film:rect(242, 59, 156, 108, case)
  film:rect(245, 62, 150, 102, C.background)
  for i = 0, 148 do
    local y = math.floor(126 + 8 * math.sin(i * 0.15) + 18 * math.cos(i * 0.044))
    film:line(246 + i, y, 246 + i, 163, C.cyan, 0.32)
    film:plot(246 + i, y, C.cyan)
  end
  film:disc(358, 96, 17, C.warning)
  S.print(32, 9, phos.sys.product(), C.text)
  for i = 0, BLOCKS - 1 do
    local x = 226 + i * 16
    film:rect(x, 186, 12, 18, i < lit and C.warning or case)
    if i == lit then film:glow(x + 6, 195, 15, C.warning, 0.72) end
  end
  local x = 128 + math.floor(384 * p)
  film:rect(128, 252, 384, 5, case)
  film:rect(128, 252, x - 128, 5, C.green)
  film:glow(x, 254, 16, C.green, 0.6)
  S.print(16, 29, p < 1 and text.loading or text.ready, C.text)
  S.print(60, 29, string.format("%3d%%", math.floor(p * 100)), C.warning)
  local label = p < 1 and string.format(text.block, lit + 1, BLOCKS) or "V " .. phos.sys.version()
  S.print(40 - phos.text.width(label) // 2, 35, label, C.muted)
  film:present("film")
end

duration = 4.4
