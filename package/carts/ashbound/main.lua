local A = require("armory")
local G = require("game")
local F = require("combat")
local view = require("view")
local r = { mode = "slots", slot = 1, index = 1, time = 0, slots = {} }
local function T(zh, en)
  return phos.lang.pick({ zh = zh, en = en })
end
local tones = {
  guard = 600,
  parry = 1280,
  slam = 96,
  hurt = 110,
  dash = 260,
  heal = 820,
  wave = 480,
  cut = 185,
  won = 990,
  lost = 90,
  menu = 360,
}
local function sound(id)
  local n = tones[id]
  if n then
    phos.audio.beep(
      n,
      0.09,
      { wave = "triangle", volume = 0.15, sweep = id == "heal" and n * 1.5 or n * 0.45 }
    )
  end
end

local function name(i)
  return "voyage_" .. i
end
local function refresh()
  for i = 1, 3 do
    local p = phos.save.read(name(i))
    if G.normalize(p) then
      r.slots[i] = p
    elseif p ~= nil and p ~= false then
      r.slots[i] = "bad"
    else
      r.slots[i] = nil
    end
  end
end
local function write(i, p)
  if not phos.save.write(name(i), p) then
    phos.ui.toast(T("保存失败，请重试", "Save failed. Retry."))
    return false
  end
  refresh()
  return true
end

-- 升级与换装写入失败时，回滚到上一次已确认的进度。
local function persist()
  if write(r.active, r.p) then
    return true
  end
  refresh()
  if type(r.slots[r.active]) == "table" then
    r.p = r.slots[r.active]
  end
  return false
end

local function camp()
  r.trial = false
  r.mode, r.fight, r.stage, r.elite = "camp", nil, r.p.stage, false
end
local function commit(op)
  local i = r.slot
  if op == "clear" then
    if write(i, false) and i == r.active then
      r.p, r.active = nil, nil
    end
    return
  end
  local p = op == "new" and G.new() or r.p
  if op == "load" then
    p = r.slots[i]
  elseif not write(i, p) then
    return
  end
  r.active, r.p = i, p
  camp()
end

function init()
  require("art").init()
  refresh()
  phos.audio.music(require("music"))
  phos.observe({
    mode = function()
      return r.mode
    end,
    slot = function()
      return r.slot
    end,
    active = function()
      return r.active
    end,
    hero = function()
      return r.p
    end,
    battle = function()
      return r.fight
    end,
    trial = function()
      return r.trial or false
    end,
    stage = function()
      return r.stage
    end,
    confirm = function()
      return r.confirm
    end,
    reward = function()
      return r.reward
    end,
  })
end

local function battle(dt, key)
  local down = phos.input.down
  local f = r.fight
  if key("b") then
    r.confirm = "retreat"
    return
  end
  local outcome = F.step(f, dt, {
    dx = (down("right") and 1 or 0) - (down("left") and 1 or 0),
    attack = down("a"),
    jump = key("up"),
    guard = key("c"),
    dive = key("down"),
    dash = key("space"),
    wave = down("z"),
    heal = key("x"),
  })
  sound(f.sound)
  if outcome then
    r.mode = outcome
    r.reward = G.settle(r.p, f, outcome == "won", phos.sys.random)
    r.saved = write(r.active, r.p)
    sound(outcome)
  end
end

function update(dt)
  r.time = r.time + dt
  local key = phos.input.pressed
  if r.confirm then
    if key("b") then
      r.confirm = nil
    elseif key("a") then
      local op = r.confirm
      r.confirm = nil
      if op == "retreat" then
        camp()
      elseif op == "cycle" then
        r.p.cycle, r.p.stage, r.p.cleared = r.p.cycle + 1, 1, false
        persist()
        camp()
      else
        commit(op)
      end
    end
    return
  end
  if r.mode == "fight" then
    battle(dt, key)
    return
  end
  local delta = (key("up") or key("left")) and -1 or (key("down") or key("right")) and 1 or 0
  if delta ~= 0 then
    sound("menu")
  end
  if r.mode == "slots" then
    r.slot = (r.slot - 1 + delta) % 3 + 1
    local data = r.slots[r.slot]
    if key("a") and data ~= "bad" then
      commit(data and "load" or "new")
    elseif key("x") and r.p then
      if data then
        r.confirm = "copy"
      else
        commit("copy")
      end
    elseif key("c") and data then
      r.confirm = "clear"
    elseif key("z") and data then
      r.confirm = "new"
    elseif key("b") and r.p then
      camp()
    end
  elseif r.mode == "camp" then
    r.stage = (r.stage - 1 + delta) % r.p.stage + 1
    if key("a") then
      r.mode = "fight"
      r.fight = F.new(r.p, r.stage, r.elite, r.trial)
    elseif key("k") then
      if G.sealCount(r.p) >= 3 then
        r.elite = false
        r.trial, r.mode = true, "fight"
        r.fight = F.new(r.p, r.stage, false, true)
      else
        phos.ui.toast(T("集齐三枚徽章开启首领连战", "Earn three badges to unlock Boss Rush"))
      end
    elseif key("m") then
      r.mode, r.index, r.family = "armory", 1, math.max(1, r.p.set[1])
    elseif key("y") then
      r.elite = not r.elite
    elseif key("h") then
      r.mode, r.index = "relic", 1
    elseif key("z") then
      r.mode, r.index = "forge", 1
    elseif key("x") then
      r.mode, r.index = "skill", 1
    elseif key("b") then
      refresh()
      r.mode, r.slot = "slots", r.active
    elseif key("c") and r.p.cleared then
      r.confirm = "cycle"
    end
  elseif r.mode == "armory" then
    if key("left") or key("right") then
      r.index = (r.index - 1 + delta) % 3 + 1
    else
      r.family = (r.family - 1 + delta) % 3 + 1
    end
    if key("b") then
      r.mode = "camp"
      return
    end
    local changed = false
    if key("a") then
      changed = A.wear(r.p, r.index, r.family)
    elseif key("x") then
      A.auto(r.p, r.index)
      changed = true
    elseif key("z") then
      changed = A.roll(r.p, r.index, r.family, phos.sys.random)
    else
      return
    end
    if changed and persist() then
      sound("heal")
    else
      sound("hurt")
    end
  elseif r.mode == "relic" then
    r.index = (r.index - 1 + delta) % #G.relics + 1
    if key("b") then
      camp()
    elseif key("a") then
      if G.bind(r.p, r.index) then
        if persist() then
          sound("heal")
        end
      else
        sound("hurt")
      end
    end
  elseif r.mode == "forge" or r.mode == "skill" then
    local skill = r.mode == "skill"
    r.index = (r.index - 1 + delta) % (skill and #G.skills or #G.items) + 1
    if key("b") then
      camp()
    elseif key("a") then
      if G.upgrade(r.p, r.index, skill) then
        if persist() then
          sound("heal")
        end
      else
        sound("hurt")
      end
    end
  elseif key("a") or key("b") then
    if not r.saved and not write(r.active, r.p) then
      return
    end
    if key("a") then
      r.fight = F.new(r.p, r.stage, r.elite, r.trial)
      r.mode = "fight"
    else
      camp()
    end
  end
end

function draw()
  view(r)
end
