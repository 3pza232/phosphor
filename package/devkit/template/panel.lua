local Game = require("game")
local Panel = {}
local words = {
  zh = { score = "接收", lives = "余量", move = "移动", receive = "接收", pause = "暂停" },
  en = { score = "Hits", lives = "Lives", move = "Move", receive = "Catch", pause = "Pause" },
}

function Panel.draw(g)
  if phos.panel.size() == 0 then
    return
  end
  local t, key = phos.lang.dict(words), phos.input.key_name
  phos.ui.render({
    screen = "panel",
    surface = "panel",
    input = false,
    kind = "column",
    padding = { x = 1, y = 1 },
    gap = 1,
    children = {
      { kind = "stat", text = t.score, value = g.score .. "/" .. Game.goal, label_w = 8 },
      { kind = "stat", text = t.lives, value = tostring(g.lives), label_w = 8 },
      { kind = "spacer", grow = 1 },
      { kind = "text", text = t.move, dim = true },
      { kind = "text", text = key("left") .. "  " .. key("right") },
      { kind = "hint", items = { key("a"), t.receive } },
      { kind = "hint", items = { key("start"), t.pause } },
    },
  })
end

return Panel
