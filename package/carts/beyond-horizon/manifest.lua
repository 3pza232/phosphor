-- manifest.lua —— 《视界线外》卡带身份证。字段规范见 docs/cart-format.md
--
-- 回港窗口使用完整的 80 × 45 屏幕。
return {
  id      = "beyond-horizon",
  name    = { zh = "视界线外", en = "BEYOND THE HORIZON" },
  entry   = "main.lua",

  author  = "PHOSPHOR",
  version = "1.1.1",
  desc = {
    zh = "十八分钟后长望站坠入黑洞。修复天线，找回十二个从撤离名单上消失的孩子。",
    en = "Eighteen minutes to impact. Restore the antenna and find twelve missing children aboard Longview.",
  },

  save = true,

  -- 卡带架图标：黑洞 + 吸积环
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

  phos_api = 8,
}
