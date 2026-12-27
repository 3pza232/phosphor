local Game = require("game")
local View = require("view")
local Sfx = require("sfx")
local Music = require("music")

local BLOCK = 2

-- 井内区左上角。井框画在它外面一圈（22×42），底下还留两行写等级与提示
local WELL_X, WELL_Y = 21, 2

-- 消行闪光 / 加分浮字的存在时长（秒）
local FLOAT_TIME = 0.9

local game
local board           -- 排行榜（引擎负责排序/截断/存档键）
local reported
local floats = {}          -- 加分浮字：{ text, x, y, t }
local timers = {}
local trail = nil          -- 硬降拖尾：{ x, from, to, t }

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
  floats, trail, timers = {}, nil, {}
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
  board = phos.score.new{ max = 1, key = "best" }
  game = Game.new()
  -- 把本卡带的可调常数交给 `~` 调试台（见 phos.debug.number）
  for _, t in ipairs(Game.tunables()) do
    phos.debug.number(t.name, t.get, t.set, { min = t.min, max = t.max, step = t.step })
  end
  reported = false
  floats, trail, timers = {}, nil, {}

  View.init()
  phos.audio.music(Music)
  phos.observe{
    state = function() return game.state end,
    paused = function() return phos.scene.depth() > 0 and 1 or 0 end,
    score = function() return game.score end,
    best = function() return math.max(board:best(), game.score) end,
    level = function() return game.level end,
    lines = function() return game.lines end,
    held = function() return game.held end,
    hold_used = function() return game.hold_used end,
    combo = function() return game.combo end,
    next_kind = function() return game.next_kind end,
    piece = function()
      if not game.piece then return nil end
      local cells = {}
      for i, c in ipairs(game.piece.cells) do cells[i] = { c[1], c[2] } end
      return { kind = game.piece.kind, x = game.piece.x, y = game.piece.y,
               cells = cells, ghost_y = game:ghost_y() }
    end,
    board = function()
      local rows = {}
      for y = 1, Game.H do
        local line = {}
        for x = 1, Game.W do line[x] = game.board[y][x] or "." end
        rows[y] = table.concat(line)
      end
      return rows
    end,
    layers = function() return #phos.layer.order() end,
  }
end

-- 左右移动：点按走一格，按住先慢后快。连发的"快慢"直接取主机的按住时长，
-- 不必自己存延迟（这也是 phos.input.duration 存在的理由）
local function move_repeat(dt, key, dir)
  if not phos.input.down(key) then
    -- 松开就把计时清零：留着的"欠账"会在下一次点按时一次性补成几十格，
    -- 方块直接被甩到墙上
    timers[key] = 0
    return
  end
  if phos.input.pressed(key) then
    if game:move(dir) then Sfx.move() end
    return
  end
  timers[key] = (timers[key] or 0) + dt
  local gap = math.max(0.035, 0.16 - phos.input.duration(key) * 0.25)
  while timers[key] >= gap do
    timers[key] = timers[key] - gap
    if game:move(dir) then Sfx.move() end
  end
end

local function add_float(text, x, y)
  floats[#floats + 1] = { text = text, x = x, y = y, t = FLOAT_TIME }
end

local function play(ev)
  if ev.locked then Sfx.lock() end
  if ev.cleared and ev.cleared > 0 then
    Sfx.clear(ev.cleared)
    add_float(string.format("+%d", ev.gain), WELL_X + Game.W - 4, WELL_Y + 8)
  end
  if ev.levelup then Sfx.levelup() end
  if ev.gameover then
    Sfx.gameover()
    report_score()
  end
end

function update(dt)
  if phos.input.pressed("start") and phos.scene.depth() == 0 then
    phos.scene.push{
      id = "pause", modal = true, pause_world = true, audio_pause = true,
      update = pause_update, draw = pause_draw,
    }
  end
  if phos.input.pressed("select") then restart() end

  for i = #floats, 1, -1 do
    floats[i].t = floats[i].t - dt
    floats[i].y = floats[i].y - dt * 4
    if floats[i].t <= 0 then table.remove(floats, i) end
  end
  if trail then
    trail.t = trail.t - dt
    if trail.t <= 0 then trail = nil end
  end

  if game.state == "gameover" then
    if phos.input.pressed("a") then restart() end
    return
  end

  if phos.input.pressed("c") and game:hold() then
    Sfx.rotate()
    if game.state == "gameover" then play({gameover = true}) end
    return
  end
  move_repeat(dt, "left", -1)
  move_repeat(dt, "right", 1)
  if phos.input.pressed("up") or phos.input.pressed("x") then
    if game:rotate(1) then Sfx.rotate() end
  end
  if phos.input.pressed("z") then
    if game:rotate(-1) then Sfx.rotate() end
  end

  game.soft = phos.input.down("down")
  if phos.input.pressed("space") and game.piece then
    -- 落点与列号要在落底**之前**记下：硬降会把这一块写进棋盘、并把下一块换上来
    local from_y, trail_x = game.piece.y, WELL_X + (game.piece.x - 1) * BLOCK
    local dist = game:hard_drop()
    if dist > 0 then
      trail = { x = trail_x, from = from_y, to = from_y + dist, t = 0.18 }
      Sfx.hard_drop()
    end
    play({ locked = true, gameover = game.state == "gameover" })
    return
  end

  play(game:update(dt))
end

function draw() View.draw(game, board, trail, floats) end
