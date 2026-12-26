-- manifest.lua —— SNAKE.EXE 卡带标签
return {
  colors = {
    black = {16, 28, 19}, white = {225, 239, 199}, gray = {167, 186, 149},
    dark_gray = {84, 108, 78}, red = {253, 119, 87}, green = {166, 233, 121},
    blue = {141, 174, 223}, yellow = {243, 219, 104}, cyan = {118, 216, 188},
    magenta = {231, 153, 176}, orange = {255, 158, 83}, purple = {176, 157, 218},
  },
  id      = "snake",
  name    = { zh = "贪吃蛇", en = "SNAKE" },
  author  = "PZA",
  version = "1.1.0",
  -- 简介双语：卡带架按机器的界面语言取（只写字符串则中英同文）
  desc = {
    zh = "贪吃蛇：控制蛇吃豆成长，别撞墙、别咬到自己；最高分自动存档。",
    en = "Snake: eat and grow without hitting the wall or yourself; your best score is saved.",
  },
  entry   = "main.lua",
  sidebar = { w = 18 },   -- 右侧栏：历史分数记录
  save    = true,         -- 需要存档空间（最高分记录）
  phos_api = 7,           -- 目标 API 世代（高于主机支持的会被拒绝加载）

  -- 卡带架展示用的像素图标（'.' 与空格透明）
  icon = {
    ".....gggg..",
    "....gggwg..",
    "....g.gggpp",
    ".gg.g......",
    "g.g.g...oo.",
    "g.ggg...op.",
    "g..........",
  },
  icon_colors = {
    ["w"] = { 255, 255, 243 },
    ["o"] = { 255, 160, 71 },
    ["p"] = { 255, 89, 126 },
    ["g"] = { 102, 242, 158 },
  },
}
