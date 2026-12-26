local Game, Panel = require("game"), require("panel")
local View = {}
local words = {
  zh = {
    ready = "移到信号下方，按确认接收",
    play = "倒计时结束前接收信号",
    won = "接收完成",
    lost = "信号中断",
    retry = "重试",
  },
  en = {
    ready = "Move under the signal and receive",
    play = "Receive before time runs out",
    won = "Link established",
    lost = "Signal lost",
    retry = "Retry",
  },
}
local pixels = phos.screen.pixels()
local dish = { "a.....a", ".aa.aa.", "...w...", "..aaa.." }

function View.pause()
  local t = phos.lang.shared()
  local x, y, w, h = phos.screen.playfield()
  local width, height = math.min(w, 40), 7
  phos.ui.render({
    screen = "pause",
    kind = "box",
    title = t.paused,
    opaque = true,
    rect = { x = x + (w - width) // 2, y = y + (h - height) // 2, w = width, h = height },
    children = { { kind = "text", text = phos.input.key_name("start") .. "  " .. t.resume } },
  })
end

function View.draw(g, cart)
  local C, S = phos.color, phos.screen
  local t = phos.lang.dict(words)
  local x, y, w, h = S.playfield()
  local tile = w // Game.lanes
  local function center(i)
    return x + w // 2 + (i - (Game.lanes + 1) // 2) * tile
  end
  local function caption(row, text, color)
    local label = phos.text.fit(text, w)
    S.print(x + (w - phos.text.width(label)) // 2, y + row, label, color)
  end
  S.clear(C.text, C.background)
  caption(3, cart.name, C.accent)
  caption(7, t[g.mode], g.mode == "lost" and C.danger or C.text)
  local floor = y + h - 10
  for i = 1, Game.lanes do
    local u = center(i)
    S.back_rect(u - tile // 2 + 1, y + 11, tile - 1, h - 20, C.surface)
    S.back_rect(u - 1, floor, 3, 1, i == g.pos and C.accent or C.muted)
  end
  local ratio = g.time / Game.interval
  local signal = floor - 5 - math.floor((h - 28) * ratio)
  S.back_rect(center(g.target) - 1, signal, 3, 2, ratio < 0.25 and C.danger or C.warning)
  pixels:sprite(center(g.pos) * 2 - 3, floor * 2 - 4, dish, { a = C.accent, w = C.text })
  pixels:flush()
  if g.mode == "won" or g.mode == "lost" then
    caption(h - 5, phos.input.key_name("a") .. "  " .. t.retry, C.accent)
  else
    S.back_rect(x + 2, y + h - 5, w - 4, 1, C.surface)
    S.back_rect(x + 2, y + h - 5, math.ceil((w - 4) * ratio), 1, C.warning)
  end
  Panel.draw(g)
end

return View
