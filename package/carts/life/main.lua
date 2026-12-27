local Board = require("board")
local Patterns = require("patterns")
local Panel = require("panel")
local Music = require("music")

local View = require("view")
local checkpoint
local SOUP_DENSITY = 28     -- 初始随机汤密度（%）
local GENERATION_TIME = 0.12  -- 每代用时（秒），约 8 代/秒

local board
local cursor_x, cursor_y
local pattern_index
local running
local tick

local function stamp_at_cursor()
  local pattern = Patterns.get(pattern_index)
  if not pattern then return end
  board:stamp(pattern.rows, cursor_x, cursor_y)
end

function init()
  local _, pattern_err = Patterns.load()
  if pattern_err then print("[life] " .. pattern_err) end
  board = Board.new(Board.W, Board.H)
  board:soup(SOUP_DENSITY, phos.sys.random)
  checkpoint=board:checkpoint()
  View.init()
  cursor_x, cursor_y = math.floor(Board.W / 2), math.floor(Board.H / 2)
  pattern_index = 1
  running = true
  tick = 0
  -- 把"每代用时"交给 `~` 调试台：实时改成快/慢放（见 phos.debug.number）
  phos.debug.number({ zh = "每代用时", en = "Gen interval" },
                    function() return GENERATION_TIME end,
                    function(v) GENERATION_TIME = v end,
                    { min = 0.02, max = 1.0, step = 0.01 })
  phos.audio.music(Music)  -- 缓慢环境音（主机在换卡/拔卡时会自动停）
  phos.observe{
    rule = function() return Board.rules[board.rule].name end,
    generation = function() return board.generation end,
    population = function() return board.population end,
    running = function() return running end,
    cursor_x = function() return cursor_x end,
    cursor_y = function() return cursor_y end,
    grid_w = Board.W,
    grid_h = Board.H,
    patterns = function() return Patterns.count() end,
    soup_density = SOUP_DENSITY,
    cell_0_0 = function() return board:get(0, 0) end,
  }
end

function update(dt)
  local pressed=phos.input.pressed
  if pressed("z") then
    board.rule=board.rule%#Board.rules+1
    running=false
  elseif pressed("c") then
    checkpoint=board:checkpoint()
    phos.ui.toast(phos.lang.pick({zh="已记录实验起点",en="Sample recorded"}))
  elseif pressed("h") then
    board:restore(checkpoint)
    running=false
  elseif pressed("space") then
    board:soup(SOUP_DENSITY, phos.sys.random)
    running=false
  end
  -- 光标
  if phos.input.pressed("left") then cursor_x = (cursor_x - 1) % Board.W end
  if phos.input.pressed("right") then cursor_x = (cursor_x + 1) % Board.W end
  if phos.input.pressed("up") then cursor_y = (cursor_y - 1) % Board.H end
  if phos.input.pressed("down") then cursor_y = (cursor_y + 1) % Board.H end

  if phos.input.pressed("a") then
    board:poke(cursor_x, cursor_y)
    phos.audio.beep(660, 0.03, { wave = "square", volume = 0.18 })
  end
  if phos.input.pressed("b") then
    stamp_at_cursor()
    phos.audio.beep(330, 0.08, { wave = "triangle", volume = 0.22, sweep = 520 })
  end
  if phos.input.pressed("y") then
    pattern_index = pattern_index + 1
    if pattern_index > Patterns.count() then pattern_index = 1 end
    phos.audio.beep(520, 0.03, { wave = "square", volume = 0.16 })
  end
  if phos.input.pressed("select") then
    board:clear()
    phos.audio.beep(120, 0.12, { wave = "noise", volume = 0.2 })
  end
  if phos.input.pressed("start") then
    running = not running
    phos.audio.beep(running and 880 or 440, 0.06, { wave = "square", volume = 0.2 })
  end

  -- 单步：暂停时按 X 推进一代
  if phos.input.pressed("x") then
    running = false
    board:step()
    phos.audio.beep(740, 0.03, { wave = "square", volume = 0.16 })
  end

  if running then
    tick = tick + dt
    while tick >= GENERATION_TIME do
      tick = tick - GENERATION_TIME
      board:step()
    end
  else
    tick = 0
  end
end

function draw()
  View.draw(board, cursor_x, cursor_y, running, checkpoint.generation)
  Panel.draw({
    rule=Board.rules[board.rule].name,
    generation = board.generation,
    population = board.population,
    running = running,
    pattern = Patterns.label(Patterns.get(pattern_index)),
    cursor_x = cursor_x,
    cursor_y = cursor_y,
  })
end

-- 观测在 init 里用 phos.observe 声明（字段为函数，查询时求值）
