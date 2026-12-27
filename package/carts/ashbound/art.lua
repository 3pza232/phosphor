local G = require("game")
local sky = require("scene")
local A = {}
local world, frame, labels, portrait

function A.init()
  world, frame = phos.gfx.canvas(640,360), phos.gfx.canvas(640,360)
  phos.layer.create("world")
  phos.layer.create("marks",{z=2})
  labels = phos.ui.region(0,0,80,45,{layer="marks"})
end

function A.sky(t,stage,sun)
  portrait = sun ~= nil
  sky(world,t,stage,sun)
end

local function present()
  frame:clear()
  local top = portrait and 40 or 56
  frame:blit(world,0,top,{x=0,y=top,w=portrait and 336 or 640,h=272-top})
  frame:present("world")
end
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
local function dot4(x,y,c)
  world:rect(x*4,y*4,4,4,c)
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

-- 角色坐标是脚底中心，批绘精灵从左上角的半格坐标起笔。
local function sprite(x, y, rows, scale, flip, flash, colors)
  local u = math.floor(2 * x - #rows[1] * scale / 2)
  local v = math.floor(2 * y - #rows * scale)
  local size = scale*4
  for i,row in ipairs(rows) do
    for j=1,#row do
      local c = colors[row:sub(j,j)]
      if c then
        local px, py = u*4+(flip and #row-j or j-1)*size, v*4+(i-1)*size
        world:rect(px,py,size,size,flash and colors.w or c)
        if scale>1 and not flash then
          world:rect(px,py,size,1,colors.w,.19)
          world:rect(px,py+size-2,size,2,colors.b,.23)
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
        dot4(u + i, v + j, c)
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
  present()
end

function A.battle(f)
  local C = phos.color
  local colors = palette()
  local function mark(x, y, text, c)
    local left = math.max(0, math.min(80 - #text, math.floor(x - #text / 2)))
    for i = 1, #text do
      labels:put(left + i - 1, y, text:sub(i, i), c)
    end
  end
  if f.hazard then
    local h = f.hazard
    local x = math.max(0, math.min(68, math.floor(h.x) - 6))
    world:rect(x*8,256,96,4,C.danger)
    world:glow(x*8+48,256,64,C.danger,1-h.time)
    for i = 0, 11 do
      local v = math.floor((0.8 - h.time) * 9) + i % 3
      dot4(2 * (x + i), 63 - v, C.warning)
      dot4(2 * (x + i), 64 - v, C.danger)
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
      world:rect(left*8,y*8+8,w*8,3,C.surface)
      world:rect(left*8,y*8+8,math.ceil(w*8*e.hp/e.max),3,C.danger)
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
      dot4(u - dx, v - 3 - i % 9, i % 3 == 0 and C.accent or colors.m)
    end
  end
  if f.quenched>0 then world:glow(u*4,v*4,96,C.accent,f.quenched*1.5) end
  if f.guard > 0 or f.riposte > 0 then
    for j = 0, 42 do
      local angle = j * math.pi / 21 + f.clock
      if f.guard > 0 or j % 3 == 0 then
        dot4(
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
        dot4(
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
        dot4(u + i * (radius + j // 3), v - 1 - j, C.warning)
        dot4(u + i * (radius + j), v - 1 - j // 3, C.text)
      end
    end
  end
  for _, b in ipairs(f.shots) do
    local bx = math.floor(b.x * 2)
    local dir = b.v > 0 and 1 or -1
    world:glow(bx*4,240,29,b.damage and C.accent or C.danger,.56)
    if b.damage then
      for j = -6, 4 do
        dot4(bx - j * j // 8 * dir, 59 + j, C.accent)
        dot4(bx - (1 + j * j // 8) * dir, 59 + j, C.text)
      end
    else
      for j = -2, 2 do
        dot4(bx + j, 60, C.danger)
        dot4(bx, 60 + j, C.warning)
      end
      dot4(bx, 60, C.text)
      dot4(bx - dir * 4, 60, C.danger)
    end
  end
  present()
end
return A
