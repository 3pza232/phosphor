-- P-1 · 余电
local function strip(left, right)
  return "  " .. left .. string.rep(" ", 80 - #left - #right) .. right .. "  "
end

local rail = "  " .. string.rep("....  ....", 8)
return {
  screen = { x = 2, y = 3 },
  landscape = "wires",
  palette = "default",
  left = "    .   ", right = "    .   ",
  top = { rail, strip("PHOSPHOR  /  P-1", "CRT   80 x 45"), "" },
  bottom = { "", strip("PWR   +", "S/N  04-0173"), rail },
  colors = {
    frame  = { 82, 102, 82 },
    accent = { 230, 176, 91 },
    ui_fg  = { 203, 222, 186 },
    ui_bg  = { 10, 17, 14 },
    ui_dim = { 142, 167, 139 },
    panel  = { 36, 53, 41 },
  },
  ui = {
    glyphs = { h = "─", v = "│", tl = "┌", tr = "┐", bl = "└", br = "┘" },
  },
  lamps = {
    { x = 8, y = 49, color = { 235, 179, 92 }, period = 3.2 },
  },
}
