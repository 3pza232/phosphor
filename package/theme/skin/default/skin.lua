-- P-1 · 夜航
local function strip(left, right)
  return "  " .. left .. string.rep(" ", 80 - #left - #right) .. right .. "  "
end

local rail = "  " .. string.rep("....  ....", 8)
return {
  screen = { x = 2, y = 3 },
  palette = "default",
  left = "    .   ", right = "    .   ",
  top = { rail, strip("/// PHOSPHOR", "P-1   /   CRT"), "" },
  bottom = { "", strip("PWR   +", "///   ///   ///"), rail },
  colors = {
    frame  = { 92, 135, 169 },
    accent = { 90, 249, 211 },
    ui_fg  = { 234, 246, 255 },
    ui_bg  = { 10, 15, 31 },
    ui_dim = { 152, 179, 207 },
    panel  = { 29, 55, 79 },
  },
  ui = {
    glyphs = { h = "─", v = "│", tl = "┌", tr = "┐", bl = "└", br = "┘" },
  },
  lamps = {
    { x = 8, y = 49, color = { 90, 249, 211 }, period = 3.2 },
  },
}
