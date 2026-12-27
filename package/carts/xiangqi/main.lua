-- main.lua —— 中国象棋入口：选择界面 → 对局。规则全在 game.lua。
-- 颜色一律取自卡带色板（phos.color.*），不写死色值。
local Game = require("game")
local Panel = require("panel")

local Text = {
  zh = {
    menu_title = "对局设置", side = "执子", level = "电脑",
    red = "红（先行）", black = "黑", lv = { "简单", "老手", "超算" },
    menu_hint = "↑↓ 选择   ←→ 调整   %s 开始",
    your = "你的回合", theirs = "对方回合", check = "将军！",
    win = "你赢了！", lose = "你输了", drawn = "终局",
    exit = "[ESC] 返回卡带架",
  },
  en = {
    menu_title = "MATCH SETUP", side = "SIDE", level = "COMPUTER",
    red = "RED (first)", black = "BLACK", lv = { "EASY", "VETERAN", "SUPER" },
    menu_hint = "↑↓ SELECT   ←→ CHANGE   %s START",
    your = "YOUR TURN", theirs = "OPPONENT", check = "CHECK!",
    win = "YOU WIN", lose = "YOU LOSE", drawn = "GAME OVER",
    exit = "[ESC] back to shelf",
  },
}

local screen     -- "menu" / "play"
local menu = { row = 1, side = 1, level = 2 }   -- side: 1 红 / 2 黑；level: 1..3
local game
local cart = {}
local cf, cr = 4, 9     -- 光标（初始停在自己那方的将/帅上）
local PANEL_W = 26      -- manifest 里声明的侧栏宽度（选择界面临时收起）

local View = require("view")

local function rng(a, b)
  if a == nil then return phos.sys.random(0, 9999) / 10000 end
  return phos.sys.random(a, b)
end

local function begin_match()
  local side = (menu.side == 1) and "r" or "b"
  game = Game.new(rng, phos.sys.time, side, menu.level)
  cf, cr = 4, (menu.side == 1) and 9 or 0   -- 光标停在**自己那方的将/帅**上
  phos.panel.resize(PANEL_W)
  screen = "play"
  phos.audio.music(require("music"))   -- 选择界面不放音乐，进对局才放
end

function init()
  View.init()
  cart = phos.cart.info()
  menu.row, menu.side, menu.level = 1, 1, 2
  screen = "menu"
  game = nil
  phos.panel.resize(0)   -- 选择界面不需要侧栏：留着那条竖线会压在浮窗上
  phos.observe{
    screen = function() return screen end,
    paused = function() return phos.scene.depth() > 0 end,
    menu = function()
      if screen ~= "menu" then return nil end
      return { side = menu.side, level = menu.level, row = menu.row }
    end,
    status = function()
      if screen == "play" and game then return game:status() end
      return nil
    end,
    cursor = function() return cf .. "," .. cr end,
  }
end

-- ── 选择界面 ──────────────────────────────────────────────
local function update_menu()
  if phos.input.pressed("up") then menu.row = math.max(1, menu.row - 1) end
  if phos.input.pressed("down") then menu.row = math.min(2, menu.row + 1) end
  if phos.input.pressed("left") or phos.input.pressed("right") then
    local step = phos.input.pressed("right") and 1 or -1
    if menu.row == 1 then
      menu.side = ((menu.side - 1 + step) % 2) + 1
    else
      menu.level = ((menu.level - 1 + step) % 3) + 1
    end
    phos.audio.beep(620, 0.03)
  end
  if phos.input.pressed("start") then
    phos.audio.beep(760, 0.05)
    begin_match()
  end
end

local function draw_menu()
  local C, S = phos.color, phos.screen
  local t = phos.lang.dict(Text)
  S.clear()
  S.print(2, 1, phos.text.fit(cart.name, 24), C.orange)   -- 标题取 manifest 名（随界面语言）

  View.landscape()
  local bw = 34
  local box = phos.ui.modal(bw, 7, t.menu_title)

  local side_col = { C.red, C.white }
  local rows = {
    { t.side, menu.side == 1 and t.red or t.black, side_col[menu.side] },
    { t.level, t.lv[menu.level], C.cyan },
  }
  for i, row in ipairs(rows) do
    local y = box.y + 2 + i
    S.put(box.x + 3, y, menu.row == i and ">" or " ", C.yellow)
    S.print(box.x + 5, y, phos.text.pad(row[1], 8) .. "< " .. phos.text.pad(row[2], 10) .. " >", row[3])
  end
  -- 提示放在框**外**下方并居中：英文文案较长，塞进框里会顶穿右边界
  phos.ui.center_text(box.y + box.h + 1, string.format(t.menu_hint, phos.input.key_name("start")),
                      C.gray)
end

-- ── 对局 ─────────────────────────────────────────────────
local function pause_update(dt)
  if phos.input.pressed("start") or phos.input.pressed("b") then
    phos.scene.pop()
    phos.audio.beep(760, 0.04)
  end
end

local function pause_draw()
  phos.ui.render{
    screen = "pause", rect = { x = 20, y = 16, w = 40, h = 8 },
    kind = "box", title = phos.lang.shared().paused, border = "single", opaque = true, bg = "black",
    children = {
      { kind = "text", text = phos.input.key_name("start") .. phos.lang.pick({zh="  继续",en="  Resume"}) },
    },
  }
end

local function update_play(dt)
  -- Enter 暂停：交给场景栈（世界冻结、音频暂停、出栈自动恢复）
  if phos.input.pressed("start") and phos.scene.depth() == 0 then
    phos.scene.push{
      id = "pause", modal = true, pause_world = true, audio_pause = true,
      update = pause_update, draw = pause_draw,
    }
    phos.audio.beep(300, 0.04)
    return
  end

  if phos.input.pressed("backspace") then
    if game:undo() then phos.audio.beep(420, 0.05) else phos.audio.beep(240, 0.03) end
  end

  if game.over then return end   -- 终局不再重开（防误触）；回卡带架用 ESC

  local dir = game.player_side=="r" and 1 or -1
  local pressed = phos.input.pressed
  local dx = (pressed("right") and 1 or 0) - (pressed("left") and 1 or 0)
  local dy = (pressed("down") and 1 or 0) - (pressed("up") and 1 or 0)
  cf = math.max(0,math.min(8,cf+dir*dx))
  cr = math.max(0,math.min(9,cr+dir*dy))
  if pressed("h") then
    game:cancel()
    local m = game:hint()
    if m then cf,cr=m.f,m.r end
  end

  if phos.input.pressed("b") then game:cancel(); phos.audio.beep(300, 0.03) end
  if phos.input.pressed("a") and game.turn == game.player_side then
    local r = game:choose(cf, cr)
    if r == "selected" then phos.audio.beep(700, 0.03)
    elseif r == "moved" then phos.audio.beep(620, 0.05) else phos.audio.beep(260, 0.03) end
  end

  local ev = game:update(dt)
  if ev.ai_moved then phos.audio.beep(380, 0.05) end
  if game.over then phos.audio.beep(game.winner == game.player_side and 880 or 200, 0.4) end
end

local function draw_play()
  local C, S = phos.color, phos.screen
  local t = phos.lang.dict(Text)
  local px, py = S.playfield()

  S.clear()
  View.board(game,cf,cr)
  local sy = py + 42
  local st = game:status()
  if game.over then
    local res = (st.winner == st.player_side) and t.win or (st.winner and t.lose or t.drawn)
    S.print(px + 2, sy, res, C.yellow)
    S.print(px + 2, sy + 1, t.exit, C.dark_gray)
  else
    S.print(px + 2, sy, (st.turn == st.player_side) and t.your or t.theirs,
            (st.turn == st.player_side) and C.cyan or C.gray)
    if st.in_check then S.print(px + 2, sy + 1, t.check, C.red) end
  end
  -- 键位提示放侧栏最下面（见 panel.lua），棋盘下只留状态

  Panel.draw(game, cart)
end

function update(dt)
  if screen == "menu" then update_menu() else update_play(dt) end
end

function draw()
  if screen == "menu" then draw_menu() else draw_play() end
end

-- 观测在 init 里用 phos.observe 声明（字段为函数，查询时求值）
