local Game = require("game")
local View = require("view")
local Sfx = require("sfx")
local Music = require("music")

local game
local board

-- agent 观测：字段可以是函数，主机在 state.query 时求值——不必维护手写快照。
-- （等价于旧的 debug_state()，但这张表不会与真实状态脱节）
local function observe_state()
  phos.observe{
    won = function() return game.won end,
    chain = function() return game.chain end,
    window = function() return game.window end,
    score = function() return game.score end,
    alive = function() return game.alive end,
    length = function() return game:length() end,
    dir_x = function() return game.dx end,
    dir_y = function() return game.dy end,
    head_x = function() return game.body[1][1] end,
    head_y = function() return game.body[1][2] end,
    food_x = function() return game.food[1] end,
    food_y = function() return game.food[2] end,
    arena_w = Game.ARENA.w,
    arena_h = Game.ARENA.h,
    best = function() return board:best() end,
  }
end


function init()
  game = Game.new()
  board = phos.score.new{ max = 5, key = "scores" }
  phos.audio.music(Music)  -- 开机即播放本卡带的音乐
  -- 把"移动间隔"放进调试台的可调篮子：`~` 面板里拖滑条就能实时改速度
  phos.debug.number({ zh = "移动间隔", en = "Move interval" },
                    function() return game.move_interval end,
                    function(v) game.move_interval = v end,
                    { min = 0.03, max = 0.30, step = 0.005 })
  observe_state()
end

function update(dt)
  if not game.alive then
    -- 结束画面：Enter 重开。哪个键重开属于输入层，玩法模块不认这个键
    if phos.input.pressed("start") then
      game:reset()
      Sfx.start()
    end
    return
  end

  -- 输入 → 意图：方向键只翻译方向，180 度掉头由游戏规则自己挡
  if phos.input.pressed("left")  then game:turn(-1, 0) end
  if phos.input.pressed("right") then game:turn(1, 0) end
  if phos.input.pressed("up")    then game:turn(0, -1) end
  if phos.input.pressed("down")  then game:turn(0, 1) end

  local events = game:update(dt)
  if events.eaten then Sfx.eat() end
  if events.died or events.won then
    if game.score > 0 then board:add(game.score) end   -- 0 分不入榜（引擎接受 0，这里按玩法过滤）
    if events.died then Sfx.die() end
  end
end

function draw() View.draw(game, board) end
