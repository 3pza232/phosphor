-- 棋谱和规则始终用红方坐标，只在绘制与光标输入边界翻转视角。
local V, ink, labels = {}
local C, S = phos.color, phos.screen

function V.init()
  phos.layer.create("ink")
  ink = phos.gfx.canvas(640, 360)
  labels = phos.ui.region(0, 0, 80, 45, { layer = "ink" })
end

function V.landscape()
  ink:clear()
  ink:glow(429, 88, 82, C.orange, 0.26)
  ink:disc(429, 88, 36, C.red)
  -- 山峦和倒影留在设置框上下两侧，中央留白供双语提示。
  for x = 0, 639, 2 do
    for layer = 1, 3 do
      local ridge = 36
        + layer * 20
        + 29 * math.cos(x * 0.013 + layer)
        + 13 * math.sin(x * 0.044 + layer * 4)
        + 4 * math.cos(x * 0.33)
      local y = math.max(0, math.min(136, math.floor(ridge)))
      local shade = C.mix(C.background, C.gray, 0.48 - layer * 0.12)
      ink:rect(x, y, 2, 138 - y, shade)
      local reflected = (138 - y) // 2
      ink:rect(x, 254, 2, reflected, C.orange, 0.09)
    end
  end
  for i = 1, 42 do
    local x = math.floor(429 + math.sin(i * 22) * i)
    ink:rect(x - 8, 254 + 2 * i, i % 17 + 6, 1, C.orange, 0.42 - i * 0.009)
  end
  ink:present("ink")
end

local function ring(x, y, r, c)
  ink:disc(x, y, r, c)
  ink:disc(x, y, r - 2, C.background)
end

function V.board(game, cf, cr)
  ink:clear()
  local flip = game.player_side == "b"
  local function point(f, r)
    if flip then
      f, r = 8 - f, 9 - r
    end
    return 56 + 40 * f, 28 + 32 * r
  end
  local function line(f, r, u, v)
    local x, y = point(f, r)
    local a, b = point(u, v)
    ink:line(x, y, a, b, C.dark_gray)
  end
  ink:rect(32, 7, 368, 330, C.orange, 0.08)
  for r = 0, 9 do
    line(0, r, 8, r)
    local _, y = point(0, r)
    labels:print(1, y // 8, string.format("%2d", r + 1), C.muted)
  end
  for f = 0, 8 do
    line(f, 0, f, 4)
    line(f, 5, f, 9)
    local x = point(f, 0)
    labels:print(x // 8, 0, tostring(f + 1), C.muted)
  end
  for _, r in ipairs({ 0, 7 }) do
    line(3, r, 5, r + 2)
    line(5, r, 3, r + 2)
  end
  line(0, 4, 0, 5)
  line(8, 4, 8, 5)
  labels:print(12, 21, phos.lang.pick({ zh = "楚  河", en = "CHU" }), C.orange)
  labels:print(36, 21, phos.lang.pick({ zh = "汉  界", en = "HAN" }), C.orange)
  local last = game.log[#game.log]
  if last then
    local x, y = point(last.f, last.r)
    ink:disc(x, y, 4, C.orange)
    x, y = point(last.tf, last.tr)
    ring(x, y, 15, C.orange)
  end
  if game.sel then
    for _, m in ipairs(game.sel.moves) do
      local x, y = point(m.f, m.r)
      if game:piece(m.f, m.r) then
        ring(x, y, 15, C.green)
      else
        ink:disc(x, y, 4, C.green)
      end
    end
    local x, y = point(game.sel.f, game.sel.r)
    ring(x, y, 15, C.cyan)
  end
  for r = 0, 9 do
    for f = 0, 8 do
      local p = game:piece(f, r)
      if p then
        local x, y = point(f, r)
        local c = p.s == "r" and C.red or C.white
        ink:disc(x, y + 1, 13, C.background)
        ring(x, y, 12, c)
        ink:disc(x, y, 9, c, 0.18)
        labels:print(x // 8 - 1, y // 8, game:name_of(p), c)
      end
    end
  end
  local m = game.advice
  if m then
    local x, y = point(m.f, m.r)
    local u, v = point(m.tf, m.tr)
    ink:line(x, y, u, v, C.cyan, 0.76)
    for _, s in ipairs({ -1, 1 }) do
      ink:rect(u + s * 16 - 1, v - 5, 3, 11, C.cyan)
    end
  end
  local x, y = point(cf, cr)
  for _, s in ipairs({ -1, 1 }) do
    for _, d in ipairs({ -1, 1 }) do
      ink:line(x + 16 * s, y + 13 * d, x + 16 * s, y + 6 * d, C.yellow)
      ink:line(x + 16 * s, y + 13 * d, x + 10 * s, y + 13 * d, C.yellow)
    end
  end
  ink:present("ink")
end

return V
