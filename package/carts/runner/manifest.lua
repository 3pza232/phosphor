-- manifest.lua —— RUNNER 卡带标签
return {
  colors = {
    black = {25, 23, 43}, white = {249, 232, 212}, gray = {186, 175, 204},
    dark_gray = {87, 77, 116}, red = {255, 120, 99}, green = {156, 221, 148},
    blue = {137, 163, 252}, yellow = {249, 209, 124}, cyan = {102, 208, 220},
    magenta = {249, 140, 178}, orange = {254, 160, 97}, purple = {181, 149, 237},
  },
  id      = "runner",
  name    = { zh = "跑酷", en = "RUNNER" },
  author  = "PZA",
  version = "1.0.0",
  -- 简介双语：卡带架按机器的界面语言取（只写字符串则中英同文）
  desc = {
    zh = "跑酷：跳过仙人掌、躲开翼龙，速度越来越快。",
    en = "Endless runner: jump the cacti, duck the pterodactyls, and keep speeding up.",
  },
  entry   = "main.lua",
  sidebar = { w = 18 },   -- 右侧栏：分数 / 速度 / 里程碑
  save    = true,         -- 需要存档空间（最高分）
  phos_api = 7,

  -- 卡带架展示用的像素图标（'.' 与空格透明）
  icon = {
    "......oo...",
    "......oo...",
    "..pppg.....",
    "....gggg...",
    "...bb..b...",
    "..b....b...",
    ".cc....cc..",
  },
  icon_colors = {
    ["o"] = { 255, 160, 71 },
    ["p"] = { 255, 89, 126 },
    ["c"] = { 91, 239, 255 },
    ["b"] = { 96, 130, 241 },
    ["g"] = { 102, 242, 158 },
  },
}
