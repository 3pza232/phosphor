local Game, View, Menu = require("game"), require("view"), require("menu")
local E, Sound = require("evolution"), require("sound")
local I, random = phos.input, phos.sys.random
local g, view, p, m
local function save()
  if not phos.save.write("evolution", p) then
    phos.ui.toast(phos.lang.pick({ zh = "进度未保存", en = "Save failed" }), 2)
  end
end
local function page(id)
  Menu.open(m, id)
  I.capture_mouse(id == "play")
  phos.sys.capture_escape(id ~= "title")
end
local function start()
  g = Game.new(random, p, m.stage, p.difficulty)
  page("play")
  Sound.music(g.stage, g.difficulty == 3)
  Sound.play({ wake = true })
end
local function home(id)
  g = Game.new(random, p)
  page(id)
  Sound.music()
end
function init()
  p = E.load(phos.save.read("evolution"))
  view, m = View.new(), { stage = p.stage }
  home("title")
  local fields = {}
  for _, key in ipairs({
    "time",
    "stage",
    "hp",
    "max",
    "x",
    "z",
    "yaw",
    "pitch",
    "power",
    "remaining",
    "score",
    "cool",
    "ruins",
    "damage",
    "kills",
    "tier",
    "cost",
  }) do
    fields[key] = function() return g[key] end
  end
  fields.mode = function() return m.page == "play" and g.mode or m.page end
  fields.route = function() return p.route end
  fields.points = function() return p.dna end
  fields.wave = function() return g.wave end
  fields.enemies = function() return #g.units - g.kills end
  fields.unlocked = function() return p.stage end
  fields.difficulty = function() return p.difficulty end
  fields.talent = function() return p.talent end
  fields.secured = function() return g.secured or false end
  fields.quota = function() return g.quota end
  fields.required = function() return g.plan.quota end
  fields.airKills = function() return g.airKills end
  fields.capture = function() return I.mouse().captured end
  fields.target = function()
    local b, d = Game.nearest(g)
    if b then return { kind = b.kind, hp = b.hp, x = b.x, z = b.z, distance = d } end
  end
  fields.best = function() return p.best end
  fields.paused = phos.scene.pause_world
  fields.jet = function() return g.jet end
  fields.warnings = function() return #g.strikes end
  phos.observe(fields)
end
local function finish(leave)
  E.reward(p, g)
  save()
  if leave then
    home("title")
  else
    page(g.mode)
    Sound.music()
  end
end
local function menu()
  local old = m.index
  local action, value = Menu.input(g, p, m, I.mouse())
  if not action then
    if old ~= m.index then Sound.play({ menu = true }) end
    return
  end
  if m.page == "pause" and action ~= "deny" then phos.scene.pop() end
  local sound = "menu"
  if action == "play" then
    start()
  elseif action == "settle" or action == "leave" then
    Game.step(g, 0, { settle = true })
    finish(action == "leave")
  elseif action == "resume" then
    page("play")
  elseif action == "reset" then
    page("reset")
  elseif action == "pick" then
    m.stage = value
  elseif action == "title" or action == "tree" or action == "stages" or action == "common" then
    if g.mode ~= "title" then
      home(action)
    else
      page(action)
    end
  else
    local ok = false
    if action == "route" then
      ok = E.choose(p, value)
    elseif action == "refund" then
      ok = E.reset(p)
      page("tree")
    elseif action == "talent" then
      ok = E.buy(p, value)
    elseif action == "sense" then
      p.sensitivity = p.sensitivity % 5 + 1
      ok = true
    elseif action == "difficulty" then
      p.difficulty = value
      ok = true
    end
    if ok then
      E.apply(g, p)
      save()
      sound = "upgrade"
    else
      sound = "deny"
    end
  end
  Sound.play({ [sound] = true })
end
local function pause()
  page("pause")
  -- 宿主会在压栈的同一帧更新场景，跳过触发暂停的按键。
  local first = true
  phos.scene.push({
    id = "pause",
    modal = true,
    pause_world = true,
    audio_pause = true,
    update = function()
      if first then
        first = false
        return
      end
      menu()
    end,
  })
end
function update(dt)
  if m.page ~= "play" then
    if g.mode == "title" then g.time = g.time + dt end
    menu()
    return
  end
  local pressed, down = I.pressed, I.down
  local mouse = I.mouse()
  if g.mode == "play" and (pressed("start") or pressed("escape") or not mouse.focused) then
    pause()
    return
  end
  local function axis(pos, neg) return (down(pos) and 1 or 0) - (down(neg) and 1 or 0) end
  local sensitivity = 0.0011 * p.sensitivity
  Game.step(g, dt, {
    turn = axis("right", "left"),
    side = axis("d", "a"),
    forward = axis("w", "s"),
    look = mouse.dx * sensitivity,
    pitch = mouse.dy * sensitivity * 5,
    lock = down("c") or down("mouse3"),
    claw = down("mouse1") or pressed("mouse1") or down("j"),
    beam = pressed("mouse2") or pressed("k"),
    settle = pressed("f"),
    rush = pressed("space") or pressed("select"),
  })
  Sound.play(g.events, g.form.id)
  if g.events.finish or g.events.lost then finish(false) end
end
function draw() View.draw(view, g, p, m) end
