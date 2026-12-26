return {
  colors = {
    black = {14, 22, 40}, white = {225, 244, 255}, gray = {149, 177, 206},
    dark_gray = {64, 91, 124}, red = {255, 102, 136}, green = {134, 237, 171},
    blue = {113, 156, 255}, yellow = {255, 219, 107}, cyan = {94, 228, 237},
    magenta = {242, 140, 216}, orange = {255, 167, 100}, purple = {176, 153, 250},
  },
  id = "ballbattle",
  name = { zh = "球球大作战", en = "BLOB BATTLE" },
  author = "PZA",
  version = "1.0.0",
  desc = {
    zh = "追逐金色营养潮，冲刺、吸附或分裂扑击。两分钟争夺体格榜首，也可切换无尽生存。",
    en = "Chase golden blooms, dash or pull food. Lead the mass race at two minutes or play endless survival.",
  },
  entry = "main.lua",
  sidebar = { w = 20 },   -- 右栏：排行榜与存活时间
  save = true,            -- 最高体格记录
  phos_api = 8,

  icon = {
    ".......ooo.",
    "..ccc.oowo.",
    ".cwwcc.oo..",
    "cwccccb....",
    "ccccccb..p.",
    ".ccbbb..ppp",
    "..bbb....p.",
  },
  icon_colors = {
    ["w"] = { 255, 255, 243 },
    ["o"] = { 255, 160, 71 },
    ["p"] = { 255, 89, 126 },
    ["c"] = { 91, 239, 255 },
    ["b"] = { 96, 130, 241 },
  },
}
