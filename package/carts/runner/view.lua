local Game = require("game")
local Panel = require("panel")
local View = {}
local pause
local scene
local ground = 240

function View.init()
  phos.layer.create("wastes")
  scene = phos.gfx.canvas(640, 360)
  phos.layer.create("overlay", { z = 30 })
  pause = phos.ui.region(13, 16, 35, 11, { layer = "overlay" })
end

local Text = {
  zh = {
    ready = "准备…",
    trick = "急坠 / 蹲滑连击",
    again = "按 %s 重来",
    day = "白天",
    night = "夜里",
  },
  en = {
    ready = "READY…",
    trick = "DIVE / SLIDE",
    again = "press %s to try again",
    day = "day",
    night = "night",
  },
}
-- 取当前语言那一列：查表规则在引擎里（`phos.lang.dict`，缺 en 回落中文）
local function L() return phos.lang.dict(Text) end

local function landscape(d, C, g, w)
  local sun = g.night and C.cyan or C.yellow
  local horizon = g.night and C.blue or C.orange
  local scroll = math.floor(g.distance * 8)
  for y = 26, ground - 1, 3 do
    d:rect(0, y, w, 3, horizon, (y / ground) ^ 2 * 0.58)
  end
  for i = 1, 57 do
    d:plot((i * 83 - scroll // 24) % w, 28 + i * 37 % 119, C.white, 0.45)
  end
  local cx = w * 3 // 4
  d:glow(cx, 110, 76, horizon, 0.45)
  d:disc(cx, 110, 32, sun)
  for y = 109, 134, 6 do
    local h = (y - 105) // 10 + 1
    local half = math.floor(math.sqrt(32 ^ 2 - (y + h - 110) ^ 2))
    d:rect(cx - half, y, half * 2, h, horizon, 0.8)
  end
  for i = 1, 2 do
    local shade = C.mix(C.black, horizon, 0.34 - i * 0.14)
    for x = 0, w - 1, 2 do
      local a = x + scroll // (11 - i * 4)
      local y = math.floor(141 + i * 32 + 19 * math.sin(a * 0.022 + i) + 8 * math.sin(a * 0.085))
      d:rect(x, y, 2, ground - y, shade)
    end
  end
  for i = 1, 5 do
    local x = ((i * 139 - scroll // 2) % (w + 30)) - 18
    local top = ground - 75 + i % 3 * 12
    d:rect(x, top, 3, ground - top, C.black)
    d:rect(x - 4, top + 6, 11, 2, C.black)
    d:rect(x, top - 2, 2, 2, C.red)
    for k = 0, 128, 4 do
      if x + k < w then d:plot(x + k, top + 8 + math.floor(math.sin(k * 0.022) * 17), C.black, 0.6) end
    end
  end
  d:rect(0, ground, w, 2, horizon)
  d:rect(0, ground + 3, w, 7, horizon, 0.35)
  for i = 0, 95 do
    local x = (i * 87 - scroll) % w
    d:rect(x, ground + 4 + i * 19 % 99, math.min(w - x, 1 + i % 9), 2, horizon, 0.45 - i % 4 * 0.1)
  end
end

local function actors(d, C, g)
  local run = g.runner
  local x, y = Game.RUNNER_X * 8, ground - math.floor(run.lift * 8)
  d:rect(x - 4, ground - 1, 32, 2, C.black)
  local h = run.ducking and 8 or 16
  d:glow(x + 10, y - h, 23, C.cyan, 0.34)
  d:rect(x, y - h + 2, 21, h - 5, C.white)
  d:rect(x + 10, y - h, 14, 6, C.cyan)
  d:rect(x + 14, y - h + 1, 9, 3, C.black)
  d:rect(x + 19, y - h + 1, 3, 2, C.yellow)
  d:rect(x - 5, y - h + 3, 9, 3, C.orange)
  for side = 0, 1 do
    local offset = math.floor(math.sin(run.stride * 3) * 4) * (1 - side * 2)
    d:rect(x + 4 + side * 10 + offset, y - 4, 5, 4, C.gray)
  end
  for _, o in ipairs(g.obstacles) do
    local left = math.floor((o.x + o.hit.dx) * 8)
    if left < g.world_w * 8 - 20 then
      local bottom = ground - o.lift * 8
      local top = bottom - o.hit.h * 8
      if o.bird then
        local wing = math.floor(math.sin(g.elapsed * 17) * 5)
        d:line(left, top + 2, left + 10, top - 5 + wing, C.red)
        d:rect(left, top, 16, 7, C.gray)
        d:rect(left + 1, top + 1, 6, 3, C.red)
        d:rect(left + 14, top + 1, 5, 2, C.yellow)
      else
        d:rect(left, top, 8, bottom - top, C.green)
        d:rect(left + 5, top, 3, bottom - top, C.black, 0.48)
        d:rect(left + 1, top - 1, 6, 2, C.yellow)
        if o.variant == 3 then
          d:rect(left - 5, top + 9, 18, 3, C.green)
          d:rect(left - 5, top + 4, 3, 7, C.green)
          d:rect(left + 10, top + 6, 3, 5, C.green)
        end
      end
    end
  end
end

function View.draw(game)
  local C, S, t = phos.color, phos.screen, L()
  S.clear()
  local w = game.world_w
  local label = string.format("HI %05d   %05d", game.best, math.floor(game.score))
  S.print(w - 1 - #label, 1, label, C.white)
  S.print(1, 1, game.night and t.night or t.day, C.gray)
  S.print(10, 1, t.trick .. "  x" .. game.chain, C.yellow)
  scene:clear()
  landscape(scene, C, game, w * 8)
  actors(scene, C, game)
  scene:present("wastes")
  local msg = game.state == "ready" and t.ready
    or game.state == "over" and string.format(t.again, phos.input.key_name("start"))
  if msg then S.print((w - phos.text.width(msg)) // 2, 43, msg, C.white) end
  Panel.draw(game)
end

function View.pause(score, best)
  local C, words = phos.color, phos.lang.shared()
  local keys = phos.input.key_name
  local t = phos.lang.dict({
    zh = { resume = "继续", restart = "重开" },
    en = { resume = "resume", restart = "restart" },
  })
  pause:clear(C.text, C.black)
  pause:frame(words.paused)
  pause:print(3, 2, words.score, C.gray)
  pause:print(3, 4, words.best, C.gray)
  pause:print(17, 2, phos.text.score(math.floor(score)), C.cyan)
  pause:print(17, 4, phos.text.score(math.floor(best)), C.yellow)
  pause:print(3, 7, "[" .. keys("start") .. "] " .. t.resume, C.white)
  pause:print(3, 8, "[" .. keys("select") .. "] " .. t.restart, C.gray)
end

return View
