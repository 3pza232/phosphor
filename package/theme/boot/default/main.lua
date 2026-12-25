-- P-1：显像管展开、逐行点亮标志、自检完成。
local t = 0
local H = 45
local W = 80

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

-- 自检行文案：跟随机器界面语言。启动动画与卡带用**同一套约定**（phos.lang.dict），
-- 新增语言只需加一列，不要在脚本里写死某一种语言
local L = {
  zh = {
    "显像管预热 .......... 通过",
    "内存自检 ............ 通过",
    "显示层 ............. 通过",
    "外壳层 ............. 通过",
    "显像管色板 .......... 通过",
    "等待插入卡带 _",
  },
  en = {
    "TUBE WARMUP ......... OK",
    "MEMORY CHECK ........ OK",
    "DISPLAY LAYER ....... OK",
    "SHELL LAYER ......... OK",
    "TUBE PALETTE ........ OK",
    "WAITING FOR CART _",
  },
}
local text = phos.lang.dict(L)

local checks = {
  phos.sys.product() .. " v" .. phos.sys.version(),  -- 版本来自主机 API，不硬编码
  "",
  text[1],
  text[2],
  text[3],
  text[4],
  text[5],
  "",
  text[6],
}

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
    once("hv", function()
      phos.audio.beep(1800, 1.0, { wave = "sine", sweep = 2140, volume = 0.015,
                                   attack = 0.30, release = 0.40 })
    end)
  end

  -- 亮线展开：放电 zap
  if t >= 0.70 then
    once("zap", function()
      phos.audio.beep(430, 0.12, { wave = "triangle", sweep = 150, volume = 0.16, release = 0.08 })
    end)
  end

  -- 自检逐行：每行一声 tick（与画面 0.28s 一行的节奏同一拍）
  if t >= 0.70 then
    local row = math.floor((t - 0.70) / 0.28) + 1
    if row > last_check_row and row <= #checks then
      last_check_row = row
      phos.audio.beep(310 + row*17, .045, {wave="triangle", volume=.09, release=.04})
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

local S, C = phos.screen, phos.color
local bg, muted = C.rgb(10,17,14), C.rgb(36,53,41)
local mint, ice = C.rgb(235,179,92), C.rgb(203,222,186)
local logo = {
  "####. #...# .###. .#### ####. #...# .###. ####.",
  "#...# #...# #...# #.... #...# #...# #...# #...#",
  "#...# #...# #...# #.... #...# #...# #...# #...#",
  "####. ##### #...# .###. ####. ##### #...# ####.",
  "#.... #...# #...# ....# #.... #...# #...# #.#..",
  "#.... #...# #...# ....# #.... #...# #...# #..#.",
  "#.... #...# .###. ####. #.... #...# .###. #...#",
}

function draw()
  S.fill(0,0,W,H," ",bg,bg)
  local extent = math.min(22, math.floor(t * 32))
  for y = 22-extent,22+extent do
    local d = math.abs(22-y)
    if d == extent and extent < 22 then
      S.fill(0,y,W,1," ",mint,mint)
    elseif y % 3 == 1 then
      for x = 3,76,4 do S.put(x,y,".",muted) end
    end
  end

  for row,line in ipairs(logo) do
    local y = 11 + row
    if math.abs(y-22) < extent then
      local c = C.rgb(207-row*9,226-row*7,188-row*8)
      for i=1,#line do
        if line:sub(i,i) == "#" then
          local x = i + 15
          S.put(x+1,y+1," ",muted,muted)
          S.put(x,y," ",c,c)
        end
      end
    end
  end

  if t < 0.7 then return end
  local step = math.min(#checks,math.floor((t-0.7)/0.28)+1)
  local progress = math.min(46,math.floor((t-0.7)*18))
  S.fill(17,24,46,1," ",muted,muted)
  S.fill(17,24,progress,1," ",mint,mint)
  for i=1,step do
    S.print(17,26+i,checks[i],i == step and ice or C.rgb(125,152,121),bg)
  end
  local version = "P-1   /   SYSTEM " .. phos.sys.version()
  S.print(40-math.floor(#version/2),38,version,mint,bg)
end

duration = 3.8   -- 本动画自报时长（秒）：由 App 读取，未声明则用出厂 3.2s