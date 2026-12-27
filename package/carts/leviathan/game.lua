local City = require("city")
local Interceptor = require("interceptor")
local Game = { cost = 60, range = 65, radius = 7 }
local sin, cos, min, max, sqrt = math.sin, math.cos, math.min, math.max, math.sqrt
local function distance(a, b) return sqrt((a.x - b.x) ^ 2 + (a.z - b.z) ^ 2) end

local function enter(g, stage, random)
  g.stage, g.mode, g.time = stage, "play", 0
  g.buildings, g.targets = City.build(stage, random)
  g.remaining = #g.targets
  g.x, g.z, g.yaw, g.walk = 0, -45, 0, 0
  g.strikes, g.chunks, g.events = {}, {}, {}
  g.salvo, g.nextStrike = 0, 3.5
  g.swing, g.dash, g.cool, g.hurt, g.shake, g.chain, g.combo, g.comboTime = 0, 0, 0, 0, 0, 0, 0, 0
  g.jet, g.scramble, g.beam, g.intercept = nil, 2.5, nil, 0
  g.choice = 1
end

function Game.new(random)
  local g = { hp = 100, max = 100, power = 20, score = 0, damage = 1, ruins = 0, bestCombo = 0 }
  enter(g, 1, random)
  g.mode = "title"
  return g
end

function Game.nearest(g)
  local target, dist = nil, math.huge
  for _, b in ipairs(g.targets) do
    local d = distance(g, b)
    if b.hp > 0 and not b.shield and d < dist then
      target, dist = b, d
    end
  end
  return target, dist
end

local function burst(g, b)
  for i = 1, 12 do
    local a = i * 2.4 + g.time
    local v = 3 + i % 5
    local debris = {
      x = b.x,
      z = b.z,
      y = b.h * (0.3 + 0.05 * i),
      vx = sin(a) * v,
      vz = cos(a) * v,
      vy = 3 + i % 4,
      size = 0.32 + i % 4 * 0.36,
    }
    g.chunks[#g.chunks + 1] = debris
  end
end

local function hit(g, b, power, fromBeam)
  if b.hp <= 0 or b.shield then return end
  b.hp = max(0, b.hp - power * g.damage)
  b.flash = 0.12
  g.events.hit = true
  g.shake = max(g.shake, 0.09)
  if not fromBeam then g.power = min(100, g.power + 4) end
  if b.hp > 0 then return end
  g.events.crash = true
  g.shake = 0.28
  g.ruins = g.ruins + 1
  g.combo = g.combo + 1
  g.comboTime = 4
  g.bestCombo = max(g.bestCombo, g.combo)
  g.score = g.score + min(5, g.combo) * (b.kind == "block" and 100 or 500)
  g.power = min(100, g.power + (fromBeam and 6 or 16))
  g.hp = min(g.max, g.hp + 3)
  b.fall = 1
  burst(g, b)
  if b.kind == "block" then return end
  g.remaining = g.remaining - 1
  if g.remaining == 1 and g.targets[#g.targets].shield then
    g.targets[#g.targets].shield = false
    g.events.open = true
    g.nextStrike = 0.6
  end
end

local function attack(g, input)
  if input.beam and g.power >= Game.cost and not g.beam then
    g.power = g.power - Game.cost
    g.beam = { x = g.x, z = g.z, yaw = g.yaw, life = 0.42 }
    g.events.beam = true
    local sx, sz = sin(g.yaw), cos(g.yaw)
    for _, b in ipairs(g.buildings) do
      local x, z = b.x - g.x, b.z - g.z
      local d = x * sx + z * sz
      if d > 0 and d < Game.range and math.abs(x * sz - z * sx) < b.w / 2 + 2 then hit(g, b, 110, true) end
    end
  end
  if input.claw and g.swing <= 0 then
    g.chain = g.chain % 3 + 1
    g.swing = 0.44
    g.events.claw = true
    for _, b in ipairs(g.buildings) do
      local forward = (b.x - g.x) * sin(g.yaw) + (b.z - g.z) * cos(g.yaw)
      if distance(g, b) < b.w * 0.5 + 6 and (forward > 0 or g.chain == 3) then
        hit(g, b, g.chain == 3 and 85 or 48)
      end
    end
  end
end

local function move(g, dt, input)
  local target = Game.nearest(g)
  if input.lock and target then
    local angle = math.atan(target.x - g.x, target.z - g.z) - g.yaw
    local rate = dt * 5
    g.yaw = g.yaw + max(-rate, min(rate, math.atan(sin(angle), cos(angle))))
  else
    g.yaw = g.yaw + input.turn * dt * 2.1
  end
  if input.rush and g.cool <= 0 then
    g.dash, g.cool = 0.45, 2.4
    g.events.rush = true
  end
  local speed = g.dash > 0 and 39 or input.forward * 12
  local function bound(x) return min(City.limit, max(-City.limit, x)) end
  local x, z = bound(g.x + sin(g.yaw) * speed * dt), bound(g.z + cos(g.yaw) * speed * dt)
  for _, b in ipairs(g.buildings) do
    if b.hp > 0 then
      local r = b.w / 2 + 1.8
      local dx, dz = x - b.x, z - b.z
      if math.abs(dx) < r and math.abs(dz) < r then
        if g.dash > 0 then
          hit(g, b, 100)
          if b.hp > 0 then g.dash = 0 end
        end
        if b.hp > 0 then
          if math.abs(dx) > math.abs(dz) then
            x = b.x + (dx > 0 and r or -r)
          else
            z = b.z + (dz > 0 and r or -r)
          end
        end
      end
    end
  end
  local old = g.walk
  g.walk = g.walk + sqrt((g.x - x) ^ 2 + (g.z - z) ^ 2) * 0.6
  if old // math.pi ~= g.walk // math.pi then g.events.step = true end
  g.x, g.z = bound(x), bound(z)
end

local function bombard(g, dt)
  g.nextStrike = g.nextStrike - dt
  if g.nextStrike <= 0 then
    local boss = g.stage == 3 and g.remaining == 1
    g.salvo = g.salvo + 1
    g.nextStrike = boss and 1.55 or 3.6 - g.stage * 0.52
    local function mark(dx, dz) g.strikes[#g.strikes + 1] = { x = g.x + dx, z = g.z + dz, t = 1.55 } end
    mark(0, 0)
    -- 双塔开始封锁前路。核心暴露后同时覆盖后方，鼓励侧转或冲撞突围。
    if g.stage > 1 and (boss or g.salvo % 2 == 0) then
      mark(12 * sin(g.yaw), 12 * cos(g.yaw))
      if boss then mark(-12 * sin(g.yaw), -12 * cos(g.yaw)) end
    end
    g.events.alert = true
  end
  for i = #g.strikes, 1, -1 do
    local s = g.strikes[i]
    s.t = s.t - dt
    if s.t <= 0 and not s.fired then
      s.fired = true
      g.events.blast = true
      if distance(s, g) < Game.radius and g.dash <= 0 and g.hurt <= 0 then
        g.hp = max(0, g.hp - 17 - g.stage * 3)
        g.hurt, g.shake = 0.5, 0.32
        g.events.hurt = true
      end
    elseif s.t < -0.48 then
      table.remove(g.strikes, i)
    end
  end
end

local function animate(g, dt)
  for _, name in ipairs({ "swing", "cool", "dash", "hurt", "shake", "comboTime", "intercept" }) do
    g[name] = max(0, g[name] - dt)
  end
  if g.comboTime == 0 then g.combo = 0 end
  if g.beam then
    g.beam.life = g.beam.life - dt
    if g.beam.life <= 0 then g.beam = nil end
  end
  for _, b in ipairs(g.buildings) do
    if b.flash then b.flash = max(0, b.flash - dt) end
    if b.fall then b.fall = max(0, b.fall - dt * 1.65) end
  end
  for i = #g.chunks, 1, -1 do
    local p = g.chunks[i]
    p.x, p.z = p.x + p.vx * dt, p.z + p.vz * dt
    p.y, p.vy = p.y + p.vy * dt, p.vy - dt * 30
    if p.y < 0 then table.remove(g.chunks, i) end
  end
end

function Game.step(g, dt, input, random)
  g.events = {}
  if g.mode == "title" then
    g.time = g.time + dt
    if input.accept then
      g.mode, g.time, g.events.wake = "play", 0, true
    end
    return
  end
  if g.mode == "evolve" then
    if input.select then g.choice = 3 - g.choice end
    if input.accept then
      if g.choice == 1 then
        g.max = g.max + 40
        g.hp = g.hp + 40
      else
        g.damage = g.damage + 0.45
      end
      g.hp = min(g.max, g.hp + 25)
      enter(g, g.stage + 1, random)
      g.events.wake = true
    end
    return
  end
  if g.mode ~= "play" and g.mode ~= "clear" then return end
  g.time = g.time + dt
  animate(g, dt)
  if g.mode == "clear" then
    if g.time >= g.finish then
      g.mode = g.stage == 3 and "won" or "evolve"
      g.events.finish = true
    end
    return
  end
  move(g, dt, input)
  attack(g, input)
  if g.remaining == 0 then
    g.mode, g.finish = "clear", g.time + 1.15
    g.strikes, g.jet = {}, nil
  else
    bombard(g, dt)
    local wreck = Interceptor.step(g, dt)
    if wreck then burst(g, { x = wreck.x, z = wreck.z, h = wreck.y }) end
    if g.hp <= 0 then
      g.mode, g.events.lost = "lost", true
    end
  end
end

return Game
