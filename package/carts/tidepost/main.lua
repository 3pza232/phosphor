local G = require("game")
local route = require("pilot")
local View = require("view")
local run, records, history
local function open(i)
  local g = G.new(i)
  run = { g = g, s = g.start, index = i, par = route(g, g.start), time = 0, best = records[tostring(i)] }
  history = {}
end

function init()
  View.init()
  records = phos.save.read("routes")
  if type(records) ~= "table" then records = {} end
  for n = 1, G.count do
    local key = tostring(n)
    if type(records[key]) ~= "number" or records[key] < 1 then records[key] = nil end
  end
  local i = 1
  while i < G.count and records[tostring(i)] do
    i = i + 1
  end
  open(i)
  phos.audio.music(require("music"))
  phos.observe({
    chart = function() return run.index end,
    state = function() return run.s end,
    par = function() return run.par end,
    hint = function() return run.hint end,
    won = function() return run.won or false end,
    best = function() return run.best end,
  })
end

local function sound(from, to)
  phos.audio.beep(from, 0.13, { wave = "triangle", volume = 0.16, sweep = to, release = 0.08 })
end

function update(dt)
  run.time = run.time + dt
  local key = phos.input.pressed
  if key("x") or key("z") or (run.won and key("a")) then
    open((run.index - 1 + (key("z") and -1 or 1)) % G.count + 1)
    sound(340, 540)
    return
  end
  if key("c") then
    open(run.index)
    return
  end
  if key("b") and #history > 0 then
    run.s = table.remove(history)
    run.won, run.hint = nil, nil
    sound(290, 180)
    return
  end
  if run.won then return end
  if key("h") then
    local _, hint = route(run.g, run.s)
    run.hint = hint or "back"
    sound(520, 640)
    return
  end
  for _, k in ipairs(G.keys) do
    if key(k) then
      local t = G.step(run.g, run.s, k)
      if not t then
        sound(130, 85)
        return
      end
      history[#history + 1] = run.s
      run.s, run.hint = t, nil
      if G.won(run.g, t) then
        run.won = true
        run.best = math.min(run.best or t.turn, t.turn)
        records[tostring(run.index)] = run.best
        if not phos.save.write("routes", records) then
          phos.ui.toast(phos.lang.pick({ zh = "航海日志写入失败", en = "Log not saved" }))
        end
        sound(440, 1320)
      elseif t.n > history[#history].n then
        sound(660, 990)
      else
        sound(175, 235)
      end
      return
    end
  end
end

function draw() View.draw(run) end
