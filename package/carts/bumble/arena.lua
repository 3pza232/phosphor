local D, P, R, L = require("data"), require("paint"), require("rules"), require("gardens")
local txt, mid, key = P.txt, P.mid, P.key
local function ring(c, x, y, r, col)
  local u, v = x + r, y
  for i = 1, 36 do
    local a = i * math.pi / 18
    local xx, yy = x + math.floor(r * math.cos(a)), y + math.floor(r * math.sin(a))
    c:line(u, v, xx, yy, col)
    u, v = xx, yy
  end
end
local function particles(g)
  local c = P.c
  for _, e in ipairs(g.effects) do
    local f = e.t / 0.45
    local col = ({ hurt = P.red, heal = P.mint, warp = P.lilac, sting = P.red, hit = P.white })[e.k] or P.gold
    if e.k == "wave" then
      ring(c, e.x, e.y, math.floor(82 * f), col)
    elseif e.k == "sting" then
      local x, y = e.x + (g.b.x - e.x) * f, e.y + (g.b.y - e.y) * f
      c:disc(math.floor(x), math.floor(y), 3, col)
    elseif g.options[3] then
      for j = 1, 9 do
        local r = 5 + f * (22 + j % 4 * 6)
        c:disc(
          math.floor(e.x + math.cos(j * 4.2) * r),
          math.floor(e.y + math.sin(j * 4.2) * r + f * f * 9),
          math.floor(3 - f * 3),
          col,
          1 - f
        )
      end
    end
  end
end
local digits = {
  "010110010010111",
  "111001111100111",
  "111001111001111",
  "101101111001001",
  "111100111001111",
  "111100111101111",
  "111001010010010",
  "111101111101111",
  "111101111001111",
}
local function units(g, b)
  local c = P.c
  local x, y = math.floor(b.x), math.floor(b.y)
  for _, o in ipairs(b.items) do
    if not o.dead then
      local r = D.types[o.k][4]
      c:disc(o.x, o.y + 4, r + 1, P.ink, 0.46)
      if o.hp > 0 and o.cd == 1 then
        c:glow(o.x, o.y, 34, P.red, 0.64)
        ring(c, o.x, o.y, r + 3, P.red)
      elseif o.k == "gate" or o.k == "honey" then
        c:glow(o.x, o.y, 30, o.k == "gate" and P.lilac or P.gold, 0.55)
      end
      P.sprite(o.k == "tiny" and 16 or D.types[o.k][1], o.x, o.y)
      if o.hp > 0 then
        local u, v = o.x + r - 3, o.y + r - 4
        c:disc(u, v, 7, P.ink)
        c:disc(u, v, 6, o.cd == 1 and P.red or P.white)
        local d = digits[math.min(9, o.cd)]
        for j = 0, 14 do
          if d:byte(j + 1) == 49 then c:rect(u - 3 + j % 3 * 2, v - 5 + j // 3 * 2, 2, 2, P.ink) end
        end
        if D.types[o.k][2] > 1 then
          for i = 1, D.types[o.k][2] do
            local a = o.x + (i - 1) * 7 - D.types[o.k][2] * 3
            c:rect(a - 1, o.y - r - 5, 7, 5, P.ink)
            c:rect(a, o.y - r - 4, 5, 3, i <= o.hp and P.red or P.jade)
          end
        end
      end
    end
  end
  local col = g.skill and P.mint or P.gold
  for i, t in ipairs(g.trail) do
    c:disc(math.floor(t[1]), math.floor(t[2]), 13 - i, col, 0.55 - i * 0.05)
  end
  if g.mode == "aim" then
    for i, t in ipairs(g.dots) do
      local u, v = math.floor(t[1]), math.floor(t[2])
      c:disc(u, v, 3, P.ink, 0.65)
      c:disc(u, v, 2, (i - math.floor(g.clock * 12)) % 6 == 0 and P.white or col)
    end
    local first = g.dots.first
    if first then
      for j = 0, 3 do
        local u, v = first[1] + (j % 2 == 0 and -19 or 19), first[2] + (j < 2 and -19 or 19)
        c:line(u, v, u + (j % 2 == 0 and 6 or -6), v, P.gold)
        c:line(u, v, u, v + (j < 2 and 6 or -6), P.gold)
      end
    end
    local gate = g.dots.gate
    if gate then ring(c, gate[1], gate[2], 19, P.lilac) end
    ring(c, x, y, 19, col)
    P.star(x + math.floor(26 * math.cos(b.angle)), y + math.floor(26 * math.sin(b.angle)), 6, P.white)
  end
  c:disc(x, y + 4, 15, P.ink, 0.45)
  P.sprite(P.hero(b.bee), x, y, (g.mode == "fly" and g.shot.dx or math.cos(b.angle)) > 0)
  particles(g)
end
return function(g)
  local c, b = P.c, g.b
  local z = D.zone(b.n)
  local left, risk = R.count(b)
  local level = L[b.n]
  c:clear(P.ink)
  c:blit(P.tables[z], 8, 32)
  txt(2, 1, string.format("%02d  %s", b.n, D.regions[z]), P.gold)
  txt(18, 1, level.name)
  txt(
    36,
    1,
    b.route and "接力 " .. (g.endAge and g.endAge > 0 and g.finalIndex or g.p.run.index) or D.modes[b.diff],
    P.dim
  )
  txt(47, 1, "目标 " .. level.par .. " 杆", P.mint)
  units(g, b)
  P.box(60, 1, 19, 40, P.pine)
  txt(62, 3, "体力   " .. b.hp .. "/" .. b.max)
  for i = 1, b.max do
    local w = 120 // b.max
    c:rect(496 + (i - 1) * w, 42, w - 1, 7, i <= b.hp and P.red or P.jade)
  end
  txt(62, 8, "已打   " .. b.turn .. " 杆")
  txt(62, 10, "剩虫   " .. left .. " 只")
  txt(
    62,
    12,
    "预警   " .. ((risk == 0 or g.skill and b.bee == 3) and "无" or "-" .. risk),
    risk > 0 and P.red or P.dim
  )
  c:rect(496, 117, 120, 1, P.line)
  P.icon(P.hero(b.bee), 516, 148)
  txt(68, 17, D.bees[b.bee][1], P.gold)
  txt(68, 19, D.bees[b.bee][2])
  for i = 1, 5 do
    c:rect(496 + (i - 1) * 24, 177, 21, 6, i <= b.energy and P.mint or P.jade)
  end
  txt(
    62,
    24,
    g.skill and "技能已选" or b.energy == 5 and "技能就绪" or "充能   " .. b.energy .. "/5",
    P.mint
  )
  txt(62, 27, "力度   " .. ({ "轻", "中", "重" })[b.power])
  for i = 1, 3 do
    c:rect(496 + (i - 1) * 40, 232, 37, 5, i <= b.power and P.gold or P.jade)
  end
  txt(62, 32, D.gear[b.one][1] .. " / " .. D.gear[b.two][1], P.dim)
  if g.shot then
    txt(62, 35, "连击   " .. g.shot.hit, P.gold)
    local wind = b.diff == 3 and (b.turn % 2 == 0 and "下杆顺时针" or "下杆逆时针")
    txt(62, 38, g.mode == "fly" and "飞行中" or wind or "虫群伤害 " .. g.shot.loss, P.dim)
  else
    txt(62, 35, b.diff == 3 and "本杆顺时针" or "撞光所有虫", P.gold)
    txt(62, 38, "红圈即将行动", P.dim)
  end
  if g.endAge and g.endAge > 0 then
    P.footer(b.hp > 0 and "清 台" or "体力耗尽")
  elseif g.mode == "aim" then
    P.footer(
      "左右转向  上下力度  "
        .. key("y")
        .. " 换目标  "
        .. key("x")
        .. " 技能  "
        .. key("a")
        .. " 发射  "
        .. key("start")
        .. " 暂停"
    )
  else
    P.footer("按住 " .. key("a") .. " 加快飞行     " .. key("start") .. " 暂停")
  end
end
