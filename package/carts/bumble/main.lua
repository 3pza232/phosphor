local R, D, J = require("rules"), require("data"), require("journal")
local L, V, Sound = require("gardens"), require("view"), require("sound")
local I = phos.input
local Relay = require("relay")
local g = {
  mode = "title",
  focus = 1,
  clock = 0,
  age = 0,
  slot = 1,
  options = { true, true, true, false },
  effects = {},
  trail = {},
}
local function fx(name)
  if g.options[2] then Sound.fx(name) end
end
local function effect(k, x, y)
  fx(k)
  if k ~= "wall" or g.options[3] then table.insert(g.effects, { k = k, x = x, y = y, t = 0 }) end
end
local function note(t)
  g.message, g.timer = t, 2.3
  fx("error")
end
local function save(b)
  local ok, conflict = J.store(g.slot, g.p, b)
  g.failed = not ok
  if g.failed then
    local status = phos.save.status and phos.save.status()
    g.saveError = conflict or status and not status.writable and "存档不可写，本次进度未保存"
      or "保存失败，请检查存档目录和剩余空间"
    fx("error")
  end
end
local function go(mode, i)
  g.mode, g.focus, g.age = mode, i or 1, 0
  g.timer = 0
  V.resetAreas()
end
local function slots()
  g.slots = {}
  for i = 1, 3 do
    local p, b, err = J.load(i)
    g.slots[i] = { p = p, b = b, err = err }
  end
  go("slots", g.slot)
end
local function map(n)
  g.b = nil
  g.level = n or g.p.n
  go("map", (g.level - 1) % 10 + 1)
end
local function aim()
  g.skill = false
  g.target = 0
  g.dots = R.preview(g.b, false)
  go("aim")
end
local function start(b)
  g.b = b or R.new(g.p.n, g.p)
  V.loadBoard(D.zone(g.b.n))
  g.effects, g.trail, g.shot = {}, {}, nil
  g.level = g.b.n
  aim()
  save(g.b)
end
local function finish(mode)
  local b, p = g.b, g.p
  g.endAge = 0.26
  g.finalIndex = p.run and p.run.index
  if p.run then
    g.summary = Relay.finish(p, b)
    fx(mode)
    save()
    if g.summary then
      go("summary")
    else
      go("route")
    end
    return
  end
  if mode == "win" then
    g.unlock = b.n > p.cleared and D.unlock(b.n)
    g.stars = J.record(p, b, L[b.n].par)
    fx(g.unlock and "upgrade" or "win")
  else
    fx("lose")
  end
  save()
  go(mode)
end
local function change(d)
  local p = g.p
  if g.mode == "map" then
    p.diff = (p.diff - 1 + d) % 3 + 1
  elseif g.mode == "gear" then
    local key = ({ "bee", "one", "two", "diff" })[g.focus]
    if key == "diff" then
      p.diff = (p.diff - 1 + d) % 3 + 1
    else
      local list = key == "bee" and D.bees or D.gear
      local j = p[key]
      repeat
        j = (j - 1 + d) % #list + 1
      until list[j][#list[j]] <= p.cleared and (key == "bee" or j ~= p[key == "one" and "two" or "one"])
      if p[key] == j then
        note("通关更多球台，解锁新选择")
        return
      end
      p[key] = j
    end
  end
  fx("move")
  save()
end
local counts = {
  title = 3,
  slots = 3,
  confirm = 2,
  gear = 4,
  win = 3,
  lose = 3,
  pause = 5,
  settings = 4,
  help = 5,
  route = 2,
  summary = 1,
  cup = 2,
}
local function sub(mode)
  g.parent, g.parentFocus = g.mode, g.focus
  go(mode)
end
local function back()
  local m = g.mode
  if m == "title" then
    return
  elseif m == "settings" or m == "help" then
    go(g.parent, g.parentFocus)
  elseif m == "route" then
    go("title")
  elseif m == "cup" then
    map(g.level)
  elseif m == "pause" then
    go(g.paused)
  elseif m == "aim" or m == "fly" then
    g.paused = m
    go("pause")
  elseif m == "confirm" then
    if g.action == "stop" then
      go("pause", 3)
    elseif g.action == "leave" or g.action == "retry" then
      go("pause", g.action == "retry" and 2 or 3)
    else
      slots()
    end
  elseif m == "slots" or m == "map" then
    go("title")
  elseif m == "gear" then
    map(g.level)
  else
    map()
  end
  fx("back")
end
local function confirm(action)
  g.action = action
  go("confirm", 2)
end
local function menu(k)
  local m, i, p = g.mode, g.focus, g.p
  local d = (k == "up" or k == "left") and -1 or 1
  if k == "b" or (k == "start" and m == "pause") then
    back()
    return
  end
  if m == "map" then
    if k == "select" then
      if p.cleared < 10 then
        note("通过第 10 台后开放接力赛")
        return
      end
      go("cup")
    elseif k == "x" then
      go("gear")
    elseif k == "y" then
      change(1)
      return
    elseif k == "a" then
      if g.level > p.cleared + 1 then
        note("请先完成前一台")
        return
      end
      p.n = g.level
      start()
    else
      if k == "left" or k == "right" then
        g.level = (g.level - 1 + d) % 60 + 1
      elseif k == "up" or k == "down" then
        g.level = (g.level - 1 + 10 * d) % 60 + 1
      else
        return
      end
      g.focus = (g.level - 1) % 10 + 1
      fx("move")
      return
    end
  elseif m == "slots" and (k == "x" or k == "y") then
    g.slot = i
    if not (g.slots[i].p or g.slots[i].err) then
      note("这是空档")
      return
    end
    confirm(k == "x" and "new" or "erase")
  elseif m == "gear" and (k == "left" or k == "right" or k == "a") then
    change(d)
    return
  elseif k == "up" or k == "down" or k == "left" or k == "right" then
    g.focus = (i - 1 + d) % counts[m] + 1
    fx("move")
    return
  elseif k == "a" then
    if m == "title" then
      if i == 1 then
        slots()
      else
        sub(i == 2 and "help" or "settings")
      end
    elseif m == "slots" then
      g.slot = i
      local v = g.slots[i]
      if v.err then
        note("可按覆盖键重新开始")
        return
      end
      g.p = v.p or J.new()
      if v.b then
        start(v.b)
      elseif g.p.run then
        go("route")
      else
        save()
        map()
      end
    elseif m == "cup" then
      if i == 2 then
        back()
        return
      end
      Relay.begin(p, phos.sys.random(1, 65520))
      save()
      go("route")
    elseif m == "route" then
      start(Relay.board(p, i))
    elseif m == "summary" then
      map()
    elseif m == "confirm" then
      if i == 2 then
        back()
        return
      end
      if g.action == "erase" then
        local ok, reason = J.clear(g.slot)
        slots()
        if not ok then note(reason or "清除失败") else g.failed = false end
      elseif g.action == "new" then
        g.p = J.new()
        save()
        map()
      elseif g.action == "stop" then
        p.run = nil
        save()
        map()
      elseif g.action == "leave" then
        save()
        map()
      else
        start()
      end
    elseif m == "settings" then
      g.options[i] = not g.options[i]
      if not (phos.save.slot(0) and phos.save.write("prefs", g.options)) then
        g.options[i] = not g.options[i]
        note("设置未保存，已恢复原值")
        return
      end
    elseif m == "help" then
      if i == counts.help then
        back()
        return
      end
      g.focus = i + 1
    elseif m == "pause" then
      if i == 1 then
        back()
        return
      elseif i == 2 then
        if p.run then
          sub("help")
        else
          confirm("retry")
        end
      elseif i == 3 then
        confirm(p.run and "stop" or "leave")
      elseif i == 4 then
        sub("settings")
      else
        go("title")
      end
    elseif m == "win" or m == "lose" then
      if i == 3 then
        map()
      elseif m == "win" and i == 1 and g.b.n == 60 then
        go("gear")
      elseif m == "lose" and i == 2 then
        g.level = g.b.n
        go("gear")
      else
        if i == 2 then p.n = g.b.n end
        start()
      end
    end
  else
    return
  end
  fx("ok")
end
local function aimInput(k, mouse, moved, dt)
  local b = g.b
  local x, y, inside = V.pointer(mouse)
  local dx, dy = x - b.x, y - b.y
  inside = inside and x >= 16 and x < 464 and y >= 40 and y < 336
  local changed = false
  if inside and (moved or I.pressed("mouse1")) and dx * dx + dy * dy > 9 then
    b.angle = math.atan(dy, dx)
    changed = true
  end
  if inside and I.pressed("mouse1") then k = "a" end
  if inside and mouse.wheel ~= 0 then k = mouse.wheel > 0 and "up" or "down" end
  if k == "a" then
    g.shot = R.fire(b, g.skill)
    go("fly")
    fx("launch")
    return
  elseif k == "x" then
    if b.energy < 5 then
      note("每次撞虫充能一格，满五格可用")
      return
    end
    g.skill = not g.skill
    changed = true
    fx("ok")
  elseif k == "y" then
    repeat
      g.target = g.target % #b.items + 1
    until b.items[g.target].hp > 0
    local v = b.items[g.target]
    b.angle = math.atan(v.y - b.y, v.x - b.x)
    changed = true
    fx("move")
  elseif k == "up" or k == "down" then
    b.power = math.max(1, math.min(3, b.power + (k == "up" and 1 or -1)))
    changed = true
    fx("move")
  elseif I.down("left") or I.down("right") then
    local dir = I.down("right") and 1 or -1
    local held = I.duration(dir == 1 and "right" or "left")
    local speed = held < 0.18 and 0.48 or held < 0.6 and 1.6 or 3.4
    b.angle = (b.angle + dir * dt * speed) % (math.pi * 2)
    changed = true
  end
  if changed then g.dots = R.preview(b, g.skill) end
end

local keys = { "select", "start", "b", "a", "x", "y", "up", "down", "left", "right" }
local function tick(dt)
  if g.endAge and g.endAge > 0 then
    g.endAge = g.endAge - dt
    return
  end
  local k
  for _, key in ipairs(keys) do
    if I.pressed(key) then
      k = key
      break
    end
  end
  local mouse = I.mouse()
  local moved = g.mx ~= nil and (mouse.x ~= g.mx or mouse.y ~= g.my)
  g.mx, g.my = mouse.x, mouse.y
  if I.pressed("mouse2") then k = "b" end
  if g.mode == "aim" or g.mode == "fly" then
    if k == "start" or k == "b" then
      back()
      return
    end
    if g.mode == "aim" then
      aimInput(k, mouse, moved, dt)
      return
    end
    local b, s = g.b, g.shot
    table.insert(g.trail, 1, { b.x, b.y })
    if #g.trail > 10 then table.remove(g.trail) end
    for _ = 1, (g.options[4] or I.down("a")) and 9 or 4 do
      local result = R.step(b, s, effect)
      if result then
        g.trail = {}
        if result == "aim" then
          aim()
          save(b)
        else
          finish(result)
        end
        break
      end
    end
    return
  end
  if mouse.inside and (moved or I.pressed("mouse1")) then
    local area = V.hit(mouse.x, mouse.y)
    if area then
      if area.index then
        g.focus = area.index
        if g.mode == "map" then g.level = (D.zone(g.level) - 1) * 10 + g.focus end
      end
      if I.pressed("mouse1") then k = area.key end
    end
  end
  if k then menu(k) end
end
function init()
  V.init()
  if phos.save.slot(0) then
    local prefs = phos.save.read("prefs")
    if type(prefs) == "table" then
      for i = 1, 4 do
        if type(prefs[i]) == "boolean" then g.options[i] = prefs[i] end
      end
    end
  end
  phos.observe({
    mode = function() return g.mode end,
    focus = function() return g.focus end,
    level = function() return g.level end,
    slot = function() return g.slot end,
    profile = function() return g.p end,
    board = function() return g.b end,
    armed = function() return g.skill end,
    failed = function() return g.failed end,
    graphics = function() return phos.gfx.resources() end,
    audio = function() return phos.audio.available() end,
  })
end
function update(dt)
  g.clock, g.age = g.clock + dt, g.age + dt
  g.timer = (g.timer or 0) - dt
  for i = #g.effects, 1, -1 do
    local v = g.effects[i]
    v.t = v.t + dt
    if v.t > 0.45 then table.remove(g.effects, i) end
  end
  tick(dt)
  local scene = 0
  if g.mode == "summary" then
    scene = g.summary.index > 12 and 8 or 9
  elseif g.mode == "win" then
    scene = 8
  elseif g.mode == "lose" then
    scene = 9
  elseif g.mode == "aim" or g.mode == "fly" or g.mode == "pause" then
    scene = g.b.n % 10 == 0 and 7 or D.zone(g.b.n)
  end
  Sound.update(scene, g.options[1])
end
function draw() V.draw(g) end
