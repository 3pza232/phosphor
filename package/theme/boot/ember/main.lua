-- EMBER：炉膛火焰（跳动的火体 + 火星 + 升腾的烟 + 热浪，产品名从火中浮出）
--
-- 时间线：
--   0.0s~     底部整排火苗跳动（红→橙→黄），火星升腾，烟缕上飘，炉底一圈热辉
--   2.5s~     产品名逐列从火焰上方浮出，名字带热浪微抖
-- 分工：状态只在 update 推进（火星/烟/时间），draw 只按当前状态作画（dt 不进 draw）
local t = 0
local W, H = 80, 45
do
  local _, _, pw, ph_ = phos.screen.playfield()
  if pw and pw > 8 then
    W, H = pw, ph_
  end
end
local LOGO = phos.sys.product()
local TXT = { zh = { title = "点火" }, en = { title = "IGNITION" } }
local L = phos.lang.dict(TXT)

local REVEAL_T = 2.5
local LOGO_ROW = H // 2
local embers, smoke = {}, {}
local spawn_acc = 0

local function rnd(a, b) return phos.sys.random(a, b) end

function update(dt)
  t = t + dt
  spawn_acc = spawn_acc + dt * 40
  while spawn_acc >= 1 do
    spawn_acc = spawn_acc - 1
    embers[#embers + 1] = {
      x = rnd(0, W - 1),
      y = H - 2,
      vy = -(6 + rnd(0, 12)),
      life = 0.7 + rnd(0, 50) / 100,
      age = 0,
    }
    if rnd(0, 99) < 30 then -- 少量烟缕
      smoke[#smoke + 1] = {
        x = rnd(0, W - 1),
        y = H - 4,
        vy = -(2 + rnd(0, 4)),
        life = 1.4 + rnd(0, 80) / 100,
        age = 0,
      }
    end
  end
  for i = #embers, 1, -1 do
    local e = embers[i]
    e.age = e.age + dt
    e.y = e.y + e.vy * dt
    e.vy = e.vy + 6 * dt -- 上飘减速
    if e.age >= e.life or e.y < 1 then table.remove(embers, i) end
  end
  for i = #smoke, 1, -1 do
    local s = smoke[i]
    s.age = s.age + dt
    s.y = s.y + s.vy * dt
    if s.age >= s.life or s.y < 1 then table.remove(smoke, i) end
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
  for y = H - 14, H - 1 do
    local heat = (y - H + 14) / 14
    S.back_rect(0, y, W, 1, C.mix(C.background, C.orange, heat * heat * 0.21))
  end
  S.print(3, 1, L.title, C.muted)
  S.print(math.max(3, W - 13), 1, string.format("TEMP %d C", 800 + math.floor(t * 120) % 400), C.dark_gray)

  for x = 0, W - 1 do
    S.put(x, H - 1, "=", C.red)
  end -- 炉底热辉

  -- 烟缕（暗，先画免得盖住火星）
  for _, s in ipairs(smoke) do
    if 1 - s.age / s.life > 0.2 then
      S.put(math.floor(s.x + math.sin(s.y * 0.5 + t) * 1.5), math.floor(s.y), "^", C.dark_gray)
    end
  end

  -- 三层不同频率的火舌共用时间轴，暂停重绘时保持静止。
  for x = 0, 639, 3 do
    local h = 44
      + 22 * math.sin(0.031 * x + t * 4)
      + 13 * math.cos(0.094 * x - t * 7)
      + 14 * math.sin(0.054 * x + t * 9)
      + 9 * math.sin(0.37 * x + t * 13)
    h = math.floor(math.max(7, h) * 1.65)
    film:rect(x, 360 - h, 3, h, C.red, 0.48)
    local hot = math.floor(h * 0.66)
    film:rect(x, 360 - hot, 3, hot, C.orange, 0.74)
    local core = math.floor(h * 0.32)
    film:rect(x, 360 - core, 3, core, C.yellow)
  end

  -- 产品名逐列浮出（带热浪微抖）
  local lit = math.floor((t - REVEAL_T) * 16)
  if lit > 0 then
    local lx = W // 2 - #LOGO // 2
    for k = 1, math.min(lit, #LOGO) do
      local jx = (k >= lit) and 0 or (math.sin(t * 14 + k) > 0.82 and 1 or 0)
      S.put(lx + k - 1, LOGO_ROW + jx, LOGO:sub(k, k), k >= lit and C.yellow or C.white)
    end
  end
  for _, e in ipairs(embers) do
    local x, y = math.floor(e.x * 8), math.floor(e.y * 8)
    local bright = 1 - e.age / e.life
    film:glow(x, y, 10, C.orange, bright * 0.55)
    film:line(x, y, x + 1, y + 4, C.warning, bright)
  end
  for x = 0, 640, 32 do
    film:glow(x, 352, 48, C.orange, 0.24 + 0.07 * math.sin(t * 6 + x))
  end
  film:present("film")
end

duration = 5 -- 本动画自报时长（秒）：由 App 读取，未声明则用出厂 3.2s
