return {
  id = "ballbattle",
  name = { zh = "球球大作战", en = "BLOB BATTLE" },
  author = "PZA",
  version = "1.0.0",
  desc = {
    zh = "球球大作战：吃掉食物与小球长大，别被更大的球吞掉；活到最后就是最强。",
    en = "Blob Battle: eat pellets and smaller blobs to grow. Don't get swallowed. Last one standing wins.",
  },
  entry = "main.lua",
  sidebar = { w = 20 },   -- 右栏：排行榜与存活时间
  save = true,            -- 最高体格记录
  phos_api = 7,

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
