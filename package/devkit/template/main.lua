local Game = require("game")
local View = require("view")
local game, cart

local function pause()
  phos.scene.push({
    id = "pause",
    modal = true,
    pause_world = true,
    audio_pause = true,
    draw = View.pause,
    update = function()
      local pressed = phos.input.pressed
      if pressed("start") or pressed("b") then
        phos.scene.pop()
      end
    end,
  })
end

function init()
  game, cart = Game.new(), phos.cart.info()
  -- 查询时读取当前对象，重开后无需重新登记。
  phos.observe({
    mode = function()
      return game.mode
    end,
    score = function()
      return game.score
    end,
    lives = function()
      return game.lives
    end,
    pos = function()
      return game.pos
    end,
    target = function()
      return game.target
    end,
    remaining = function()
      return game.time
    end,
    paused = function()
      return phos.scene.pause_world()
    end,
  })
end

function update(dt)
  local pressed = phos.input.pressed
  if game.mode == "won" or game.mode == "lost" then
    if pressed("a") then
      game = Game.new()
    end
    return
  end
  if pressed("start") then
    pause()
    return
  end
  local dx = (pressed("right") and 1 or 0) - (pressed("left") and 1 or 0)
  local event = Game.step(game, dt, dx, pressed("a"), phos.sys.random)
  if event then
    phos.audio.beep(event == "hit" and 880 or 150, 0.06, { volume = 0.15 })
  end
end

function draw()
  View.draw(game, cart)
end
