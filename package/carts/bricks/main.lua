local Game = require("game")
local View = require("view")
local Sfx = require("sfx")

local Music = require("music")

local game
local board           -- 排行榜（引擎负责排序/截断/存档键）
local reported        -- 本局是否已提交过纪录

local function report_score()
  if reported then return end
  reported = true
  local before = board:best()
  board:add(game.score)
  if game.score > 0 and board:best() > before then
    phos.sys.log(string.format("new record: %d", game.score))
  end
end

local function restart()
  phos.scene.clear()
  game:restart()
  reported = false
end

-- 暂停浮窗交给场景栈：pause_world 冻结世界、audio_pause 暂停音频，出栈自动恢复
local function pause_update(dt)
  if phos.input.pressed("start") or phos.input.pressed("b") then
    phos.scene.pop()
  elseif phos.input.pressed("select") then
    restart()
  end
end

local function pause_draw()
  View.pause(game.score, board:best())
end

function init()
  View.init()
  board = phos.score.new{ max = 1, key = "best" }
  game = Game.new()
  -- 把本卡带的可调常数交给 `~` 调试台（见 phos.debug.number）
  for _, t in ipairs(Game.tunables()) do
    phos.debug.number(t.name, t.get, t.set, { min = t.min, max = t.max, step = t.step })
  end
  reported = false
  phos.audio.music(Music)
  phos.observe{
    score = function() return game.score end,
    best = function() return board:best() end,
    lives = function() return game.lives end,
    level = function() return game.level end,
    state = function() return game.state end,
    paused = function() return phos.scene.depth() > 0 end,
    charge = function() return game.charge end,
    pierce = function() return game.pierce end,
    bricks_left = function() return game.bricks_left end,
    paddle_x = function() return math.floor(game.paddle_x) end,
    ball_x = function() return math.floor(game.ball_x + 0.5) end,
    ball_y = function() return math.floor(game.ball_y + 0.5) end,
    field_w = Game.W,
    field_h = Game.H,
  }
end

function update(dt)
  if phos.input.pressed("start") and phos.scene.depth() == 0 then
    phos.scene.push{
      id = "pause", modal = true, pause_world = true, audio_pause = true,
      update = pause_update, draw = pause_draw,
    }
  end

  if phos.input.pressed("select") then restart() end

  if phos.input.down("left") then game:move_paddle(-1, dt) end
  if phos.input.down("right") then game:move_paddle(1, dt) end

  if phos.input.pressed("a") then
    if game.state == "gameover" then
      restart()
    elseif game:launch() or game:overdrive() then
      Sfx.launch()
    end
  end

  local events = game:update(dt)
  if events.paddle then Sfx.paddle() end
  if events.wall then Sfx.wall() end
  if events.brick then Sfx.brick(events.brick) end
  if events.cleared then Sfx.cleared() end
  if events.dead then Sfx.dead() end
  if events.gameover then
    Sfx.gameover()
    report_score()
  end
end

function draw() View.draw(game, board) end
