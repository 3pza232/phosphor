local Game = require("game")
local View = require("view")
local Sfx = require("sfx")
local Music = require("music")

local game
local cart = {}
local board           -- 最高分排行榜（引擎负责排序/截断/存档键）
local reported, flash = false, 0

local function save_best()
  board:add(math.max(game.best or 0, game.score))
end

local function restart()
  phos.scene.clear()
  game:reset_run()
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
  View.pause(game.score, game.best)
end

function init()
  View.init()
  cart = phos.cart.info()
  board = phos.score.new{ max = 1, key = "best" }
  game = Game.new()
  -- 把本卡带的可调常数交给 `~` 调试台（见 phos.debug.number）
  for _, t in ipairs(Game.tunables()) do
    phos.debug.number(t.name, t.get, t.set, { min = t.min, max = t.max, step = t.step })
  end
  game.best = board:best()
  phos.audio.music(Music)
  phos.observe{
    score = function() return game.score end,
    best = function() return game.best end,
    level = function() return game.level end,
    lives = function() return game.lives end,
    bounty = function() return game.bounty end,
    fruit = function() return game.fruit end,
    state = function() return game.state end,
    paused = function() return phos.scene.depth() > 0 end,
    player_c = function() return game.player.c end,
    player_r = function() return game.player.r end,
    dots_left = function() return game.dots_left end,
    ghosts = function() return game:status().ghosts end,
  }
end

function update(dt)
  flash = flash + dt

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

  -- 输入 → 意图：这里只回答"哪个键按下了"，能不能转向由规则判定
  if phos.input.pressed("left") then game:turn(-1, 0) end
  if phos.input.pressed("right") then game:turn(1, 0) end
  if phos.input.pressed("up") then game:turn(0, -1) end
  if phos.input.pressed("down") then game:turn(0, 1) end

  local events = game:update(dt)
  if events.eat then Sfx.chomp(game.player.chomp) end
  if events.power then Sfx.power() end
  if events.ghost then Sfx.ghost() end
  if events.bonus or events.fruit then Sfx.bonus() end
  if events.death then Sfx.death() end
  if events.cleared then Sfx.cleared() end
  if events.gameover then Sfx.gameover() end
  if game.score > game.best then game.best = game.score end
end

function draw() View.draw(game, cart, board, flash) end
