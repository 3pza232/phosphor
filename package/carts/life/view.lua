-- 亮芯表示新生，青色表示存活，暗点标出上一代消失的细胞。
local V, film = {}
local C, S = phos.color, phos.screen

function V.init()
  phos.layer.create("culture")
  film = phos.gfx.canvas(640, 360)
end

function V.draw(board, cx, cy, running, saved)
  S.clear()
  film:clear()
  S.print(3, 1, "BIO  /  " .. board.rules[board.rule].name, C.cyan)
  S.print(40, 1, string.format("GEN %06d", board.generation), C.text)
  for row = 0, board.h - 1 do
    for col = 0, board.w - 1 do
      local x, y = 24 + col * 8, 24 + row * 8
      local i = 1 + row * board.w + col
      local old = board.generation > 0 and board.next[i]
      if board.cells[i] then
        film:rect(x, y, 7, 7, old and C.green or C.cyan)
        film:rect(x + 1, y + 1, 5, 2, C.text, old and 0.25 or 0.9)
        film:rect(x, y + 6, 7, 1, C.background, 0.45)
      elseif old then
        film:disc(x + 3, y + 3, 2, C.muted, 0.55)
      elseif col % 4 == 0 or row % 4 == 0 then
        film:plot(x + 3, y + 3, C.muted, 0.56)
      end
    end
  end
  local x, y = 24 + cx * 8, 24 + cy * 8
  film:rect(24, y + 3, 448, 1, C.warning, 0.15)
  film:rect(x + 3, 24, 1, 304, C.warning, 0.15)
  for _, v in ipairs({ -1, 7 }) do
    film:rect(x - 1, y + v, 9, 1, C.warning)
    film:rect(x + v, y - 1, 1, 9, C.warning)
  end
  film:present("culture")
  S.print(3, 42, string.format("REF %06d   /   POP %04d", saved, board.population), C.muted)
  S.print(40, 42, running and "LIVE" or "HOLD", running and C.green or C.warning)
end

return V
