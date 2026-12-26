-- manifest.lua —— 康威生命游戏
-- name 是卡带架与侧栏显示的标题；id 建议与目录同名
return {
  colors = {
    black = {11, 24, 20}, white = {208, 234, 217}, gray = {148, 181, 165},
    dark_gray = {67, 100, 88}, red = {241, 126, 113}, green = {145, 223, 163},
    blue = {140, 181, 231}, yellow = {233, 215, 130}, cyan = {116, 219, 202},
    magenta = {215, 128, 162}, orange = {239, 171, 102}, purple = {184, 152, 212},
  },
  id = "life",
  name = { zh = "生命游戏", en = "LIFE" },
  version = "1.0.0",
  author = "PZA",
  desc = {
    zh = "生命游戏：细胞自动机沙盒，画出图案看它自行演化。",
    en = "Game of Life: a cellular-automaton sandbox - draw a pattern and watch it evolve.",
  },
  entry = "main.lua",
  sidebar = { w = 18 },
  phos_api = 7,
  icon = {
    "..g...g....",
    "...g.g.....",
    "..ggggg....",
    ".gg.g.gg...",
    "..ggggg....",
    "...g.g.....",
    "..g...g....",
  },
  icon_colors = {
    ["g"] = { 102, 242, 158 },
  },
}
