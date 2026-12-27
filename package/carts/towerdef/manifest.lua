return {
  colors = {
    black = { 16, 27, 31 },
    white = { 210, 232, 223 },
    gray = { 156, 179, 173 },
    dark_gray = { 73, 103, 99 },
    red = { 252, 115, 97 },
    green = { 133, 219, 146 },
    blue = { 115, 168, 246 },
    yellow = { 247, 205, 100 },
    cyan = { 94, 221, 230 },
    magenta = { 231, 132, 177 },
    orange = { 246, 156, 82 },
    purple = { 177, 150, 219 },
  },
  id = "towerdef",
  name = { zh = "磁芯防线", en = "CORE LINE" },
  entry = "main.lua",

  author = "PZA",
  version = "0.1.0",
  desc = {
    zh = "用炮塔把敌人引上远路，守住磁芯。电力不够时，所有塔都会变慢。",
    en = "Build towers into a maze and power them to hold off 20 waves (endless mode optional). Towers block paths and can be torn down; overload cuts your fire rate.",
  },

  sidebar = { w = 22 },
  save = true,

  icon = {
    "..p..p..p..",
    "..ccccccc..",
    "..cbbbbbc..",
    "...b.w.b...",
    "...b.o.b...",
    "..ccbbbcc..",
    ".bbbbbbbbb.",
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
