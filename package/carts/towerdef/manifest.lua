-- manifest.lua —— 卡带身份证（CORE LINE / 磁芯防线）。字段规范见 docs/cart-format.md

return {
  colors = {
    black = {16, 27, 31}, white = {210, 232, 223}, gray = {156, 179, 173},
    dark_gray = {73, 103, 99}, red = {252, 115, 97}, green = {133, 219, 146},
    blue = {115, 168, 246}, yellow = {247, 205, 100}, cyan = {94, 221, 230},
    magenta = {231, 132, 177}, orange = {246, 156, 82}, purple = {177, 150, 219},
  },
  -- ─── 必填 ───────────────────────────────────────────────
  id = "towerdef",                    -- 唯一标识：同时是目录名、<id>.phos 与存档名
  name = { zh = "磁芯防线", en = "CORE LINE" },
  entry = "main.lua",

  -- ─── 建议填写 ───────────────────────────────────────────
  author = "PZA",
  version = "0.1.0",
  desc = {
    zh = "在网格上砌塔成迷宫、拉电供能，挡住 20 波扑向磁芯的敌人（可开无尽模式）；塔会挡路、也会被拆，电力超载全场降速。",
    en = "Build towers into a maze and power them to hold off 20 waves (endless mode optional). Towers block paths and can be torn down; overload cuts your fire rate.",
  },

  -- ─── 按需打开 ───────────────────────────────────────────
  sidebar = { w = 22 },               -- 右栏：波次/资源/塔型面板/选中塔详情/键位
  save = true,                        -- 最高波次、通关次数、最高分、偏好速度与难度

  -- 卡带架里的像素图标（'.' 与空格为透明）：一座炮塔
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

  -- 第三代墨迹 / 半格 / 独立底色、第二代图层（fx/hud 叠层）、第六代同屏多字号
  -- （顶部波次横幅用 scale=2）与第七代声明式观测（phos.observe）：声明 7，旧主机在卡带架上
  -- 就明确拒绝，而不是运行到那一行才失败。
  phos_api = 8,
}
