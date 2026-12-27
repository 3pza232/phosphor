-- Distances are board pixels. Simulation and trajectory preview share the same 3 px integrator.
local D = require("data")
local levels = require("gardens")
local S = require("stamps")
local R = {}
local function has(b, id) return b.one == id or b.two == id end
local function period(b, k) return D.types[k][3] + (b.diff == 1 and 1 or 0) end
function R.new(n, p)
  local b = {
    n = n,
    diff = p.diff,
    bee = p.bee,
    one = p.one,
    two = p.two,
    items = {},
    turn = 0,
    peak = 0,
    power = 3,
    angle = 0,
  }
  b.max = 6
    + math.min(3, D.zone(n) - 1)
    + (n % 10 == 0 and 2 or 0)
    + ({ 6, 0, -3 })[p.diff]
    + (has(b, 1) and 2 or 0)
  b.hp = b.max
  b.energy = has(b, 4) and 4 or 2
  local index = 0
  for _, v in ipairs(levels[n].items) do
    local x = p.diff == 3 and 480 - v.x or v.x
    if v.k == "bee" then
      b.x, b.y = x, v.y
    else
      local t = D.types[v.k]
      local cd = 0
      if t[2] > 0 then
        cd = math.max(1, period(b, v.k) - (index % 2) - (p.diff == 3 and 1 or 0))
        index = index + 1
      end
      table.insert(b.items, { k = v.k, x = x, y = v.y, hp = t[2], cd = cd })
    end
  end
  if b.diff == 3 then b.angle = math.pi end
  return b
end

function R.copy(b)
  local r = {}
  for k, v in pairs(b) do
    r[k] = v
  end
  r.items = {}
  for i, o in ipairs(b.items) do
    r.items[i] = { k = o.k, x = o.x, y = o.y, hp = o.hp, cd = o.cd }
  end
  return r
end
function R.count(b)
  local left, risk = 0, 0
  for _, o in ipairs(b.items) do
    if o.hp > 0 then
      left = left + 1
      if o.cd == 1 and o.k ~= "moth" then risk = risk + (o.k == "boss" and 2 or 1) end
    end
  end
  return left, math.min(3, risk)
end
function R.fire(b, skill)
  b.turn = b.turn + 1
  local s = {
    dx = math.cos(b.angle),
    dy = math.sin(b.angle),
    length = ({ 360, 570, 780 })[b.power] + (has(b, 2) and 135 or 0),
    hit = 0,
    walls = 0,
    steps = 0,
    skill = skill and b.energy >= 5 and b.bee or 0,
    contacts = {},
    thorns = {},
  }
  if s.skill > 0 then b.energy = 0 end
  if s.skill == 3 then b.hp = math.min(b.max, b.hp + 2) end
  return s
end

local function split(b, o)
  -- Prefer positions near the parent. Check free space including the ball.
  local count = 0
  for r = 24, 360, 18 do
    for i = 0, 15 do
      local a = i * math.pi / 8
      local x, y = math.floor(o.x + math.cos(a) * r), math.floor(o.y + math.sin(a) * r)
      if x >= 28 and x <= 452 and y >= 52 and y <= 324 and (x - b.x) ^ 2 + (y - b.y) ^ 2 > 26 ^ 2 then
        local free = true
        for _, v in ipairs(b.items) do
          if not v.dead and (x - v.x) ^ 2 + (y - v.y) ^ 2 < (D.types[v.k][4] + 13) ^ 2 then
            free = false
            break
          end
        end
        if free then
          table.insert(b.items, { k = "tiny", x = x, y = y, hp = 1, cd = period(b, "tiny") })
          count = count + 1
          if count == 2 then return end
        end
      end
    end
  end
end
local function damage(b, o, d, fx)
  o.hp = math.max(0, o.hp - d)
  if o.hp == 0 then
    o.dead = true
    if o.k == "slime" then split(b, o) end
  end
  if fx then fx(o.dead and "kill" or "hit", o.x, o.y) end
end

local function strike(b, s, o, fx)
  s.bank = s.walls >= 2 or s.bank
  s.flora = s.flower or s.flora
  s.timber = s.wood or s.timber
  s.portal = s.gate or s.portal
  s.nectar = s.honey or s.nectar
  s.hit = s.hit + 1
  b.peak = math.max(b.peak, s.hit)
  b.energy = math.min(5, b.energy + 1)
  local d = 1
  if has(b, 7) and s.walls >= 2 and not s.echo then
    d = d + 1
    s.echo = true
  end
  if has(b, 12) and s.hit == 1 and b.power == 1 then d = d + 1 end
  if has(b, 10) and s.hit == 3 then b.hp = math.min(b.max, b.hp + 2) end
  if has(b, 11) and s.hit == 2 then
    for _, v in ipairs(b.items) do
      if v.hp > 0 then v.cd = v.cd + 1 end
    end
  end
  if s.skill == 1 and s.hit == 1 then
    if fx then fx("wave", o.x, o.y) end
    for i = #b.items, 1, -1 do
      local v = b.items[i]
      if v ~= o and v.hp > 0 and (o.x - v.x) ^ 2 + (o.y - v.y) ^ 2 <= 82 ^ 2 then damage(b, v, 1, fx) end
    end
  end
  damage(b, o, d, fx)
  s.clear = R.count(b) == 0
end

local function touch(b, s, o, fx)
  local k = o.k
  if o.hp > 0 then
    strike(b, s, o, fx)
    return s.skill ~= 2
  elseif k == "honey" then
    s.honey = true
    o.dead = true
    b.hp = math.min(b.max, b.hp + (has(b, 6) and 4 or 2))
    if has(b, 6) then b.energy = math.min(5, b.energy + 2) end
    if fx then fx("heal", o.x, o.y) end
    return false
  elseif k == "gate" then
    s.gate = true
    for _, v in ipairs(b.items) do
      if v.k == "gate" and v ~= o then
        b.x, b.y = v.x, v.y
        s.contacts[v] = true
        if fx then fx("warp", v.x, v.y) end
        break
      end
    end
    return false
  elseif k == "flower" then
    s.flower = true
    s.length = s.length + 150
    if not s.bloom and has(b, 9) then
      b.hp = math.min(b.max, b.hp + 1)
      b.energy = math.min(5, b.energy + 1)
      s.bloom = true
    end
    if fx then fx("bumper", o.x, o.y) end
  elseif k == "wood" then
    s.wood = true
    o.dead = true
    if fx then fx("kill", o.x, o.y) end
    if has(b, 8) then s.length = s.length + 180 end
    return s.skill ~= 2 and not has(b, 8)
  elseif k == "thorn" and not s.thorns[o] then
    s.thorns[o] = true
    if has(b, 5) and not s.shield then
      s.shield = true
    else
      s.hurt = true
      b.hp = b.hp - 1
      if fx then fx("hurt", o.x, o.y) end
    end
  elseif fx then
    fx("wall", b.x, b.y)
  end
  return true
end

local function finish(b, s, fx)
  local attack, heal = 0, false
  for i = #b.items, 1, -1 do
    local o = b.items[i]
    if o.dead then
      table.remove(b.items, i)
    elseif o.hp > 0 and s.skill ~= 3 then
      o.cd = o.cd - 1
      if o.cd <= 0 then
        o.cd = period(b, o.k)
        if o.k == "moth" then
          heal = true
        else
          attack = attack + (o.k == "boss" and 2 or 1)
          if fx then fx("sting", o.x, o.y) end
        end
      end
    end
  end
  if heal then
    for _, o in ipairs(b.items) do
      if o.hp > 0 and o.hp < D.types[o.k][2] then
        o.hp = o.hp + 1
        if fx then fx("heal", o.x, o.y) end
      end
    end
  end
  s.loss = math.min(3, attack)
  b.hp = math.max(0, b.hp - s.loss)
  if s.loss > 0 and fx then fx("hurt", b.x, b.y) end
  s.hurt = s.hurt or s.loss > 0
  S.progress(b, s)
  if b.hp == 0 then return "lose" end
  if R.count(b) == 0 then return "win" end
  return "aim"
end

function R.step(b, s, fx)
  if b.diff == 3 then
    -- Crosswind rotates the velocity vector once per substep.
    local w = b.turn % 2 == 1 and 0.0016 or -0.0016
    s.dx, s.dy = s.dx * 0.99999872 - s.dy * w, s.dy * 0.99999872 + s.dx * w
  end
  b.x, b.y = b.x + s.dx * 3, b.y + s.dy * 3
  s.steps = s.steps + 1
  s.length = s.length - 3
  local edge = false
  if b.x < 30 or b.x > 450 then
    s.dx = -s.dx
    b.x = math.max(30, math.min(450, b.x))
    edge = true
  end
  if b.y < 54 or b.y > 322 then
    s.dy = -s.dy
    b.y = math.max(54, math.min(322, b.y))
    edge = true
  end
  if edge then
    s.walls = s.walls + 1
    if fx then fx("wall", b.x, b.y) end
  end
  for i = 1, #b.items do
    local o = b.items[i]
    if not o.dead then
      local dx, dy = b.x - o.x, b.y - o.y
      local r = 14 + D.types[o.k][4]
      local d = dx * dx + dy * dy
      if d > r * r then
        s.contacts[o] = nil
      elseif not s.contacts[o] then
        s.contacts[o] = true
        local dot = dx * s.dx + dy * s.dy
        if dot < 0 and touch(b, s, o, fx) then
          s.dx, s.dy = s.dx - 2 * dot * dx / d, s.dy - 2 * dot * dy / d
        end
      end
    end
  end
  -- Cap flower loops. Let a piercing shot coast out of a surviving target.
  if
    b.hp <= 0
    or s.clear
    or (s.length <= 0 or s.steps >= 490) and (s.skill ~= 2 or not next(s.contacts) or s.steps >= 515)
  then
    return finish(b, s, fx)
  end
end

function R.preview(b, skill)
  local c = R.copy(b)
  local s = R.fire(c, skill)
  local dots = {}
  local function mark(k, x, y)
    if (k == "hit" or k == "kill") and not dots.first then dots.first = { x, y } end
    if k == "warp" then dots.gate = { x, y } end
  end
  for i = 1, has(c, 3) and 175 or 100 do
    local done = R.step(c, s, mark)
    if i % 4 == 0 then dots[#dots + 1] = { c.x, c.y } end
    if done then break end
  end
  return dots
end
return R
