local A = {}
local hero = {
  "......wwww.....",
  ".....wwwwww....",
  "....waaaaaaw...",
  ".....ww..w.....",
  "aaaaaayyyyy....",
  "..aaaawwawwa...",
  "....aawwwwwa...",
  "...aawwaawww...",
  "...aaawwww.....",
  "..aaawwaww.....",
  ".aaaww...ww....",
  "...www...www...",
}
local beast = {
  ".y.......y.",
  ".yy.....yy.",
  ".ryrrrrryr.",
  "..rrryrrr..",
  "..wyrrryw..",
  "..rrrrrrr..",
  ".rrwwwwwrr.",
  "rrr.rrr.rrr",
  "wr.rrrrr.rw",
  "..rr...rr..",
  ".www...www.",
}
local archer = {
  ".....y.....",
  "....yyy....",
  "...rrrrr...",
  "..rryyrrr..",
  "...rrrrr...",
  "..yyrrryy..",
  ".y.rrrrr.y.",
  "y.rrrrrrr.y",
  "..ww...ww..",
}
local whale = {
  "y.........y",
  "ry.......yr",
  "rryy...yyrr",
  "wwrrrrrrrww",
  ".wyyrrryyw.",
  ".rrrwwwrrr.",
  "rrwrrrrrwrr",
  "w.wwwwwww.w",
  "..rr...rr..",
  ".yyy...yyy.",
}
local regent = {
  "y....y....y",
  "ry..yyy..yr",
  ".rrrrrrrrr.",
  "..wyyyyyw..",
  "y..rwwwr..y",
  "ryrrrrrrryr",
  ".yyrrwrryy.",
  "..rrwwwrr..",
  ".rrwwywwrr.",
  "rrryyyyyrrr",
}
local shapes = { beast, archer, beast, archer, whale, regent }
local function sprite(x, y, rows, scale, flip, flash)
  local C = phos.color
  local palette = { w = C.text, y = C.warning, a = C.accent, r = C.danger }
  for j, line in ipairs(rows) do
    for i = 1, #line do
      local c = palette[line:sub(i, i)]
      if c then
        local dx = flip and #line - i or i - 1
        for a = 0, scale - 1 do
          for b = 0, scale - 1 do
            local u = math.floor(2 * x + (dx - #line / 2) * scale + a)
            local v = math.floor(2 * y + (j - #rows - 1) * scale + b)
            if u >= 0 and u < 160 and v >= 0 and v < 90 then
              phos.screen.plot(u, v, flash and C.text or c)
            end
          end
        end
      end
    end
  end
end

function A.sky(t, stage, sun)
  local S, C = phos.screen, phos.color
  local hue = ({ C.warning, C.accent, C.muted, C.danger })[1 + (stage - 1) // 3]
  local bg = C.background
  local moon = C.mix(bg, hue, 0.72)
  for y = 6, 31 do
    local c = C.mix(bg, hue, 0.04 + 0.15 * (y - 6) / 25)
    S.back_rect(0, y, 80, 1, c)
    if math.abs(y - 14) <= 6 then
      local w = math.floor(math.sqrt(42 - (y - 14) ^ 2))
      S.back_rect((sun or 57) - w, y, 2 * w + 1, 1, moon)
    end
  end
  for layer = 1, 2 do
    local c = C.mix(bg, hue, layer == 1 and 0.30 or 0.16)
    for x = 0, 79 do
      local h =
        math.floor(3 + 3 * layer + math.sin(x * 0.29 + stage) * 2 + math.sin(x * 0.12 + layer * 4) * 3)
      S.back_rect(x, 32 - h, 1, h, c)
    end
  end
  local dark = C.mix(bg, C.text, 0.15)
  for i = 0, 3 do
    local x = 8 + stage % 4 * 4
    S.back_rect(x - 1, 10 + 4 * i, 3, 4, dark)
    S.back_rect(x - 3 - i, 11 + 4 * i, 7 + i * 2, 1, dark)
    S.back_rect(x, 12 + 4 * i, 1, 1, hue)
  end
  S.back_rect(0, 32, 80, 1, hue)
  for i = 1, 25 do
    local y = 7 + math.floor((i * 19 - t * 2) % 24)
    S.plot(math.floor((i * 37 + t * 4) % 160), 2 * y, hue)
  end
end

function A.hero(x, y, scale)
  sprite(x, y, hero, scale, false, false)
end
function A.battle(f)
  local S, C = phos.screen, phos.color
  if f.hazard then
    local h = f.hazard
    local x = math.max(0, math.min(68, math.floor(h.x) - 6))
    S.back_rect(x, 32, 12, 1, C.danger)
    S.print(x, 33, h.time < 0.35 and "^^^^^^^^^^^^" or "   !    !   ", C.danger)
  end
  for _, e in ipairs(f.foes) do
    local boss = e.kind >= 3
    local x = math.floor(e.x)
    sprite(e.x, 32, shapes[e.kind], boss and 2 or 1, e.x > f.x, e.flash > 0)
    local y = boss and 18 or 24
    if e.wait < 0.36 then
      S.print(x - 1, y, "!!", C.background, C.warning)
    end
    local w = boss and 10 or 5
    local left = math.max(0, math.min(80 - w, x - w // 2))
    S.back_rect(left, y + 1, w, 1, C.surface)
    S.back_rect(left, y + 1, math.ceil(w * e.hp / e.max), 1, C.danger)
  end
  local hx, hy = math.floor(f.x), math.floor(32 - f.y)
  S.back_rect(hx - 3, hy - 6, 7, 6, C.background)
  S.print(hx - 1, hy - 7, " V ", C.accent, C.background)
  sprite(f.x, 32 - f.y, hero, 1, f.dir < 0, f.hit > 0.35)
  if f.swing > 0.08 then
    for j = -5, 5 do
      local u = math.floor(f.x * 2 + f.dir * (18 - j * j * 0.29))
      if u >= 0 and u < 160 then
        S.plot(u, math.floor(57 - 2 * f.y + j), C.warning)
      end
    end
  end
  for _, b in ipairs(f.shots) do
    local x = math.max(0, math.min(77, math.floor(b.x) - 1))
    S.print(x, 30, b.damage and (b.v > 0 and ">>>" or "<<<") or "(*)", b.damage and C.accent or C.danger)
  end
end
return A
