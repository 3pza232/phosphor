local Game = require("game")
local Panel = require("panel")
local View = {}
local pause
local BLOCK, WELL_X, WELL_Y = 2, 21, 2
local r_fx, r_overlay, field

local Text = {
  zh = {
    paused = "已暂停",
    over = "游戏结束",
    restart = "按 %s 重开",
    score = "得分 %d",
    record = "新纪录 %d",
    resume = "按 %s 继续",
    level = "等级",
    lines = "行数",
  },
  en = {
    paused = "PAUSED",
    over = "GAME OVER",
    restart = "press %s to restart",
    score = "SCORE %d",
    record = "NEW RECORD %d",
    resume = "press %s to resume",
    level = "LEVEL",
    lines = "LINES",
  },
}
-- 取当前语言那一列：查表规则在引擎里（`phos.lang.dict`，缺 en 回落中文）
local function L() return phos.lang.dict(Text) end

function View.init()
  phos.layer.create("piece", { z = 10 })
  phos.layer.create("fx", { z = 20 })
  phos.layer.create("overlay", { z = 30 })
  field = phos.gfx.canvas(640, 360)
  local _, _, w, h = phos.screen.playfield()
  r_fx = phos.ui.region(0, 0, w, h, { layer = "fx" })
  r_overlay = phos.ui.region(WELL_X - 2, WELL_Y + 14, 24, 8, { layer = "overlay" })
  pause = phos.ui.region(13, 16, 35, 11, { layer = "overlay" })
end

local function block(x, y, kind, ghost)
  local C = phos.color
  local hue = C[Game.color_key(kind)]
  if ghost then
    field:rect(x + 1, y + 1, 14, 14, hue, 0.14)
    field:rect(x + 1, y + 13, 14, 2, hue, 0.7)
    return
  end
  field:rect(x, y, 15, 15, hue, 0.53)
  field:rect(x + 1, y, 13, 13, hue)
  field:rect(x + 1, y, 13, 2, C.white, 0.55)
  field:rect(x + 3, y + 4, 9, 7, C.black, 0.2)
  field:rect(x + 4, y + 5, 7, 5, hue)
end

local function draw_world(game)
  local C, S = phos.color, phos.screen
  S.clear()
  phos.ui.frame(WELL_X - 1, WELL_Y - 1, Game.W * BLOCK + 2, Game.H * BLOCK + 2, "TETRIS")
  local ox, oy = WELL_X * 8, WELL_Y * 8
  field:clear()
  for y, row in ipairs(game.board) do
    for x, kind in ipairs(row) do
      local u, v = ox + (x - 1) * 16, oy + (y - 1) * 16
      if kind then
        block(u, v, kind)
      else
        field:rect(u, v, 15, 15, C.blue, 0.065)
        field:plot(u + 7, v + 7, C.blue, 0.45)
      end
    end
  end
  local p = game.piece
  if game.state == "falling" and p then
    local landing = game:ghost_y()
    for _, cell in ipairs(p.cells) do
      local x = ox + (p.x + cell[1] - 2) * 16
      block(x, oy + (landing + cell[2] - 2) * 16, p.kind, true)
    end
    for _, cell in ipairs(p.cells) do
      block(ox + (p.x + cell[1] - 2) * 16, oy + (p.y + cell[2] - 2) * 16, p.kind)
    end
  end
  phos.ui.frame(5, 6, 12, 10, "HOLD")
  S.print(6, 17, "[" .. phos.input.key_name("c") .. "]", game.hold_used and C.dark_gray or C.cyan)
  if game.held then
    for _, cell in ipairs(Game.cells(game.held)) do
      block(56 + (cell[1] - 1) * 16, 56 + (cell[2] - 1) * 16, game.held)
    end
  end
  S.print(46, 7, "CHAIN", C.gray)
  S.print(46, 9, string.format("x%02d", game.combo), C.yellow)
  for i = 1, 10 do
    field:rect(368, 90 + i * 8, 48, 4, C.cyan, i <= game.lines % 10 and 0.85 or 0.16)
  end
  field:present("piece")
  S.print(20, 43, string.format("%s %d   %s %d", L().level, game.level, L().lines, game.lines), C.gray)
  S.print(20, 44, L().restart:format(phos.input.key_name("select")), C.gray)
end

local function draw_fx(game, trail, floats)
  local C = phos.color
  if game.state == "clearing" then
    local blink = math.floor(game.clear_timer * 30) % 2 == 0
    for _, row in ipairs(game.clear_rows) do
      -- 一行方块占两条字符行，闪光就铺两条：只铺一条会看着像道夹缝
      for dy = 0, BLOCK - 1 do
        r_fx:print(
          WELL_X,
          WELL_Y + (row - 1) * BLOCK + dy,
          string.rep(blink and "=" or "-", Game.W * BLOCK),
          blink and C.white or C.cyan
        )
      end
    end
  end
  if trail then
    -- 拖尾记的是**绝对列号**：硬降之后方块已经换人，现算会画错列
    for y = trail.from, trail.to do
      for dy = 0, BLOCK - 1 do
        r_fx:print(trail.x, WELL_Y + (y - 1) * BLOCK + dy, string.rep("|", BLOCK), C.dark_gray)
      end
    end
  end
  for _, f in ipairs(floats) do
    r_fx:print(math.floor(f.x), math.floor(f.y), f.text, C.yellow)
  end
end

-- overlay 层：暂停与结束的浮窗。**底板要自己铺** —— `frame` 只画边框，不碰格内，
-- 只调它的结果是井里的方块从窗口里透出来，面板与游戏画面糊成一片。
-- 铺底板用 `clear`（恒写底色 → 整块不透明），于是这一块真的把世界挡住了
local function draw_overlay(game, board)
  local C = phos.color
  if game.state == "gameover" then
    r_overlay:clear(C.gray, C.dark_gray)
    r_overlay:frame(L().over)
    r_overlay:print(2, 3, string.format(L().score, game.score), C.white)
    if game.score >= board:best() and game.score > 0 then
      r_overlay:print(2, 5, string.format(L().record, game.score), C.yellow)
    end
    r_overlay:print(2, 6, L().restart:format(phos.input.key_name("a")), C.cyan)
  end
end

function View.draw(game, board, trail, floats)
  draw_world(game)
  if phos.scene.depth() == 0 then
    draw_fx(game, trail, floats)
    draw_overlay(game, board)
  end
  Panel.draw({
    score = game.score,
    best = math.max(board:best(), game.score),
    level = game.level,
    lines = game.lines,
    next_kind = game.next_kind,
  })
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
