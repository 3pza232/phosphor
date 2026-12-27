return {
  colors = {
    black = { 25, 29, 27 },
    white = { 239, 230, 201 },
    gray = { 166, 177, 156 },
    dark_gray = { 91, 112, 93 },
    red = { 245, 116, 88 },
    green = { 164, 211, 116 },
    blue = { 126, 174, 230 },
    yellow = { 241, 213, 112 },
    cyan = { 118, 216, 205 },
    magenta = { 218, 129, 162 },
    orange = { 246, 160, 84 },
    purple = { 180, 162, 220 },
  },
  id = "worms",
  name = { zh = "炮兵对战", en = "WORMS" },
  entry = "main.lua",

  author = "PZA",
  version = "0.3.0",
  desc = {
    zh = "炮兵对战：轮流开炮，把对面的虫子轰进海里；人机、同机或局域网都能打。",
    en = "Artillery duel: take turns firing to knock the other team into the sea - vs CPU, hot-seat, or LAN.",
  },

  sidebar = { w = 22 },

  save = false,

  icon = {
    ".......o.y.",
    "......ooy..",
    "...bbb..o..",
    "..bwwbb....",
    ".bwbbbbb...",
    ".bbbbbbb...",
    "..ppppp....",
  },
  icon_colors = {
    ["w"] = { 255, 255, 243 },
    ["o"] = { 255, 160, 71 },
    ["y"] = { 255, 224, 129 },
    ["p"] = { 255, 89, 126 },
    ["b"] = { 96, 130, 241 },
  },
  phos_api = 10,
}
