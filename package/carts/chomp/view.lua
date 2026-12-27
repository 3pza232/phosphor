local Game = require("game")
local Panel = require("panel")
local View = {}
local pause
local walls, arena
local OX, OY = 0, 4

local Text = {
  zh = {
    tagline = "吃光豆子，别被咬到",
    ready = "准备…",
    paused = "暂停",
    cleared = "过关！",
    again = "按 %s 重新开始",
    record = "新纪录",
  },
  en = {
    tagline = "clear the dots, don't get bitten",
    ready = "READY…",
    paused = "PAUSED",
    cleared = "LEVEL CLEAR!",
    again = "press %s to start again",
    record = "NEW RECORD",
  },
}
-- 取当前语言那一列：查表规则在引擎里（`phos.lang.dict`，缺 en 回落中文）
local function L() return phos.lang.dict(Text) end

local function center(c, r) return c * 8 - 4, (r + OY) * 8 - 4 end

function View.init()
  phos.layer.create("maze")
  walls = phos.gfx.canvas(640, 360)
  arena = phos.gfx.canvas(640, 360)
  local C = phos.color
  -- 仅预烘一次静态墙体及朝向通道的亮边。
  for r = 1, Game.H do
    for c = 1, Game.W do
      if Game:is_wall(r, c) then
        local x, y = center(c, r)
        walls:rect(x - 4, y - 4, 8, 8, C.purple, 0.2)
        if not Game:is_wall(r - 1, c) then walls:rect(x - 4, y - 4, 8, 1, C.purple) end
        if not Game:is_wall(r + 1, c) then walls:rect(x - 4, y + 3, 8, 1, C.blue) end
        if not Game:is_wall(r, c - 1) then walls:rect(x - 4, y - 4, 1, 8, C.purple) end
        if not Game:is_wall(r, c + 1) then walls:rect(x + 3, y - 4, 1, 8, C.blue) end
      end
    end
  end
  phos.layer.create("overlay", { z = 30 })
  pause = phos.ui.region(13, 16, 35, 11, { layer = "overlay" })
end

local function draw_arena(C, game, flash)
  local d = arena
  d:clear()
  d:blit(walls, 0, 0)
  local dots = game.bounty > 0 and C.yellow or C.gray
  for r, row in ipairs(game.grid) do
    for c, item in ipairs(row) do
      if item ~= "" then
        local x, y = center(c, r)
        if item == "o" then
          d:glow(x, y, 11, C.cyan, 0.5)
          d:disc(x, y, flash % 0.7 < 0.4 and 3 or 2, C.cyan)
        else
          d:rect(x - 1, y - 1, 2, 2, dots, 0.81)
        end
      end
    end
  end
  if game.fruit then
    local x, y = center(game.fruit.c, game.fruit.r)
    d:glow(x, y, 18, C.red, 0.6)
    d:disc(x, y, 4, C.red)
    d:line(x, y - 4, x + 3, y - 6, C.green)
  end
  for _, g in ipairs(game.ghosts) do
    if not g.eaten then
      local x, y = center(g.c, g.r)
      local hue = C[g.color]
      if game.fright_timer > 0 then
        hue = game.fright_timer < 2 and flash % 0.4 < 0.2 and C.white or C.blue
      end
      d:glow(x, y, 12, hue, 0.6)
      for i = 0, 7 do
        d:rect(x - i // 2, y - 4 + i, 1 + 2 * (i // 2), 1, hue)
      end
      d:rect(x - 1, y, 3, 2, C.black)
    end
  end
  local p = game.player
  if p.alive then
    local x, y = center(p.c, p.r)
    d:glow(x, y, 17, C.yellow, 0.56)
    d:disc(x, y, 4, C.yellow)
    d:disc(x, y, 2, C.black)
    d:disc(x + 3 * p.dc, y + 3 * p.dr, 1, C.white)
  end
  d:present("maze")
end

local function draw_top(S, C, t, game, cart, flash)
  S.print(0, 1, cart.name or "CHOMP", C.yellow)
  S.print(2 + phos.text.width(cart.name or "CHOMP"), 1, "· " .. t.tagline, C.dark_gray)

  local score = string.format("%06d", game.score)
  local best = string.format("%06d", game.best)
  local beat = game.score >= game.best and game.score > 0
  local label = "HI " .. best .. "  " .. score
  local x = Game.W - phos.text.width(label)
  S.print(x, 1, label, beat and ((flash % 0.6 < 0.3) and C.white or C.yellow) or C.gray)
end

local function draw_rule(S, C)
  for x = 0, Game.W do
    S.put(x, 2, "·", (x % 2 == 0) and C.dark_gray or C.black)
  end
end

local function draw_status(S, C, t, game)
  local mid = OX + Game.W // 2
  local msg
  if game.state == "ready" then
    msg = t.ready
  elseif game.state == "clear" then
    msg = t.cleared
  elseif game.state == "over" then
    msg = string.format(t.again, phos.input.key_name("start"))
  elseif game.bounty > 0 then
    msg = string.format("x3  /  %.1fs", game.bounty)
  elseif game.fruit then
    msg = string.format("+1  /  %.1fs", game.fruit_timer)
  end
  if msg then S.print(mid - phos.text.width(msg) // 2, OY + Game.H + 2, msg, C.white) end
end

function View.draw(game, cart, board, flash)
  local C, S, t = phos.color, phos.screen, L()
  S.clear()
  draw_top(S, C, t, game, cart, flash)
  draw_rule(S, C)
  draw_arena(C, game, flash)
  draw_status(S, C, t, game)
  Panel.draw(game, board)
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
