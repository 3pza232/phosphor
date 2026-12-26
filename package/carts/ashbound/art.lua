local G = require("game")
local A = { sky = require("scene").draw }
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
local breaker = {
  "...y.....y...",
  "y..yyrrryy..y",
  "ry.rryyyrr.yr",
  ".rywwbbbwwyr.",
  "..rryybyyrr..",
  ".yyrrwwrryy..",
  "yrrryyyrrryy.",
  "wwrwwrrwwrwww",
  ".wrrryyyrr.w.",
  "..bbrryrrbb..",
  ".rrr.....rrr.",
  "wwww.....wwww",
}
local gale = {
  "......y...ww.",
  ".....yyy...ww",
  "....yywyy...w",
  "...ryybwyr..y",
  "....rwwrr...y",
  ".rryyrryyy..y",
  "yyr.wwyyyyyyw",
  "..r.rrrrr...y",
  ".rrryyyrrr..y",
  "yrrrwwbrrry.w",
  ".rrw...wrr.ww",
  "ww.......www.",
}
local shapes = { beast, archer, breaker, gale, whale, regent }
-- 按实际覆盖的像素合成。空白位保留远景，重叠的角色按绘制顺序遮挡。
local quadrants = {}
local function pixel(u, v, c)
  if not c or u < 0 or u >= 160 or v < 0 or v >= 90 then
    return
  end
  local k = (v // 2) * 80 + u // 2
  local cell = quadrants[k]
  if not cell then
    cell = {}
    quadrants[k] = cell
  end
  cell[1 + u % 2 + 2 * (v % 2)] = c
end

local glyph = {}
local function flush()
  local S = phos.screen
  for k, cell in pairs(quadrants) do
    for i = 1, 4 do
      local color = cell[i]
      if color then
        local bits = 1 << (i - 1)
        for j = i + 1, 4 do
          if cell[j] == color then
            cell[j] = nil
            bits = bits | (1 << (j - 1))
          end
        end
        glyph[bits] = glyph[bits] or S.quadrant(bits)
        S.blend(k % 80, k // 80, glyph[bits], color)
      end
    end
    quadrants[k] = nil
  end
end
local function palette()
  local C = phos.color
  return {
    w = C.text,
    b = C.mix(C.background, C.text, 0.06),
    y = C.warning,
    a = C.accent,
    r = C.danger,
    m = C.mix(C.background, C.accent, 0.53),
    s = C.mix(C.background, C.warning, 0.58),
  }
end

local function sprite(x, y, rows, scale, flip, flash, colors)
  for j, line in ipairs(rows) do
    for i = 1, #line do
      local c = colors[line:sub(i, i)]
      if c then
        local dx = flip and #line - i or i - 1
        local u = math.floor(2 * x + (dx - #line / 2) * scale)
        local v = math.floor(2 * y + (j - #rows - 1) * scale)
        for a = 0, scale - 1 do
          for b = 0, scale - 1 do
            pixel(u + a, v + b, flash and colors.w or c)
          end
        end
      end
    end
  end
end

local legs = {
  { "....mm..bb....", "....ab..mm....", "...bb...bbb...", "..www...wwww.." },
  { "....mmm.bb....", "..mma...bmm...", "..wb.....bbb..", ".ww.......www." },
  { ".....mmaab....", "......bam.....", "......mbb.....", ".....wwwww...." },
  { "....mm...bb...", "...am...bmm...", "..bb...bb.....", ".www..www....." },
}

local function player(x, y, scale, t, dir, pose, flash, colors)
  local right = dir > 0
  local function dot(dx, dy, c)
    local u = math.floor(x * 2 + dir * dx * scale)
    local v = math.floor(y * 2 - dy * scale)
    for j = 0, scale - 1 do
      for i = 0, scale - 1 do
        pixel(u + i, v + j, c)
      end
    end
  end
  -- 风中围巾
  for i = 1, 10 do
    local h = 10 + math.floor(1.4 * math.sin(t * 6 - i * 0.58))
    dot(-i, h, colors.y)
    if i < 8 then
      dot(-i, h + 1, colors.s)
    end
  end
  local body = {
    "......yy......",
    ".....syyy.....",
    "...ssyyywww...",
    ".ssyyyyyywwww.",
    "bbbbbbbbbbbbbb",
    "....bbbbbwb...",
    "....mbbbybb...",
    "...ayyyyyy....",
    "..mmaawwabb...",
    "..maawaa.yb...",
    ".bmmmaaa.bb...",
    "..bbsyyysbb...",
    ".mmaabbbmaa...",
    "maaamb.bbmaa..",
  }
  if pose == "cut" then
    body[9] = "...aayyyyaaaaw"
    body[10] = "...mmawwm.bbb."
  elseif pose == "guard" then
    body[9] = "..maawwawaw..."
    body[10] = "..bbammmww...."
  end
  sprite(x, y - 2 * scale, body, scale, not right, flash, colors)
  local stride = pose == "jump" and 4 or pose == "run" and (2 + math.floor(t * 11) % 2) or 1
  sprite(x, y, legs[stride], scale, not right, flash, colors)
  for j = 0, 9 do
    if pose == "cut" then
      dot(6 + j, 9 + j // 4, colors.w)
    elseif pose == "guard" then
      dot(5 + j // 3, 6 + j, colors.w)
    elseif pose == "dive" then
      dot(4, 10 - j, colors.w)
    else
      dot(3 + j, 6 + j // 2, colors.w)
    end
  end
end

function A.hero(x, y, scale, t)
  player(x, y, scale, t or 0, 1, "idle", false, palette())
  flush()
end

function A.battle(f)
  local S, C = phos.screen, phos.color
  local colors = palette()
  local function mark(x, y, text, c)
    local left = math.max(0, math.min(80 - #text, math.floor(x - #text / 2)))
    for i = 1, #text do
      S.blend(left + i - 1, y, text:sub(i, i), c)
    end
  end
  if f.hazard then
    local h = f.hazard
    local x = math.max(0, math.min(68, math.floor(h.x) - 6))
    S.back_rect(x, 32, 12, 1, C.danger)
    for i = 0, 11 do
      local v = math.floor((0.8 - h.time) * 9) + i % 3
      pixel(2 * (x + i), 63 - v, C.warning)
      pixel(2 * (x + i), 64 - v, C.danger)
    end
  end
  for _, e in ipairs(f.foes) do
    local boss = e.kind >= 3
    local x = math.floor(e.x)
    local lift = (e.kind % 2 == 0 and math.sin(f.clock * 4 + e.x * 0.1) * 0.6 - 0.6 or 0)
    sprite(e.x, 32 + lift, shapes[e.kind], boss and 2 or 1, e.x > f.x, e.flash > 0.045, colors)
    local y = boss and 16 or 24
    local w = boss and 10 or 5
    local left = math.max(0, math.min(80 - w, x - w // 2))
    if (e.stun or 0) > 0 then
      mark(x, y, "***", C.accent)
    elseif e.wait < 0.36 then
      mark(x, y, e.wait < 0.2 and "!!!" or "!", e.wait < 0.2 and C.danger or C.warning)
    end
    if not boss then
      S.back_rect(left, y + 1, w, 1, C.surface)
      S.back_rect(left, y + 1, math.ceil(w * e.hp / e.max), 1, C.danger)
    end
    if (e.numberTime or 0) > 0 then
      mark(x, y - 3 + math.floor(e.numberTime * 6), "-" .. e.hitValue, C.text)
    end
  end
  local x, y = f.x, 32 - f.y
  local u, v = math.floor(x * 2), math.floor(y * 2)
  local pose = f.diving and "dive"
    or f.guard > 0 and "guard"
    or f.swing > 0.08 and "cut"
    or f.y > 0 and "jump"
    or f.move ~= 0 and "run"
    or "idle"
  if f.dashTrail > 0 then
    for i = 1, 22 do
      local dx = math.floor((x - f.dashFrom) * i / 11)
      pixel(u - dx, v - 3 - i % 9, i % 3 == 0 and C.accent or colors.m)
    end
  end
  if f.guard > 0 or f.riposte > 0 then
    for j = 0, 42 do
      local angle = j * math.pi / 21 + f.clock
      if f.guard > 0 or j % 3 == 0 then
        pixel(
          u + math.floor(11 * math.cos(angle)),
          v - 9 + math.floor(10 * math.sin(angle)),
          f.guard > 0 and C.accent or C.warning
        )
      end
    end
  end
  player(x, y, 1, f.clock, f.dir, pose, f.hit > 0.48, colors)
  if f.swing > 0.08 then
    local phase = 1 - f.swing / G.skillValue[3](f.skill[3])
    for j = 0, 21 do
      local angle = -1.25 + phase * 2.6 + j * 0.055
      if f.combo % 2 == 0 then
        angle = -angle
      end
      for radius = 18, 19 do
        pixel(
          u + math.floor(f.dir * radius * math.cos(angle)),
          v - 9 + math.floor(12 * math.sin(angle)),
          j < 6 and colors.m or f.combo == 3 and C.warning or C.accent
        )
      end
    end
  end
  if f.impact > 0 or f.counterFlash > 0 then
    local radius = math.floor(24 - 68 * math.max(f.impact, f.counterFlash))
    for i = -1, 1, 2 do
      for j = 0, 10 do
        pixel(u + i * (radius + j // 3), v - 1 - j, C.warning)
        pixel(u + i * (radius + j), v - 1 - j // 3, C.text)
      end
    end
  end
  for _, b in ipairs(f.shots) do
    local bx = math.floor(b.x * 2)
    local dir = b.v > 0 and 1 or -1
    if b.damage then
      for j = -6, 4 do
        pixel(bx - j * j // 8 * dir, 59 + j, C.accent)
        pixel(bx - (1 + j * j // 8) * dir, 59 + j, C.text)
      end
    else
      for j = -2, 2 do
        pixel(bx + j, 60, C.danger)
        pixel(bx, 60 + j, C.warning)
      end
      pixel(bx, 60, C.text)
      pixel(bx - dir * 4, 60, C.danger)
    end
  end
  flush()
end
return A
