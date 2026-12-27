local Game = require("game")
-- panel.lua —— 右侧栏：排行榜 / 小地图 / 最高纪录（颜色全用卡带色板）。
--
-- 排行榜与键位用声明式组件；小地图必须逐格画，由卡带在预留的固定区域内自绘
-- （组件负责布局，像素仍归卡带——与 tetris 的下一块预览同一分工）。
local Panel = {}

local RANK_MAX = 15
local MAP_TOP = 22      -- 小地图起始行
local MAP_H = 10

local Text = {
  zh = { rank = "排行榜", map = "地图", best = "最高纪录", you = "你",
         move = "方向键 移动", z = "吐食", x = "分裂" },
  en = { rank = "LEADERS", map = "MAP", best = "BEST", you = "YOU",
         move = "ARROWS move", z = "EJECT", x = "SPLIT" },
}

local function minimap(game)
  local pw = phos.panel.size()
  local mw, mh = pw - 2, MAP_H
  local C = phos.color
  local map = phos.ui.region(1, MAP_TOP, mw, mh, { surface = "panel" })
  map:frame("")
  local iw, ih = mw - 2, mh - 2
  map:put(1+math.floor(game.tide.x/game.WORLD_W*(iw-1)+.5),
    1+math.floor(game.tide.y/game.WORLD_H*(ih-1)+.5),"*",C.yellow)
  for _, b in ipairs(game.blobs) do
    local mx = 1 + math.floor(b.x / game.WORLD_W * (iw - 1) + 0.5)
    local my = 1 + math.floor(b.y / game.WORLD_H * (ih - 1) + 0.5)
    if b.role == "player" then
      map:put(mx, my, "O", C.cyan)
    else
      map:put(mx, my, "o", C.dark_gray)
    end
  end
end

function Panel.draw(game, cart, best)
  local pw = phos.panel.size()
  if pw == 0 then return end

  local t = phos.lang.dict(Text)
  local listed = game:leaderboard()
  local top = (listed[1] and listed[1].m) or 1
  local rows = {
    { kind = "text", text = cart.name, accent = true },
    { kind = "divider", fg = "dark_gray" },
    { kind = "spacer", height = 1 },
    { kind = "text", text = t.rank, fg = "gray" },
  }
  for i = 1, RANK_MAX do
    local e = listed[i]
    if e then
      local who = (e.role == "player") and t.you or ("AI" .. (e.hue or 0))
      -- 星数 = 相对大小（√质量比），榜首 9 颗，最少 1
      local stars = math.max(1, math.min(9, math.floor(math.sqrt(e.m / top) * 9 + 0.5)))
      rows[#rows + 1] = {
        kind = "text",
        text = string.format("%d %s %s", i, phos.text.pad(who, 5), string.rep("*", stars)),
        fg = e.role == "player" and "cyan" or "white",
      }
    else
      rows[#rows + 1] = { kind = "text", text = " " }
    end
  end
  rows[#rows + 1] = { kind = "spacer", height = 1 }
  rows[#rows + 1] = { kind = "text", text = t.map, fg = "gray" }
  rows[#rows + 1] = { kind = "spacer", height = MAP_H }  -- 小地图预留区（下面自绘）
  rows[#rows + 1] = { kind = "spacer", grow = 1 }
  local function line(text, color)
    rows[#rows+1] = {kind="text", text=phos.text.fit(text,pw-2), fg=color or "gray"}
  end
  line(game.endless and phos.lang.pick({zh="无尽生存",en="ENDLESS"})
    or phos.lang.pick({zh="限时争第一",en="TIMED RACE"}), "cyan")
  line(game.tide.gold >= Game.QUOTA and phos.lang.pick({zh="能量已补给",en="RECHARGED"})
    or phos.lang.pick({zh="集金 +50 能量",en="GOLD +50 ENERGY"}), "yellow")
  line(t.best .. " " .. best, "orange")
  rows[#rows+1] = {kind="divider", fg="dark_gray"}
  line(t.move)
  local function hint(key, label)
    local cap = "[" .. phos.input.key_name(key) .. "]"
    line(phos.text.pad(cap, 8) .. label)
  end
  hint("z", t.z)
  hint("x", t.x)
  hint("c", phos.lang.pick({zh="冲刺 50",en="DASH 50"}))
  hint("space", phos.lang.pick({zh="吸附 50",en="PULL 50"}))
  if game.time<8 or not game.alive then
    hint("y", phos.lang.pick({zh="切换模式",en="MODE"}))
  else
    line(" ")
  end

  phos.ui.render{
    screen = "panel",
    surface = "panel",
    input = false,
    kind = "column",
    padding = { x = 1, y = 1 },
    gap = 0,
    children = rows,
  }

  minimap(game)
end

return Panel
