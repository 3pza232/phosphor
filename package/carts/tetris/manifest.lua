-- manifest.lua —— 俄罗斯方块
return {
  colors = {
    black = {18, 25, 42}, white = {230, 240, 254}, gray = {161, 178, 204},
    dark_gray = {66, 85, 118}, red = {247, 106, 112}, green = {141, 231, 149},
    blue = {112, 150, 248}, yellow = {247, 217, 103}, cyan = {85, 217, 235},
    magenta = {238, 133, 198}, orange = {248, 159, 80}, purple = {182, 148, 248},
  },
  id = "tetris",
  name = { zh = "俄罗斯方块", en = "TETRIS" },
  version = "1.0.0",
  author = "PZA",
  desc = {
    zh = "俄罗斯方块：方块落进井里，消满一行得分，堆得越高速度越快。",
    en = "Tetris: drop the shapes and clear full lines to score; it speeds up as the stack grows.",
  },
  entry = "main.lua",
  sidebar = { w = 18 },
  save = true,   -- 最高分存档

  -- 本卡带用了 phos.layer（第二代接口）：声明 2，旧主机在卡带架上就明确拒绝，
  -- 而不是运行到建层那一行才出错
  phos_api = 7,

  icon = {
    "..ccccc....",
    "......p....",
    ".....ppp...",
    "..oo...g...",
    "..oo..gg...",
    "..bb..gpp..",
    "...bbbb.pp.",
  },
  icon_colors = {
    ["o"] = { 255, 160, 71 },
    ["p"] = { 255, 89, 126 },
    ["c"] = { 91, 239, 255 },
    ["b"] = { 96, 130, 241 },
    ["g"] = { 102, 242, 158 },
  },
}
