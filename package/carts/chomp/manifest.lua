-- manifest.lua —— CHOMP 卡带标签
return {
  colors = {
    black = {16, 19, 36}, white = {244, 242, 205}, gray = {154, 171, 203},
    dark_gray = {62, 80, 120}, red = {246, 113, 97}, green = {121, 220, 161},
    blue = {95, 141, 255}, yellow = {255, 219, 81}, cyan = {86, 220, 222},
    magenta = {249, 130, 191}, orange = {253, 164, 85}, purple = {169, 146, 255},
  },
  id      = "chomp",
  name    = { zh = "吃豆人", en = "CHOMP" },
  author  = "PZA",
  version = "1.0.0",
  -- 简介双语：卡带架按机器的界面语言取（只写字符串则中英同文）
  desc = {
    zh = "吃豆人：吃掉迷宫里的豆子，躲开幽灵；吃下能量豆就能反过来吃幽灵。",
    en = "Pac-Man: eat the dots, dodge the ghosts, and turn the tables with a power pellet.",
  },
  entry   = "main.lua",
  sidebar = { w = 18 },   -- 右侧栏：分数 / 生命 / 幽灵图例
  save    = true,         -- 需要存档空间（最高分）
  phos_api = 7,

  -- 卡带架展示用的像素图标（'.' 与空格透明）
  icon = {
    "bbbbbbb...b",
    "b.........b",
    "b.ooo.b.b.b",
    "b.owo.b...b",
    "b.ooo...p.b",
    "b.....b...b",
    "bbb.bbbbbbb",
  },
  icon_colors = {
    ["w"] = { 255, 255, 243 },
    ["o"] = { 255, 160, 71 },
    ["p"] = { 255, 89, 126 },
    ["b"] = { 96, 130, 241 },
  },
}
