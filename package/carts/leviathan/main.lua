local Game, View = require("game"), require("view")
local I, A = phos.input, phos.audio
local g, view, best

local function play(e)
  local function tone(wave, from, to, dur, volume)
    A.beep(from, dur, { wave = wave, sweep = to, volume = volume, release = dur * 0.7, attack = 0.012 })
  end
  if e.wake or e.lost then
    tone("saw", e.wake and 59 or 110, e.wake and 123 or 32, 1.2, 0.17)
    tone("noise", 90, 35, 0.9, 0.12)
  end
  if e.step then tone("sine", 78, 30, 0.17, 0.22) end
  if e.rush or e.claw then tone("noise", 340, 46, 0.28, 0.12) end
  if e.hit then tone("triangle", 150, 38, 0.25, 0.26) end
  if e.crash or e.blast then
    tone("noise", 134, 27, 0.64, 0.21)
    tone("sine", 96, 28, 0.52, 0.27)
  end
  if e.beam then tone("saw", 910, 53, 0.55, 0.17) end
  if e.siren then tone("saw", 150, 440, 0.75, 0.085) end
  if e.intercept then tone("sine", 460, 1300, 0.3, 0.18) end
  if e.alert then tone("triangle", 510, 830, 0.33, 0.18) end
  if e.hurt then tone("square", 133, 42, 0.3, 0.13) end
  if e.finish or e.open then tone("triangle", 180, 730, 0.9, 0.22) end
end

function init()
  g, view = Game.new(phos.sys.random), View.new()
  best = tonumber(phos.save.read("record")) or 0
  local fields = {}
  for _, key in ipairs({
    "mode",
    "time",
    "stage",
    "hp",
    "max",
    "x",
    "z",
    "yaw",
    "power",
    "remaining",
    "score",
    "cool",
    "ruins",
    "damage",
    "choice",
  }) do
    fields[key] = function() return g[key] end
  end
  fields.target = function()
    local b, d = Game.nearest(g)
    if b then return { kind = b.kind, hp = b.hp, x = b.x, z = b.z, distance = d } end
  end
  fields.best = function() return best end
  fields.paused = phos.scene.pause_world
  fields.jet = function() return g.jet end
  fields.warnings = function() return #g.strikes end
  phos.observe(fields)
end

local function pause()
  phos.scene.push({
    id = "pause",
    modal = true,
    pause_world = true,
    audio_pause = true,
    update = function()
      if I.pressed("start") or I.pressed("b") then phos.scene.pop() end
    end,
    draw = function() View.pause(view) end,
  })
end

function update(dt)
  local pressed, down = I.pressed, I.down
  if g.mode == "play" and pressed("start") then
    pause()
    return
  end
  if g.mode == "lost" or g.mode == "won" then
    if pressed("a") then
      g = Game.new(phos.sys.random)
      g.mode = "play"
      play({ wake = true })
    end
    return
  end
  local function axis(a, b) return (down(a) and 1 or 0) - (down(b) and 1 or 0) end
  Game.step(g, dt, {
    turn = axis("right", "left"),
    forward = axis("up", "down"),
    lock = down("c"),
    claw = down("a"),
    beam = pressed("z"),
    rush = pressed("x"),
    accept = pressed("a"),
    select = pressed("left") or pressed("right"),
  }, phos.sys.random)
  play(g.events)
  if (g.events.finish or g.events.lost) and g.score > best then
    best = g.score
    if not phos.save.write("record", best) then
      phos.ui.toast(phos.lang.pick({ zh = "纪录写入失败", en = "Record not saved" }), 2)
    end
  end
end

function draw() View.draw(view, g, best) end
