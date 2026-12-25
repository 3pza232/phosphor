return {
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
