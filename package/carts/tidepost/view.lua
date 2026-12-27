local letters = require("letters")
local G = require("game")
local function T(zh, en) return phos.lang.pick({ zh = zh, en = en }) end
local sprites = {
  boat = {
    ".....w.....",
    "....aw.....",
    "...aaw.w...",
    "..aaaw.ww..",
    ".aaaaw.www.",
    ".....w.....",
    "wwwwwwwwwww",
    ".aaaaaaaaa.",
    "..aaaaaaa..",
  },
  M = { "yyyyyyyyyyy", "yy.......yy", "y.yy...yy.y", "y...yyy...y", "y..y...y..y", "yyy.....yyy", "yyyyyyyyyyy" },
  H = {
    ".....y.....",
    "....yyy....",
    "...wwwww...",
    "....y.y....",
    "...wwwww...",
    "....waw....",
    "....aaa....",
    "...wwwww...",
    "...aaaaa...",
    "..wwwwwww..",
  },
  reef = { "...m.......", "..mmm......", ".mmmmm..w..", "mmwwmmmwww.", "mmwwwwwwwww", ".mmmmmmmmm." },
  o = { "....a....", "...aaa...", "....a....", "..aaaaa..", ".a.....a.", "..aaaaa.." },
}

local View, water = {}
local current = { [">"] = { 1, 0 }, ["<"] = { -1, 0 }, v = { 0, 1 }, ["^"] = { 0, -1 } }

function View.init()
  phos.layer.create("water")
  water = phos.gfx.canvas(640, 360)
end

local function arrow(x, y, d, c)
  local u, v = d[1], d[2]
  for i = -1, 1 do
    water:line(x - u * 13 - v * i, y - v * 13 + u * i, x + u * 13 - v * i, y + v * 13 + u * i, c)
    for _, sign in ipairs({ -1, 1 }) do
      water:line(
        x + u * 13 - v * i,
        y + v * 13 + u * i,
        x + u * 3 - v * (i + sign * 10),
        y + v * 3 + u * (i + sign * 10),
        c
      )
    end
  end
end

function View.draw(r)
  water:clear()
  local S, C = phos.screen, phos.color
  local g, s = r.g, r.s
  local bg, ink, dim, sea, y = C.background, C.text, C.muted, C.accent, C.warning
  local colors = { a = sea, y = y, w = ink, m = dim }
  local function put(x, row, text, c, b) S.print(x, row, text, c or ink, b or bg) end
  local function sprite(x, row, shape)
    local ox, oy = x * 8 + 28 - #shape[1] * 2, row * 8 + 24 - #shape * 2
    for j, line in ipairs(shape) do
      for i = 1, #line do
        local c = colors[line:sub(i, i)]
        if c then water:rect(ox + 4 * (i - 1), oy + 4 * (j - 1), 4, 4, c) end
      end
    end
  end
  S.clear(ink, bg)
  put(2, 1, T("潮汐邮差  /  TIDE POST", "TIDE POST   /   COASTAL MAIL"), sea)
  put(37, 1, string.format("%02d/%02d   ", r.index, G.count) .. T(g.chart[1], g.chart[2]), y)
  local route = r.hint and r.hint ~= "back" and G.step(g, s, r.hint)
  for p = 1, 35 do
    local x, row = 2 + ((p - 1) % 7) * 8, 4 + ((p - 1) // 7) * 7
    local u, v = x * 8, row * 8
    local mark = g.map:sub(p, p)
    water:rect(u, v, 58, 50, sea, p == s.p and 0.26 or 0.09)
    for j = 1, 6 do
      local wave = math.floor((p * 17 + j * 37 + r.time * 7) % 46)
      water:rect(u + wave, v + j * 7, 9, 1, sea, 0.25)
    end
    if p == s.p then
      sprite(x, row, sprites.boat)
      if current[mark] then water:rect(u, v, 58, 2, y) end
    elseif mark == "#" then
      sprite(x, row, sprites.reef)
    elseif mark == "M" and s.mail & g.bits[p] == 0 then
      sprite(x, row, sprites.M)
    elseif mark == "H" or mark == "o" then
      sprite(x, row, sprites[mark])
      if mark == "H" then water:glow(u + 28, v + 9, 19, y, 0.55 + 0.3 * math.sin(r.time * 3)) end
    elseif current[mark] then
      arrow(u + 28, v + 24, current[mark], sea)
    end
    if route and (p == route.p or p == route.mid) then
      water:rect(u, v + 48, 58, 2, y)
      water:disc(u + 53, v + 5, 3, p == route.p and y or ink)
    end
  end
  water:present("water")
  local function line(row, text, c) put(60, row, phos.text.fit(text, 20), c) end
  local function cap(k) return "[" .. phos.input.key_name(k) .. "] " end
  line(4, T("航海日志", "SHIP'S LOG"), sea)
  line(6, T("信件    ", "MAIL    ") .. s.n .. " / " .. g.total, y)
  line(8, T("航次    ", "TURNS   ") .. s.turn)
  line(10, T("最短    ", "PAR     ") .. r.par, dim)
  line(12, T("纪录    ", "BEST    ") .. (r.best or "--"), dim)
  line(15, T("本轮潮向", "CURRENT"), sea)
  local tide = g.tide:rep(6)
  local phase = s.turn % #g.tide + 1
  local names = {
    ["-"] = T("平潮", "SLACK"),
    [">"] = T("向东", "EAST"),
    ["<"] = T("向西", "WEST"),
    ["^"] = T("向北", "NORTH"),
    v = T("向南", "SOUTH"),
  }
  local now = tide:sub(phase, phase)
  line(17, "[ " .. now .. " ]  " .. names[now], y)
  line(19, T("随后 ", "NEXT "))
  for j = 1, 4 do
    put(64 + 3 * j, 19, tide:sub(phase + j, phase + j), sea)
  end
  line(22, T("驾驶台", "BRIDGE"), sea)
  line(24, T("方向键  航行", "ARROWS  Sail"))
  line(26, cap("a") .. (r.won and T("下一站", "Next") or T("等潮", "Wait")))
  line(28, cap("b") .. T("撤一步", "Undo"))
  line(30, cap("h") .. T("领航提示", "Hint"))
  line(32, cap("c") .. T("重新出航", "Reset"))
  line(34, cap("z") .. cap("x") .. T("换图", "Chart"))
  local status = s.n == g.total and T("信已收齐，停靠灯塔！", "Dock at the lighthouse!")
    or T("沿途收集信封，最后停靠灯塔。", "Collect envelopes, then dock at the lighthouse.")
  if r.won then
    status = (s.turn == r.par and T("完美航线", "PERFECT") or T("投递成功", "DELIVERED"))
      .. "   /   "
      .. cap("a")
      .. T("下一站", "Next")
  elseif r.hint then
    status = T("领航建议  ", "PILOT  ") .. (r.hint == "back" and T("撤一步", "Undo") or cap(r.hint))
  end
  put(2, 40, status, y)
  if r.won then
    local note = letters[r.index]
    put(2, 42, phos.text.fit(T(note[1], note[2]), 76), sea)
    return
  end
  if g.channels then
    put(
      2,
      42,
      T(
        "箭头覆盖当轮潮向，停在箭头上等潮也会被推动。",
        "Arrows override the tide, even when waiting on one."
      ),
      dim
    )
    return
  end
  put(
    2,
    42,
    T(
      "先走一格，再随潮漂一格。礁石挡潮，圆形浮标可系船。",
      "Sail once, then drift. Reefs block drift. Ring buoys moor your boat."
    ),
    dim
  )
end

return View
