local Icons = require("icons")
local G = require("game")
local function T(zh, en) return phos.lang.pick({ zh = zh, en = en }) end
local function label(pair) return T(pair[1], pair[2]) end
local function key(k) return "[" .. phos.input.key_name(k) .. "] " end
local fmt = string.format
local C, S = phos.color, phos.screen
local bg, fg, dim, a, y = C.background, C.text, C.muted, C.accent, C.warning
local function put(x, row, text, c, b) S.print(x, row, phos.text.fit(text, 80 - x), c or fg, b or bg) end
local function center(row, text, c) put(math.max(0, 40 - phos.text.width(text) // 2), row, text, c) end
local plate = C.surface
local rule = C.mix(bg, fg, 0.24)
local function box(x, row, w, h, c) S.fill(x, row, w, h, " ", c, c) end
local function title(x, row, text, c, b) S.print(x, row, text, c, b or bg, 2) end
local function dock(top, bottom)
  box(2, 38, 76, 1, rule)
  center(40, top, a)
  center(43, bottom or "", fg)
end
local function gauge(x, row, w, ratio, c)
  S.back_rect(x, row, w, 1, rule)
  local filled = math.min(w, math.ceil(w * ratio))
  if filled > 0 then S.back_rect(x, row, filled, 1, c) end
end
local function section(x, row, w, text)
  box(x, row, w, 1, rule)
  put(x, row, " " .. text .. " ", bg, a)
end
local function page(r, text)
  local p = r.p
  title(2, 1, text, y)
  put(32, 1, fmt("LV %02d", p.level), a)
  put(45, 1, fmt("XP  %d / %d", p.xp, G.need(p)), dim)
  gauge(45, 3, 32, p.xp / G.need(p), a)
  put(2, 4, fmt(T("旅程 %d   周目 %d", "SAVE %d   CYCLE %d"), r.active, p.cycle + 1), dim)
  box(2, 34, 76, 4, plate)
  for i, v in ipairs({ p.ore, p.core, p.points }) do
    local x = 4 + (i - 1) * 25
    Icons.draw(x, 34, i + 11, y, 1)
    put(
      x + 5,
      36,
      ({ T("矿砂", "ORE"), T("炉心", "CORES"), T("技能点", "POINTS") })[i] .. "  " .. v,
      fg,
      plate
    )
  end
end
return {
  put = put,
  center = center,
  box = box,
  title = title,
  section = section,
  dock = dock,
  gauge = gauge,
  page = page,
  key = key,
  T = T,
  label = label,
  rule = rule,
  plate = plate,
}
