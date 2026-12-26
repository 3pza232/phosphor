return {
  colors = {
    black = {32, 25, 18}, white = {243, 224, 180}, gray = {188, 166, 129},
    dark_gray = {128, 105, 74}, red = {240, 112, 81}, green = {153, 187, 128},
    blue = {134, 179, 204}, yellow = {248, 207, 112}, cyan = {140, 205, 193},
    magenta = {208, 125, 140}, orange = {229, 153, 71}, purple = {185, 154, 204},
  },
  id = "xiangqi",
  name = { zh = "中国象棋", en = "CHINESE CHESS" },
  author = "PZA",
  version = "1.0.0",
  desc = {
    zh = "中国象棋：人机对弈，完整走法与将军判定；吃光对方或将死即胜。",
    en = "Chinese Chess (Xiangqi): full rules and check detection, play against the machine.",
  },
  entry = "main.lua",
  sidebar = { w = 26 },   -- 右栏：棋谱、吃子与键位提示
  save = false,           -- 无存档（不声明 save 就不用它）
  phos_api = 7,           -- 用到 phos.screen.back（独立底色，世代 3）

  icon = {
    "...ooooo...",
    "..oyyyyyo..",
    ".oypppppyo.",
    ".oyyypyyyo.",
    ".oypppppyo.",
    "..oyyyyyo..",
    "...ooooo...",
  },
  icon_colors = {
    ["o"] = { 255, 160, 71 },
    ["y"] = { 255, 224, 129 },
    ["p"] = { 255, 89, 126 },
  },
}
