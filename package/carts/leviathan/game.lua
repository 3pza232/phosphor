local City = require("city")
local D = require("difficulty")
local Interceptor = require("interceptor")
local Army, Combat, E = require("army"), require("combat"), require("evolution")
local Game = { range = Combat.range, radius = 7 }
local sin, cos, min, max, sqrt = math.sin, math.cos, math.min, math.max, math.sqrt
local function distance(a, b) return sqrt((a.x - b.x) ^ 2 + (a.z - b.z) ^ 2) end

local function enter(g, stage, random)
  g.stage, g.mode, g.time = stage, "play", 0
  g.buildings, g.targets = City.build(stage, random)
  g.phase = 0
  g.airKills = 0
  g.plan = D.plan(stage, g.difficulty)
  g.quota = math.ceil(#g.buildings / 2)
  for _, b in ipairs(g.targets) do
    b.hp = math.ceil(b.hp * g.plan.tower)
    b.max = b.hp
  end
  g.remaining = #g.targets
  g.x, g.z, g.yaw, g.walk = 0, -45, 0, 0
  g.strikes, g.chunks, g.events = {}, {}, {}
  g.salvo, g.nextStrike = 0, 3.5
  g.swing, g.dash, g.cool, g.hurt, g.shake, g.chain, g.combo, g.comboTime = 0, 0, 0, 0, 0, 0, 0, 0
  g.jet, g.scramble, g.beam, g.intercept = nil, 2.5, nil, 0
  g.fx, g.fields, g.pitch, g.cast, g.chainTime = {}, {}, 0, 0, 0
  Army.deploy(g, random)
end

function Game.new(random, profile, stage, difficulty)
  local g = { difficulty = difficulty or 2, power = 20, score = 0, ruins = 0 }
  E.apply(g, profile or E.load())
  enter(g, stage or 1, random)
  if not stage then g.mode = "title" end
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
  if not target then
    local list = (g.kills + g.airKills < g.plan.quota or g.ruins == #g.buildings) and g.units or g.buildings
    for _, u in ipairs(list) do
      local d = distance(g, u)
      if u.hp > 0 and d < dist then
        target, dist = u, d
      end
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

local function hit(g, b, power, skill)
  if b.hp <= 0 or b.shield then return end
  b.hp = max(0, b.hp - power * g.damage)
  b.flash = 0.12
  g.events.hit = true
  g.shake = max(g.shake, 0.09)
  if not skill then g.power = min(100, g.power + g.charge) end
  if g.form.id == "blade" and not skill and b.unit then g.hp = min(g.max, g.hp + 1) end
  if b.hp > 0 then return end
  if b.unit then
    g.kills = g.kills + 1
    g.score = g.score + (b.kind == "hero" and 2500 or 150)
    g.power = min(100, g.power + (skill and 2 or 6))
    g.events.crash = true
    burst(g, b)
    return
  end
  g.events.crash = true
  g.shake = 0.28
  g.ruins = g.ruins + 1
  g.combo = g.combo + 1
  g.comboTime = 4
  g.score = g.score + min(5, g.combo) * (b.kind == "block" and 100 or 500)
  g.power = min(100, g.power + (skill and 2 or 16))
  g.hp = min(g.max, g.hp + 1)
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

local function move(g, dt, input)
  local target = Game.nearest(g)
  if input.lock and target then
    local angle = math.atan(target.x - g.x, target.z - g.z) - g.yaw
    local rate = dt * 5
    g.yaw = g.yaw + max(-rate, min(rate, math.atan(sin(angle), cos(angle))))
  else
    g.yaw = g.yaw + input.turn * dt * 2.1 + (input.look or 0)
  end
  if input.rush and g.cool <= 0 then Combat.dash(g) end
  g.pitch = min(3.2, max(-3.2, g.pitch + (input.pitch or 0)))
  local side = input.side or 0
  local speed = g.speed / max(1, sqrt(input.forward ^ 2 + side ^ 2))
  side = g.dash > 0 and 0 or side * speed
  speed = g.dash > 0 and (g.form.id == "arc" and 118 or 39) or input.forward * speed
  local function bound(x) return min(City.limit, max(-City.limit, x)) end
  local x, z =
    bound(g.x + (sin(g.yaw) * speed + cos(g.yaw) * side) * dt),
    bound(g.z + (cos(g.yaw) * speed - sin(g.yaw) * side) * dt)
  for _, b in ipairs(g.buildings) do
    if b.hp > 0 then
      local r = b.w / 2 + 1.8
      local dx, dz = x - b.x, z - b.z
      if math.abs(dx) < r and math.abs(dz) < r then
        if g.dash > 0 then
          Combat.ram(g, b, hit)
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
    local boss = g.remaining == 1 and g.targets[#g.targets].kind == "heart"
    g.salvo = g.salvo + 1
    g.nextStrike = boss and math.min(1.8, g.plan.interval) or g.plan.interval
    local function mark(dx, dz) g.strikes[#g.strikes + 1] = { x = g.x + dx, z = g.z + dz, t = 1.55 } end
    mark(0, 0)
    -- 双塔开始封锁前路。核心暴露后同时覆盖后方，鼓励侧转或冲撞突围。
    if g.stage > 1 and (boss or g.salvo % 2 == 0 or (g.difficulty == 3 and g.stage >= 5)) then
      local ahead = g.difficulty == 3 and g.stage >= 5 and 16 or 12
      mark(ahead * sin(g.yaw), ahead * cos(g.yaw))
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
      if distance(s, g) < Game.radius and g.dash <= 0 and g.phase == 0 and g.hurt <= 0 then
        g.hp = max(0, g.hp - math.ceil((16 + g.stage) * g.plan.attack))
        g.hurt, g.shake = 0.62, 0.32
        g.events.hurt = true
      end
    elseif s.t < -0.48 then
      table.remove(g.strikes, i)
    end
  end
end

local function animate(g, dt)
  for _, name in ipairs({
    "swing",
    "cool",
    "dash",
    "hurt",
    "shake",
    "comboTime",
    "intercept",
    "phase",
    "cast",
    "chainTime",
  }) do
    g[name] = max(0, g[name] - dt)
  end
  if g.chainTime == 0 then g.chain = 0 end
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

function Game.step(g, dt, input)
  g.events = {}
  if g.mode ~= "play" then return end
  if g.secured and input.settle then
    g.mode = "won"
    g.events.finish = true
    return
  end
  g.time = g.time + dt
  animate(g, dt)
  move(g, dt, input)
  Combat.step(g, dt, input, hit)
  Army.step(g, dt)
  if not g.secured then
    bombard(g, dt)
    local wreck = Interceptor.step(g, dt)
    if wreck then burst(g, { x = wreck.x, z = wreck.z, h = wreck.y }) end
  end
  if not g.secured and g.remaining == 0 and g.ruins >= g.quota and g.kills + g.airKills >= g.plan.quota then
    g.secured, g.events.open = true, true
    g.strikes, g.jet = {}, nil
  end
  if g.hp <= 0 then
    g.mode = g.secured and "won" or "lost"
    g.events[g.secured and "finish" or "lost"] = true
  end
end

return Game
