local Game = require("game")
local Panel = require("panel")
local View = {}
local pause
local field

function View.init()
  phos.layer.create("field")
  field = phos.gfx.canvas(640, 360)
  phos.layer.create("overlay", { z = 30 })
  pause = phos.ui.region(13, 16, 35, 11, { layer = "overlay" })
end

local Text = {
  zh = {
    power = "穿透",
    over = "游戏结束 - 按 %s 重开",
    record = "新纪录 %d",
    cleared = "过关",
    ready = "按 %s 发射",
  },
  en = {
    power = "PIERCE",
    over = "GAME OVER - press %s to restart",
    record = "NEW RECORD %d",
    cleared = "CLEARED",
    ready = "press %s to launch",
  },
}
-- 取当前语言那一列：查表规则在引擎里（`phos.lang.dict`，缺 en 回落中文）
local function L() return phos.lang.dict(Text) end

local tiers = { "blue", "cyan", "green", "yellow", "orange", "red" }

function View.draw(game, board)
  local C, S = phos.color, phos.screen
  S.clear()
  phos.ui.frame(Game.OX - 1, Game.OY - 1, Game.W + 2, Game.H + 2, "BRICKS")
  local x0, y0 = Game.OX * 8, Game.OY * 8
  local d = field
  d:clear()
  for j = 0, Game.H - 1, 2 do
    for i = 0, Game.W - 1, 2 do
      d:plot(x0 + i * 8 + 4, y0 + j * 8 + 4, C.cyan, 0.23)
    end
  end
  for row = 0, Game.BRICK_ROWS - 1 do
    for col = 0, Game.BRICK_COLS - 1 do
      local tier = game.bricks[row * Game.BRICK_COLS + col + 1]
      if tier then
        local x, y = x0 + col * Game.BRICK_STRIDE * 8, y0 + row * 8
        local color = C[tiers[tier]]
        d:rect(x, y, 24, 7, color, 0.45)
        d:rect(x + 1, y, 22, 6, color, 0.9)
        d:rect(x + 2, y, 20, 1, C.white, 0.55)
        d:rect(x + 4, y + 3, 15, 2, C.black, 0.29)
      end
    end
  end
  local px = x0 + math.floor(game.paddle_x * 8 + 0.5)
  local py, w = y0 + Game.PADDLE_ROW * 8, Game.PADDLE_W * 8
  local power = game.pierce > 0
  local color = power and C.orange or C.cyan
  d:rect(px, py, w, 7, color, 0.5)
  d:rect(px + 2, py, w - 4, 4, color)
  d:rect(px + 6, py, w - 12, 1, C.white)
  for i = 1, 3 do
    local lit = i <= (power and game.pierce or game.charge)
    d:rect(px + w // 2 - 19 + (i - 1) * 13, py + 10, 11, 3, C.yellow, lit and 1 or 0.22)
  end
  if game.state ~= "gameover" then
    local x, y = x0 + math.floor(game.ball_x * 8) + 4, y0 + math.floor(game.ball_y * 8) + 4
    for i = 1, 6 do
      d:disc(
        x - math.floor(game.ball_h * i * 0.09),
        y - math.floor(game.ball_v * i * 0.09),
        3,
        color,
        0.32 - i * 0.05
      )
    end
    d:glow(x, y, 14, color, 0.7)
    d:disc(x, y, 3, C.white)
  end
  d:present("field")
  S.print(
    34,
    1,
    string.format(
      "[%s] %s   %d / 3",
      phos.input.key_name("a"),
      L().power,
      power and game.pierce or game.charge
    ),
    game.charge == 3 and C.yellow or color
  )
  local mid = math.floor(Game.H / 2) + Game.OY
  local launch_key = phos.input.key_name("a")
  if game.state == "gameover" then
    phos.ui.center_text(mid, string.format(L().over, launch_key))
    if game.score > 0 and board:best() <= game.score then
      phos.ui.center_text(mid + 2, string.format(L().record, game.score))
    end
  elseif game.state == "cleared" then
    phos.ui.center_text(mid, L().cleared)
  elseif game.state == "ready" then
    phos.ui.center_text(mid, string.format(L().ready, launch_key))
  end

  -- 底部状态读数：状态 / 关卡 / 挡板 / 球 / 球速（与 LIFE 的 GEN-POP 行同一套做法）。
  -- 关卡也放这里，是为了让它可被断言：面板上那份是中文界面文案，会随界面语言变
  local status = string.upper(game.state)
  S.print(
    Game.OX,
    Game.OY + Game.H + 1,
    string.format(
      "%s | LV %d | PAD %d | BALL %d,%d | SPD %d",
      status,
      game.level,
      math.floor(game.paddle_x + 0.5),
      math.floor(game.ball_x + 0.5),
      math.floor(game.ball_y + 0.5),
      math.floor(game:ball_speed() + 0.5)
    ),
    C.gray
  )

  Panel.draw({
    score = game.score,
    best = board:best(),
    lives = game.lives,
    level = game.level,
    time = game.time,
    bricks_left = game.bricks_left,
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
