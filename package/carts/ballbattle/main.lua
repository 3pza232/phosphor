-- main.lua —— 入口：把输入翻成"意图"、用**摄像机**跟随玩家取景。规则全在 game.lua。
-- 营养区用金色，玩家与危险目标用冷暖色区分。
local Game = require("game")
local Panel = require("panel")

local Ocean = require("ocean")
local game
local cart = {}
local rng          -- 主机种子驱动
local camera = {}
local function follow(dt)
  local state = game:status()
  local size = math.max(.86, math.min(4, .64 + state.size / 8))
  local function approach(cur, target, speed)
    return target + ((cur or target) - target) * math.exp(-speed * dt)
  end
  camera.scale = approach(camera.scale, size, 2.5)
  camera.x = approach(camera.x, state.px, 8)
  camera.y = approach(camera.y, state.py, 8)
end

local function new_game(endless)
  camera = {}
  game = Game.new(rng, endless)
  follow(0)
end

local board              -- 最高分排行榜（引擎负责排序/截断/存档键）

local function best_score() return board:best() end

-- 结算：分数线只增不减（吃的 + 体格峰值）。**当前分一越过历史最高就记下并落盘**，
-- 于是"主动退出"（拔卡 / 关机）与死亡走同一条路——高手不想玩了退出也不会白打。
-- 生命期里只在刷新纪录时才写盘（吃一个食物才涨一次分），不会形成每帧 IO
local function settle()
  local sc = game:status().score
  if sc > board:best() then board:add(sc) end  -- 只增不减；写盘由 phos.score 负责
end

function init()
  rng = function(a, b)
    if a == nil then return phos.sys.random(0, 9999) / 10000 end
    return phos.sys.random(a, b)
  end
  -- 新玩法的"手感旋钮"交给 `~` 调试台实时微调（随界面语言）
  local GRP = { zh = "分裂 / 合并", en = "Split / Merge" }
  phos.debug.number({ zh = "分裂最小半径", en = "Split min r" },
    function() return Game.SPLIT_MIN end, function(v) Game.SPLIT_MIN = v end,
    { min = 1, max = 8, step = 0.1, group = GRP })
  phos.debug.number({ zh = "细胞上限", en = "Max cells" },
    function() return Game.MAX_CELLS end, function(v) Game.MAX_CELLS = math.floor(v) end,
    { min = 1, max = 32, step = 1, group = GRP })
  phos.debug.number({ zh = "合并等待(秒)", en = "Merge delay (s)" },
    function() return Game.MERGE_DELAY end, function(v) Game.MERGE_DELAY = v end,
    { min = 0, max = 30, step = 0.5, group = GRP })
  cart = phos.cart.info()
  board = phos.score.new{ max = 1, key = "best" }  -- 旧 "best" 存档兼容读入
  Ocean.init()
  new_game()
  phos.audio.music(require("music"))
  phos.observe{
    status = function() return game:status() end,
    view_scale = function() return camera.scale end,
    best = function() return board:best() end,
  }
end

function update(dt)
  settle()   -- 主动退出也算结算：不必等到死亡，分数刷新即记下

  if phos.input.pressed("y") and (game.time < 8 or not game.alive) then
    if game.alive then game.endless=not game.endless else new_game(not game.endless) end
    phos.audio.beep(260,.19,{wave="triangle",sweep=510,volume=.18})
    return
  end
  if not game.alive then
    if phos.input.pressed("a") then new_game(game.endless); phos.audio.beep(520, 0.06) end
    return
  end

  local dx = (phos.input.down("right") and 1 or 0) - (phos.input.down("left") and 1 or 0)
  local dy = (phos.input.down("down") and 1 or 0) - (phos.input.down("up") and 1 or 0)
  game:steer(dx, dy)

  if phos.input.pressed("x") and game:split() then
    phos.audio.beep(720,.12,{wave="triangle",sweep=280,volume=.16})
  end
  if phos.input.down("z") and game:eject() then
    phos.audio.beep(360,.06,{wave="sine",volume=.13,sweep=190})
  end
  local dash=phos.input.pressed("c")
  if dash or phos.input.pressed("space") then
    local ok=game:ability(dash)
    phos.audio.beep(ok and 265 or 120,.21,{wave="triangle",volume=.16,sweep=ok and 780 or 80})
  end
  local ev = game:update(dt)
  follow(dt)
  if ev.recharged then phos.audio.beep(620,.28,{wave="sine",sweep=1240}) end
  if ev.bloom then phos.audio.note("A4",{wave="sine",dur=.48,volume=.16}) end
  if ev.eat then phos.audio.beep(540+game.eaten%5*75,.085,{wave="sine",sweep=930,volume=.14}) end
  if ev.kill then phos.audio.beep(430,.15,{volume=.18,wave="triangle",sweep=850}) end
  if ev.won then phos.audio.note("D5",{wave="triangle",dur=.7,volume=.18}) end
  if ev.spike then phos.audio.beep(520, 0.14, { wave = "square", volume = 0.18, sweep = 900 }) end
  if ev.lost then phos.audio.beep(300, 0.12, { wave = "saw", volume = 0.14 }) end
  if ev.player_died then
    phos.audio.beep(140, 0.5, { sweep = 60, wave = "saw", volume = 0.22 })
  end
end

local Text = {
  zh = { score = "体格", time = "存活", cells = "分身", over = "被吞掉啦", won = "你是最大的球！",
         again = "按 %s 再来一局" },
  en = { score = "MASS", time = "TIME", cells = "CELLS", over = "EATEN", won = "YOU ARE THE BIGGEST",
         again = "press %s to play again" },
}

function draw()
  local C, S = phos.color, phos.screen
  local t = phos.lang.dict(Text)
  local px, py, pw, ph = S.playfield()
  local st = game:status()
  local tide, amber = game.tide, C.warning
  S.clear(C.white, C.background)
  if game.alive then Ocean.draw(game, camera) end
  -- 顶部读数：体格（当前体型）/ 存活 / 名次（按"家"）/ 分身数 / 坐标
  local board = game:leaderboard()
  local rank, total = 1, #board
  for i, e in ipairs(board) do if e.owner == "p" then rank = i break end end
  local band=C.surface
  S.fill(px,py,pw,1," ",C.white,band)
  local clock=game.endless and ("+"..math.floor(game.time)) or tostring(math.max(0,math.ceil(Game.ROUND-game.time)))
  S.print(px+1,py,string.format("%s %d   %ss   #%d/%d   %s %d   (%d,%d)",
    t.score,math.floor(st.size*20),clock,rank,total,t.cells,st.cells,math.floor(st.px),math.floor(st.py)),C.white)
  local offx,offy=math.floor(tide.x-st.px),math.floor(tide.y-st.py)
  local bar=math.floor(game.energy/10)
  S.fill(px,py+ph-1,pw,1," ",C.white,band)
  S.print(px+1,py+ph-1,"["..string.rep("#",bar)..string.rep(".",10-bar).."] "..math.floor(game.energy),C.cyan)
  S.print(px+21,py+ph-1,string.format("* %d/%d %02ds  X%+d  Y%+d",tide.gold,Game.QUOTA,math.ceil(tide.left),offx,offy),amber)
  if not game.alive then
    local bw,bh=38,9
    local bx,by=px+(pw-bw)//2,py+(ph-bh)//2
    local r=phos.ui.region(bx,by,bw,bh)
    r:clear(C.white,band)
    r:frame("")
    local title=st.won and t.won or game.finished and phos.lang.pick({zh="时间到",en="TIME UP"}) or t.over
    r:print(3,2,title,amber)
    r:print(3,4,string.format("%s %d    %.1fs",t.score,st.score,st.time),C.white)
    r:print(3,6,string.format(t.again,phos.input.key_name("a")).."   "..phos.input.key_name("y")..
      phos.lang.pick({zh=" 换模式",en=" MODE"}),C.cyan)
  end

  Panel.draw(game, cart, best_score())
end
