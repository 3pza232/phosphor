local Game = require("game")
local View = require("view")
local Sfx = require("sfx")
local Music = require("music")

local game, reported

local function save_best()
  if phos.save.available() then phos.save.write("best", tostring(game.best)) end
end

local function restart()
  phos.scene.clear()
  game:reset_run()
  reported = false
end

-- 暂停浮窗交给场景栈：pause_world 冻结世界、audio_pause 暂停音频，出栈自动恢复。
-- 卡带因此不再维护 paused 标志，也不会漏掉"恢复时该不该解除音频暂停"
local function pause_update(dt)
  if phos.input.pressed("start") or phos.input.pressed("b") then
    phos.scene.pop()
  elseif phos.input.pressed("select") then
    restart()
  end
end

local function pause_draw()
  View.pause(game.score, game.best)
end

function init()
  View.init()
  local _, _, play_w = phos.screen.playfield()
  local view_w = play_w  -- 已扣掉侧栏与分隔线
  game = Game.new(view_w)
  -- 把本卡带的可调常数交给 `~` 调试台（见 phos.debug.number）
  for _, t in ipairs(Game.tunables()) do
    phos.debug.number(t.name, t.get, t.set, { min = t.min, max = t.max, step = t.step })
  end
  local saved = phos.save.read("best")
  if saved then game.best = tonumber(saved) or 0 end
  phos.audio.music(Music)
  phos.observe{
    status = function() return game:status() end,
    paused = function() return phos.scene.depth() > 0 end,
    view_w = view_w,
  }
end

function update(dt)

  if game.state == "over" then
    if not reported then
      reported = true
      save_best()
    end
    if phos.input.pressed("start") then restart() end
    return
  end

  if phos.input.pressed("start") and phos.scene.depth() == 0 then
    phos.scene.push{
      id = "pause", modal = true, pause_world = true, audio_pause = true,
      update = pause_update, draw = pause_draw,
    }
  end
  if phos.input.pressed("select") then restart() end

  -- 输入 → 意图：跳是"按住更高、松手更矮"，所以按下与松开各管一半
  if phos.input.pressed("up") or phos.input.pressed("a") then
    if game:jump() then Sfx.jump() end
  end
  if phos.input.released("up") or phos.input.released("a") then
    game:release_jump()
  end
  game:hold_down(phos.input.down("down"))   -- 地面上是蹲，空中是急速下落

  local events = game:update(dt)
  if events.land then Sfx.land() end
  if events.milestone then Sfx.milestone() end
  if events.stage ~= nil then Sfx.stage(events.stage) end
  if events.death then Sfx.death() end
  if events.gameover then Sfx.gameover() end
  if events.trick then Sfx.milestone() end
end

-- 天空：白天的太阳与流云、夜里的月亮与星空，都慢慢向后飘（比地面慢）
function draw() View.draw(game) end
