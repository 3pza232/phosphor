-- manifest.lua —— 打砖块
return {
  colors = {
    black = {22, 22, 41}, white = {255, 243, 218}, gray = {176, 170, 198},
    dark_gray = {81, 74, 114}, red = {255, 98, 116}, green = {123, 227, 155},
    blue = {124, 161, 250}, yellow = {255, 215, 97}, cyan = {101, 218, 225},
    magenta = {250, 133, 179}, orange = {254, 152, 92}, purple = {187, 145, 241},
  },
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
