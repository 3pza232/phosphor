return {
  colors = {
    black = { 14, 25, 37 },
    white = { 215, 237, 240 },
    gray = { 152, 175, 190 },
    dark_gray = { 73, 103, 124 },
    red = { 255, 117, 106 },
    green = { 121, 207, 155 },
    blue = { 117, 171, 237 },
    yellow = { 243, 212, 124 },
    cyan = { 100, 211, 217 },
    magenta = { 224, 124, 154 },
    orange = { 247, 165, 99 },
    purple = { 172, 152, 217 },
  },
  id = "beyond-horizon",
  name = { zh = "视界线外", en = "BEYOND THE HORIZON" },
  entry = "main.lua",

  author = "PHOSPHOR",
  version = "1.1.1",
  desc = {
    zh = "撤离名单上，十二个孩子都已登船。为什么冷冻泵还在转？",
    en = "Twelve children are listed as evacuated. Why are the cryopumps still running?",
  },

  save = true,

  icon = {
    ".....p....w",
    "..w.poo....",
    "...p.wwp...",
    ".pppwwwwpp.",
    "...b.wwb...",
    "....bcb..w.",
    ".w...b.....",
  },
  icon_colors = {
    ["w"] = { 255, 255, 243 },
    ["o"] = { 255, 160, 71 },
    ["p"] = { 255, 89, 126 },
    ["c"] = { 91, 239, 255 },
    ["b"] = { 96, 130, 241 },
  },

  phos_api = 10,
}
