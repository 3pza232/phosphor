local A = require("armory")
local G = require("game")
local F = {}
local function spawn(f)
  f.wave = f.wave + 1
  if f.wave > 1 and f.sets[3] == 3 then
    f.hp = math.min(f.max, f.hp + f.max // 5)
  end
  if f.trial then
    f.stage = 3 * f.wave
    f.tier = 6 + f.wave * 2 + f.depth
    f.shots, f.hazard = {}, nil
  end
  local boss = f.trial or f.wave == 3
  for i = 1, boss and 1 or math.min(6, 2 + f.tier // 6) do
    local kind = boss and 3 + (f.stage - 1) // 3 or 1 + (i + f.wave + f.stage) % 2
    local hp = math.floor(
      (24 + f.tier * 9 + f.tier ^ 2 * 1.15) * (boss and ((f.elite or f.stage % 3 == 0) and 6 or 4) or 1)
    )
    local x = i % 2 == 1 and 67 - i or 8 + i
    f.foes[#f.foes + 1] = { x = x, hp = hp, max = hp, flash = 0, kind = kind, wait = 0.6 + i * 0.22 }
  end
end

function F.new(p, stage, elite, trial)
  local hp, atk, regen = G.stats(p)
  local f = {
    stage = stage,
    sets = A.bonus(p),
    trial = trial,
    depth = p.cycle * #G.maps,
    elite = elite,
    tier = stage + p.cycle * #G.maps + (elite and 4 or 0),
    skill = p.skill,
    worn = p.worn,
    waveCost = p.worn == 2 and 14 or 24,
    x = 32,
    y = 0,
    vy = 0,
    dir = 1,
    hp = hp,
    max = hp,
    atk = atk,
    regen = regen,
    mp = 100,
    wave = 0,
    foes = {},
    shots = {},
    swing = 0,
    hit = 0,
    dash = 0,
    heal = 0,
    burst = 0,
    combo = 0,
  }
  spawn(f)
  return f
end

local function hurt(f)
  if f.hit > 0 then
    return
  end
  local damage = 6 + f.tier * 3
  f.hp = math.max(0, f.hp - (f.worn == 3 and damage // 2 or damage))
  f.hit = 0.65
  f.sound = "hurt"
end

local function shoot(f, x, v, damage)
  f.shots[#f.shots + 1] = { x = x, v = v, damage = damage }
end

function F.step(f, dt, k)
  f.sound = nil
  -- 落火锁定预警时的地面位置，之后可以离开或跳起躲避。
  if f.hazard then
    local h = f.hazard
    h.time = h.time - dt
    if h.time <= 0 then
      if math.abs(f.x - h.x) < 6 and f.y < 3 then
        hurt(f)
      end
      f.hazard = nil
    end
  end
  for _, name in ipairs({ "swing", "hit", "dash", "heal", "burst" }) do
    f[name] = math.max(0, f[name] - dt)
  end
  if k.dx ~= 0 then
    f.dir = k.dx
  end
  if k.jump and f.y == 0 then
    f.vy = 34
  end
  f.vy = f.vy - 84 * dt
  f.y = math.max(0, f.y + f.vy * dt)
  if f.y == 0 then
    f.vy = 0
  end
  if k.dash and f.dash == 0 then
    f.dash = G.skillValue[4](f.skill[4])
    f.hit = 0.42
    f.x = f.x + f.dir * 12
    f.sound = "dash"
  end
  f.x = math.max(4, math.min(75, f.x + 22 * k.dx * dt))
  f.mp = math.min(100, f.mp + dt * f.regen)
  if k.heal and f.heal == 0 and f.mp >= G.healCost and f.hp < f.max then
    f.mp, f.heal = f.mp - G.healCost, G.healCD
    f.hp = math.min(f.max, f.hp + math.floor(f.max * (G.skillValue[2](f.skill[2]))))
    f.sound = "heal"
  end
  if k.wave and f.mp >= f.waveCost and f.burst == 0 then
    f.mp, f.burst = f.mp - f.waveCost, G.waveCD
    for _, v in ipairs({ -50, 50 }) do
      shoot(f, f.x, v, f.atk * (G.skillValue[1](f.skill[1])) * (f.sets[2] == 3 and 1.5 or 1))
    end
    f.sound = "wave"
  end
  if k.attack and f.swing == 0 then
    f.swing = G.skillValue[3](f.skill[3])
    f.combo = f.combo % 3 + 1
    f.sound = "cut"
    for _, e in ipairs(f.foes) do
      local d = (e.x - f.x) * f.dir
      if f.y < 5 and d >= -3 and d <= 10 then
        e.hp = e.hp - f.atk * (f.combo == 3 and (f.sets[1] == 3 and 4 or 2) or 1)
        e.flash = 0.12
        f.mp = math.min(100, f.mp + 3)
        if f.worn == 1 then
          f.hp = math.min(f.max, f.hp + math.ceil(f.max * 0.03))
        end
      end
    end
  end
  for i = #f.shots, 1, -1 do
    local b = f.shots[i]
    local old = b.x
    b.x = b.x + b.v * dt
    if b.damage then
      for _, e in ipairs(f.foes) do
        if (old - e.x) * (b.x - e.x) <= 0 then
          e.hp = e.hp - b.damage
          e.flash = 0.14
        end
      end
    elseif math.abs(b.x - f.x) < 2 and f.y < 3 then
      hurt(f)
      b.x = -1
    end
    if b.x < 0 or b.x > 79 then
      table.remove(f.shots, i)
    end
  end
  for i = #f.foes, 1, -1 do
    local e = f.foes[i]
    if e.hp <= 0 then
      table.remove(f.foes, i)
    else
      if e.kind >= 3 and e.hp <= e.max * 0.5 and not e.enraged then
        e.enraged = true
        e.wait = 0.36
        if f.elite or f.stage % 3 == 0 then
          for _, x in ipairs({ 8, 71 }) do
            local hp = math.floor(e.max * 0.09)
            f.foes[#f.foes + 1] = { x = x, kind = 2, hp = hp, max = hp, flash = 0, wait = 1.1 }
          end
        end
      end
      local d = f.x - e.x
      local dir = d > 0 and 1 or -1
      e.flash = math.max(0, (e.flash or 0) - dt)
      e.wait = e.wait - dt
      local ranged = e.kind == 2 or e.kind == 4 or e.kind == 6
      if e.wait <= 0 then
        if e.kind == 4 or e.kind == 6 then
          -- 弩师的回射从另一侧逼近，焚海主则从两侧同时夹击。
          if e.enraged or e.kind == 6 then
            shoot(f, dir > 0 and 79 or 0, -dir * 14, nil)
          end
        elseif e.kind == 3 and e.enraged then
          shoot(f, e.x, dir * 29, nil)
        elseif e.kind == 5 and e.enraged then
          f.mp = math.max(0, f.mp - 5)
        end
        if ranged then
          shoot(f, e.x, dir * (17 + e.kind), nil)
        end
        if e.kind >= 3 then
          if e.kind >= 5 then
            shoot(f, e.x, dir * 12, nil)
          end
          if not ranged then
            e.x = e.x + dir * math.min(10, math.abs(d))
          end
        end
        if math.abs(f.x - e.x) < 6 and f.y < 3 then
          hurt(f)
        end
        if e.kind >= 3 and (e.enraged or (f.elite or f.stage % 3 == 0)) then
          f.hazard = { x = f.x, time = 0.8 }
        end
        e.wait = e.enraged and 0.96 or e.kind >= 3 and 1.25 or 1.65
      elseif e.wait > 0.36 and math.abs(d) > (ranged and 17 or 3) then
        e.x = e.x + dir * dt * (e.kind == 1 and 10 or 7)
      end
    end
  end
  if f.hp <= 0 then
    return "lost"
  end
  if #f.foes == 0 then
    if f.wave == (f.trial and 4 or 3) then
      return "won"
    end
    spawn(f)
  end
end
return F
