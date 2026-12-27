local Game = require("game")
local C, key = phos.color, phos.input.key_name
local Hud = {}
local function tr(zh, en) return phos.lang.pick({ zh = zh, en = en }) end
local function center(v, y, s, color, scale)
  v.text:print(40 - phos.text.width(s) * (scale or 1) // 2, y, s, color, nil, scale)
end
local function button(k) return "[" .. key(k) .. "]" end

local function title(v, best)
  local p, t = v.dst, v.text
  p:rect(218, 27, 164, 171, C.black, 0.91)
  p:rect(218, 27, 36, 2, C.cyan)
  p:rect(255, 27, 9, 2, C.cyan, 0.5)
  t:print(46, 8, tr("西港", "WEST BAY"), C.orange)
  t:print(46, 11, tr("怪兽上岸", "LANDFALL"), C.white, nil, 3)
  t:print(46, 16, tr("L A N D F A L L", "FIND YOUR CALF"), C.cyan)
  p:rect(230, 93, 136, 1, C.dark_gray)
  t:print(46, 21, tr("一声短哨把你吵醒了。", "A whistle wakes you."), C.white)
  t:print(46, 24, tr("小家伙肚子饿的时候，", "Your calf makes that sound"), C.gray)
  t:print(46, 26, tr("总爱这么叫。", "when it wants food."), C.gray)
  t:print(46, 29, tr("可这回，声音是从塔里来的。", "It came from that tower."), C.orange)
  local start = button("a") .. tr("  上岸", "  PLAY")
  t:print(46, 34, start, C.cyan, nil, phos.text.width(start) <= 14 and 2 or 1)
  t:print(46, 38, string.format("RECORD  %07d", best), C.gray)
end

local function radar(p, g)
  local x, y = 367, 33
  p:rect(x - 26, y - 26, 53, 53, C.black, 0.87)
  for i = -2, 2 do
    p:rect(x + i * 8, y - 24, 1, 49, C.dark_gray, 0.46)
    p:rect(x - 24, y + i * 8, 49, 1, C.dark_gray, 0.46)
  end
  local function point(b) return x + math.floor(b.x * 0.43), y - math.floor(b.z * 0.43) end
  for _, b in ipairs(g.buildings) do
    if b.hp > 0 then
      local u, w = point(b)
      if b.kind == "block" then
        p:rect(u - 1, w - 1, 3, 3, C.dark_gray)
      else
        p:disc(u, w, 2, b.shield and C.blue or C.orange)
      end
    end
  end
  for _, s in ipairs(g.strikes) do
    local u, w = point(s)
    p:disc(u, w, 3, C.red, 0.73)
  end
  if g.jet then
    local jx, jz = point(g.jet)
    if math.abs(jx - x) < 25 and math.abs(jz - y) < 25 then p:disc(jx, jz, 2, C.red) end
  end
  local u, w = point(g)
  p:line(u, w, u + math.floor(6 * math.sin(g.yaw)), w - math.floor(6 * math.cos(g.yaw)), C.cyan)
  p:disc(u, w, 2, C.cyan)
  p:rect(x - 26, y - 26, 8, 1, C.gray)
  p:rect(x + 19, y + 26, 8, 1, C.gray)
end

local function info(v, g)
  local p, t = v.dst, v.text
  if g.hurt > 0 then p:rect(0, 0, 400, 225, C.red, g.hurt * 0.58) end
  p:rect(7, 7, 119, 33, C.black, 0.89)
  p:rect(7, 7, 2, 33, C.cyan)
  local function gauge(y, name, value, limit, ink)
    t:print(3, y, name, ink)
    p:rect(40, y * 5, 60, 4, C.dark_gray)
    p:rect(40, y * 5, math.floor(value / limit * 60), 4, ink)
    t:print(21, y, tostring(value), C.white)
  end
  gauge(2, tr("生命", "HP"), g.hp, g.max, g.hp < 35 and C.red or C.cyan)
  gauge(4, tr("能量", "EN"), g.power, 100, C.yellow)
  p:rect(40 + math.floor(60 * Game.cost / 100), 19, 1, 6, C.white)
  t:print(3, 6, string.format("%07d   x%d", g.score, math.min(5, math.max(1, g.combo))), C.white)
  radar(p, g)
  local b, dist = Game.nearest(g)
  if b then
    local name = b.kind == "heart" and tr("控制中心", "CORE") or tr("声呐塔", "SONAR")
    local angle = math.atan(b.x - g.x, b.z - g.z) - g.yaw
    local dir = math.cos(angle) > 0.985 and "  " or math.sin(angle) > 0 and " >" or "< "
    local text = string.format(
      "%02d/03   %s %d   %dm %s",
      g.stage,
      name,
      (g.targets[#g.targets].shield and g.remaining - 1 or g.remaining),
      math.floor(dist),
      dir
    )
    p:rect(131, 7, 138, 16, C.black, 0.88)
    center(v, 2, text, C.white)
    p:rect(143, 19, 114, 2, C.dark_gray)
    p:rect(143, 19, math.ceil(114 * b.hp / b.max), 2, C.orange)
    local x, y, _, ok = v.cam:project(b.x, b.h + 6, b.z)
    if ok and y >= 30 and x > 9 and x < 391 then
      x, y = math.floor(x), math.floor(y)
      p:glow(x, y, 14, C.orange, 0.75)
      for k = 0, 2 do
        p:line(x - 5, y + k - 4, x, y + k, C.yellow)
        p:line(x, y + k, x + 5, y + k - 4, C.yellow)
      end
    end
  end
  local warning = false
  for _, s in ipairs(g.strikes) do
    if not s.fired and (g.x - s.x) ^ 2 + (g.z - s.z) ^ 2 < Game.radius ^ 2 then warning = true end
  end
  if g.intercept > 0 then
    p:rect(123, 45, 154, 10, C.black, 0.9)
    center(v, 9, tr("拦截成功   +800   能量 +30", "INTERCEPT   +800   EN +30"), C.cyan)
  elseif g.jet and g.jet.t < 2.25 then
    p:rect(123, 45, 154, 10, C.black, 0.9)
    center(v, 9, tr("截击机   吐息击落或冲撞", "DIVE   BEAM OR RAM"), C.yellow)
  end
  if warning then
    p:rect(132, 32, 136, 10, C.black, 0.94)
    center(v, 7, tr("炮击锁定   冲撞闪避", "INCOMING   DASH NOW"), C.orange)
  elseif g.time < 4 then
    p:rect(98, 180, 204, 12, C.black, 0.85)
    local messages = {
      tr("穿过港区，摧毁橙色声呐塔", "Cross the docks. Smash the orange tower."),
      tr("两座塔会同时开火，转向躲开", "Twin towers. Turn to dodge salvos."),
      tr("先拆掉两座塔，才能打掉护盾", "Break both towers to expose the core."),
    }
    center(v, 37, messages[g.stage], C.white)
  end
  p:rect(0, 202, 400, 23, C.black, 0.93)
  p:rect(0, 202, 400, 1, C.dark_gray)
  local function hint(x, k, name, c) t:print(x, 42, phos.text.fit(button(k) .. " " .. name, 12), c) end
  hint(2, "a", tr("爪击", "CLAW"), C.white)
  hint(
    15,
    "x",
    g.cool > 0 and string.format("%.1fs", math.ceil(g.cool * 10) / 10) or tr("冲撞", "DASH"),
    g.cool > 0 and C.gray or C.white
  )
  hint(28, "z", tr("吐息", "BEAM"), g.power >= Game.cost and C.cyan or C.gray)
  hint(41, "c", tr("追踪", "TRACK"), C.orange)
  t:print(55, 42, phos.text.fit(key("left") .. "/" .. key("right") .. tr(" 转向", " TURN"), 24), C.white)
  center(
    v,
    44,
    phos.text.fit(
      key("up")
        .. "/"
        .. key("down")
        .. tr(" 移动   摧毁回能   吐息消耗 60   ", " MOVE   BREAK TO CHARGE   BEAM 60   ")
        .. button("start")
        .. tr(" 暂停", " PAUSE"),
      78
    ),
    C.gray
  )
end

local function panel(v)
  v.dst:rect(50, 56, 300, 113, C.black, 0.94)
  v.dst:rect(50, 56, 300, 1, C.cyan)
end

function Hud.pause(v)
  panel(v)
  center(v, 14, tr("游戏暂停", "PAUSED"), C.cyan, 2)
  center(
    v,
    20,
    tr("按住追踪转向最近的目标，前进靠近", "Hold track to face the nearest target. Move in."),
    C.white
  )
  center(
    v,
    23,
    tr("第三爪横扫四周，冲撞时免疫炮击", "Every third claw sweeps. Dash through strikes."),
    C.white
  )
  center(
    v,
    26,
    tr(
      "拆楼能回血，四秒内连续拆楼有加分",
      "Demolition heals. Chain hits within 4s for score."
    ),
    C.gray
  )
  center(v, 30, button("start") .. tr("  继续", "  RESUME"), C.cyan)
end

function Hud.draw(v, g, best)
  if g.mode == "title" then return title(v, best) end
  if g.mode == "play" or g.mode == "clear" then return info(v, g) end
  panel(v)
  if g.mode == "evolve" then
    center(v, 14, tr("选择升级", "EVOLVE"), C.cyan, 2)
    center(
      v,
      19,
      g.stage == 1
          and tr(
            "塔里只有一台播放器。对岸又响起了哨声。",
            "A recording. Another whistle comes from across the bay."
          )
        or tr(
          "两座塔放的都是录音。海湾尽头有只铁笼。",
          "More recordings. You spot a cage beyond the towers."
        ),
      C.white
    )
    center(
      v,
      23,
      key("left")
        .. "/"
        .. key("right")
        .. tr(" 选择    两项均恢复 25 生命", "    Both restore 25 HP"),
      C.gray
    )
    v.text:print(18, g.choice == 1 and 26 or 28, ">", C.cyan)
    center(
      v,
      26,
      tr("甲壳   生命上限 +40", "CARAPACE    +40 MAX HP"),
      g.choice == 1 and C.cyan or C.gray
    )
    center(
      v,
      28,
      tr("利爪   基础伤害 +45%", "CLAWS    +45% BASE DAMAGE"),
      g.choice == 2 and C.cyan or C.gray
    )
    center(v, 31, button("a") .. tr("  前往下一区", "  CROSS THE STRAIT"), C.orange)
  else
    local won = g.mode == "won"
    center(
      v,
      14,
      won and tr("找到了", "REUNITED") or tr("挑战失败", "DEFEAT"),
      won and C.cyan or C.red,
      2
    )
    center(
      v,
      19,
      won
          and tr(
            "笼门开了。小家伙扑过来，咬住了你的尾巴。",
            "The cage opens. Your calf grabs your tail."
          )
        or tr("岸上的炮火把你逼回了海里。", "The guns drove you back into the sea."),
      C.white
    )
    center(
      v,
      22,
      won and tr("它又吹了声口哨。看来是真饿了。", "Another whistle. Time for lunch.")
        or tr(
          "冲撞可以穿过炮击。撞碎街区补充能量。",
          "Dash through strikes. Crush blocks for energy."
        ),
      C.gray
    )
    center(
      v,
      26,
      string.format("SCORE %07d    RUINS %02d    CHAIN %02d", g.score, g.ruins, g.bestCombo),
      C.yellow
    )
    center(v, 30, button("a") .. tr("  再来一局", "  RETRY"), C.cyan)
  end
end
return Hud
