local Game = require("game")
local Panel = require("panel")
local View = {}

-- 界面文案：跟随机器的界面语言（新增语言只需加一列，取值一律走 L()）
local Text = {
  zh = { win = "满盘通关", over = "游戏结束", restart = "按 %s 重开" },
  en = { win = "CLEARED", over = "GAME OVER", restart = "press %s to restart" },
}
-- 取当前语言那一列：查表规则在引擎里（`phos.lang.dict`，缺 en 回落中文）
local function L() return phos.lang.dict(Text) end

function View.draw(game, board)
  local C, S = phos.color, phos.screen
  S.clear()
  local arena = Game.ARENA
  phos.ui.frame(arena.x, arena.y, arena.w + 2, arena.h + 2, " BIO / 01 ")
  local ox, oy = arena.x + 1, arena.y + 1
  local grid = C.mix(C.black, C.green, 0.18)
  for y = 1, arena.h - 1, 3 do
    for x = 1, arena.w - 1, 3 do
      S.put(ox + x, oy + y, "+", grid)
    end
  end
  if not game.won then
    local x, y = ox + game.food[1], oy + game.food[2]
    local color = game.window > 0 and C.yellow or C.red
    local glow = C.mix(C.black, color, 0.28)
    if x > ox then S.put(x - 1, y, ">", color, glow) end
    if x < ox + arena.w - 1 then S.put(x + 1, y, "<", color, glow) end
    if y > oy then S.put(x, y - 1, "v", color, glow) end
    if y < oy + arena.h - 1 then S.put(x, y + 1, "^", color, glow) end
    S.put(x, y, "O", C.black, color)
  end
  for i, seg in ipairs(game.body) do
    local color = i == 1 and C.green or C.mix(C.cyan, C.black, 0.32 * i / #game.body)
    S.put(ox + seg[1], oy + seg[2], i == 1 and "@" or "o", C.black, color)
  end
  if not game.alive then
    local cx, cy = ox + arena.w // 2, oy + arena.h // 2
    local over = game.won and L().win or L().over
    local restart = string.format(L().restart, phos.input.key_name("start"))
    S.fill(cx - 15, cy - 1, 31, 5, " ", C.white, C.black)
    S.print(cx - phos.text.width(over) // 2, cy, over, game.won and C.green or C.red)
    S.print(cx - phos.text.width(restart) // 2, cy + 2, restart, C.gray)
  end
  Panel.draw(game, board)
  local state = game.alive and "RUNNING" or (game.won and "WON" or "OVER")
  S.print(ox, 43, string.format("SCORE %d | LEN %d | %s", game.score, #game.body, state), C.gray)
  S.print(ox + 38, 43, string.format("x%d  %02d", game.chain, game.window), C.yellow)
  S.print(ox + 46, 43, string.rep("=", math.min(13, math.ceil(game.window / 8))), C.yellow)
end

return View
