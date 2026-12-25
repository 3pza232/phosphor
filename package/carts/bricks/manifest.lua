-- manifest.lua —— 打砖块
return {
  id = "bricks",
  name = { zh = "打砖块", en = "BRICKS" },
  version = "1.0.0",
  author = "PZA",
  desc = {
    zh = "打砖块：移动挡板反弹小球，清空砖墙，别让球掉下去。",
    en = "Breakout: move the paddle to bounce the ball and clear the wall without dropping it.",
  },
  entry = "main.lua",
  sidebar = { w = 18 },
  save = true,   -- 最高分存档
  phos_api = 7,
  icon = {
    "ppp.ooo.ccc",
    "ppp.ooo.ccc",
    ".bbb...ppp.",
    ".......w...",
    "......w....",
    "...ccccc...",
    "...bbbbb...",
  },
  icon_colors = {
    ["w"] = { 255, 255, 243 },
    ["o"] = { 255, 160, 71 },
    ["p"] = { 255, 89, 126 },
    ["c"] = { 91, 239, 255 },
    ["b"] = { 96, 130, 241 },
  },
}
