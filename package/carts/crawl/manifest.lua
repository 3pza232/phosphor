return {
  colors = {
    black = { 11, 23, 26 },
    white = { 214, 237, 219 },
    gray = { 143, 169, 166 },
    dark_gray = { 72, 103, 97 },
    red = { 252, 116, 100 },
    green = { 155, 230, 121 },
    blue = { 124, 175, 245 },
    yellow = { 251, 214, 115 },
    cyan = { 96, 232, 208 },
    magenta = { 240, 123, 172 },
    orange = { 246, 155, 95 },
    purple = { 188, 145, 239 },
  },
  id = "crawl",
  name = { zh = "荧光地牢", en = "GLOW CRAWL" },
  entry = "main.lua",

  author = "PZA",
  version = "0.1.0",
  desc = {
    zh = "回合制 Roguelike：提一盏会熄灭的磷灯，下潜十层地牢，避怪夺宝，取回磷之心。",
    en = "Turn-based roguelike: carry a dying lantern down ten floors, dodge monsters, grab loot, claim the Phosphor Heart.",
  },

  sidebar = { w = 20 },

  save = true,

  icon = {
    "..bbbbbbb..",
    ".bcccccccb.",
    ".bc.....cb.",
    ".bc..o..cb.",
    ".bc.oyo.cb.",
    ".bc..p..cb.",
    "bbb..p..bbb",
  },
  icon_colors = {
    ["o"] = { 255, 160, 71 },
    ["y"] = { 255, 224, 129 },
    ["p"] = { 255, 89, 126 },
    ["c"] = { 91, 239, 255 },
    ["b"] = { 96, 130, 241 },
  },

  phos_api = 10,
}
