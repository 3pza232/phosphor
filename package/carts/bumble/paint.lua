-- Pixel art lives at 640x360, type and hit areas at 80x45.
local rgb = phos.color.rgb
local P = {
  ink = rgb(8, 26, 36),
  pine = rgb(15, 46, 55),
  jade = rgb(29, 75, 78),
  line = rgb(59, 116, 112),
  white = rgb(255, 245, 212),
  dim = rgb(160, 200, 191),
  mint = rgb(108, 232, 191),
  gold = rgb(255, 200, 73),
  rust = rgb(167, 82, 39),
  red = rgb(255, 128, 102),
  lilac = rgb(198, 168, 254),
}
local c, h
function P.init()
  phos.layer.create("paint", { z = 1 })
  h = phos.ui.region(0, 0, 80, 45, { layer = "paint" })
  c = phos.gfx.canvas(640, 360)
  P.c = c
  P.cover = phos.gfx.image("resources/ui/title.png")
  P.icons = phos.gfx.image("resources/sprites/bugs.png")
  P.field = phos.gfx.image("resources/sprites/field.png")
end
function P.loadBoard(zone)
  if P.zone == zone then return end
  local board = phos.gfx.image("resources/boards/table" .. zone .. ".png")
  if P.board then P.board:release() end
  P.zone, P.board = zone, board
end
function P.icon(i, x, y, s)
  s = s or 1
  c:blit(P.icons, x - 20 * s, y - 20 * s, { x = (i - 1) * 40, y = 0, w = 40, h = 40, scale = s })
end
function P.sprite(i, x, y, flip)
  c:blit(P.field, x - 28, y - 28, { x = (i - 1) * 56, y = 0, w = 56, h = 56, flip = flip or false })
end
function P.txt(x, y, t, col) h:print(x, y, tostring(t), col or P.white) end
function P.mid(x, y, t, col) P.txt(x - phos.text.width(t) // 2, y, t, col) end
function P.box(x, y, w, height, col, edge)
  x, y, w, height = x * 8, y * 8, w * 8, height * 8
  local function fill(a, b, ww, hh, k)
    c:rect(a + 3, b, ww - 6, hh, k)
    c:rect(a, b + 3, ww, hh - 6, k)
  end
  fill(x, y, w, height, edge or P.line)
  fill(x + 1, y + 1, w - 2, height - 2, col or P.pine)
end
function P.star(x, y, r, k)
  for i = -r, r do
    local l = math.floor(r * (1 - math.abs(i) / r) ^ 2)
    c:line(x - l, y + i, x + l, y + i, k)
  end
end
-- 热区只对应最近绘制的一页。切页时立即清空，避免旧按钮接收下一帧的点击。
local areas = {}
function P.resetAreas() areas = {} end
function P.area(x, y, w, height, index, key)
  areas[#areas + 1] = { x = x, y = y, w = w, h = height, index = index, key = key or "a" }
end
function P.hit(x, y)
  for _, a in ipairs(areas) do
    if x >= a.x and x < a.x + a.w and y >= a.y and y < a.y + a.h then return a end
  end
end
function P.button(g, x, y, w, i, label)
  local on = g.focus == i
  P.box(x, y, w, 3, on and P.gold or P.pine, on and P.white or P.line)
  if on then P.star(x * 8 + 10, y * 8 + 12, 5, P.rust) end
  P.mid(x + w // 2, y + 1, label, on and P.ink or P.white)
  P.area(x, y, w, 3, i)
end
function P.key(k) return phos.input.key_name(k) end
function P.footer(t)
  c:rect(0, 344, 640, 16, P.ink)
  P.mid(40, 43, phos.text.fit(t, 78), P.dim)
end
function P.hero(n) return n == 1 and 1 or n + 12 end
return P
