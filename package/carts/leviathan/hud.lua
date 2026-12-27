local Game, Combat = require("game"), require("combat")
local C, key = phos.color, phos.input.key_name
local Hud = {}
local P = require("panels")
local function tr(zh, en) return phos.lang.pick({ zh = zh, en = en }) end
local function center(v, y, s, color, scale)
  v.text:print(40 - phos.text.width(s) * (scale or 1) // 2, y, s, color, nil, scale)
end
local function button(k) return "[" .. key(k) .. "]" end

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
  for _, a in ipairs(g.units) do
    if a.hp > 0 then
      local x1, y1 = point(a)
      p:disc(x1, y1, a.kind == "hero" and 2 or 1, C.red)
    end
  end
  local u, w = point(g)
  p:line(u, w, u + math.floor(6 * math.sin(g.yaw)), w - math.floor(6 * math.cos(g.yaw)), C.cyan)
  p:disc(u, w, 2, C.cyan)
  p:rect(x - 26, y - 26, 8, 1, C.gray)
  p:rect(x + 19, y + 26, 8, 1, C.gray)
end

local function reticle(d, g)
  local x, y = 200, 112
  local ready = g.power >= g.cost and g.cast == 0
  local aligned = g.form.id == "prism" and Combat.aimed(g)
  local ink = aligned and (ready and P.teal or P.gold) or C.white
  local hit = g.beam and (g.beam.hit or g.beam.arc) and g.beam.life > 0.23
  local gap = hit and 5 or 3
  local function stroke(u, v, w, h)
    d:rect(u - 1, v - 1, w + 2, h + 2, P.ink, 0.85)
    d:rect(u, v, w, h, ink)
  end
  for sign = -1, 1, 2 do
    local offset = sign == 1 and gap or -gap - 3
    stroke(x + offset, y, 4, 1)
    stroke(x, y + offset, 1, 4)
    if hit then
      for side = -1, 1, 2 do
        for i = 2, 4 do
          d:rect(x + side * i - 1, y + sign * i - 1, 3, 3, P.ink, 0.8)
        end
        d:line(x + side * 2, y + sign * 2, x + side * 4, y + sign * 4, C.yellow)
      end
    end
  end
  if ready then stroke(x, y, 1, 1) end
end

local function info(v, g)
  local p, t = v.dst, v.text
  if g.hurt > 0 then p:rect(0, 0, 400, 225, C.red, g.hurt * 0.58) end
  P.panel(p, 7, 7, 119, 33, P.teal)
  p:rect(7, 7, 2, 33, C.cyan)
  local function gauge(y, name, value, limit, ink)
    t:print(3, y, name, ink)
    p:rect(40, y * 5, 60, 4, C.dark_gray)
    p:rect(40, y * 5, math.floor(value / limit * 60), 4, ink)
    t:print(21, y, tostring(value), C.white)
  end
  gauge(2, tr("生命", "HP"), g.hp, g.max, g.hp < 35 and C.red or C.cyan)
  gauge(4, tr("能量", "EN"), g.power, 100, C.yellow)
  p:rect(40 + math.floor(60 * g.cost / 100), 19, 1, 6, C.white)
  t:print(3, 6, string.format("%07d   x%d", g.score, math.min(5, math.max(1, g.combo))), C.white)
  radar(p, g)
  P.panel(p, 7, 43, 121, 36, P.gold)
  local function goal(i, icon, label, n, max)
    local c = n >= max and P.teal or P.gold
    local y = 8 + i * 2
    P.icon(p, 12, y * 5 - 1, n >= max and "check" or icon, c)
    t:print(5, y, label, C.white)
    P.bar(p, 59, y * 5 + 1, 18, n, max, c)
    t:print(16, y, i == 2 and (n .. "%/50%") or n .. "/" .. max, c)
  end
  goal(1, "tower", tr("地标", "Towers"), #g.targets - g.remaining, #g.targets)
  goal(2, "city", tr("破坏", "City"), math.floor(100 * g.ruins / #g.buildings), 50)
  goal(3, "unit", tr("部队", "Units"), g.kills + g.airKills, g.plan.quota)
  local b, dist = Game.nearest(g)
  if b and not g.secured then
    local name = b.unit and tr("部队", "UNIT")
      or b.kind == "block" and tr("建筑", "BLOCK")
      or b.kind == "heart" and tr("控制中心", "CORE")
      or tr("防御塔", "TOWER")
    local angle = math.atan(b.x - g.x, b.z - g.z) - g.yaw
    local dir = math.cos(angle) > 0.985 and "  " or math.sin(angle) > 0 and " >" or "< "
    local text = string.format(
      "%02d/06   %s %d   %dm %s",
      g.stage,
      name,
      (
        b.kind == "block" and (g.quota - g.ruins)
        or b.unit and (g.plan.quota - g.kills - g.airKills)
        or g.targets[#g.targets].shield and g.remaining - 1
        or g.remaining
      ),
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
    center(v, 9, tr("截击机   迎头冲撞", "DIVE   RAM THE JET"), C.yellow)
  end
  if g.secured then
    P.panel(p, 131, 8, 138, 25, P.teal)
    center(v, 3, tr("街区已攻破", "DISTRICT SECURED"), P.teal)
    center(v, 5, tr("[F] 结算   或继续破坏", "[F] Settle or keep playing"), C.white)
  elseif warning then
    p:rect(132, 32, 136, 10, C.black, 0.94)
    center(v, 7, tr("炮击锁定   冲撞闪避", "INCOMING   DASH NOW"), C.orange)
  elseif g.time < 4 then
    p:rect(98, 180, 204, 12, C.black, 0.85)
    center(
      v,
      37,
      g.stage == 1
          and tr("摧毁地标、半数建筑和指定数量的部队", "Towers + 50% city + unit quota")
        or g.stage % 3 == 0 and tr("先拆掉外围塔，再摧毁核心", "Break the towers, then the core")
        or tr("摧毁所有橙色防御塔", "Destroy all orange towers"),
      C.white
    )
  end
  p:rect(0, 201, 400, 24, C.black, 0.92)
  local f = g.form
  t:print(2, 41, tr("左键 连击", "LMB Combo"), C.white)
  t:print(
    15,
    41,
    tr("右键 ", "RMB ") .. tr(f.skill, f.spell) .. " " .. g.cost,
    g.power >= g.cost and g.cast == 0 and C[f.color] or C.gray
  )
  t:print(
    35,
    41,
    button("space") .. " " .. (g.cool > 0 and string.format("%.1fs", g.cool) or tr(f.dash, "Dash")),
    C.white
  )
  t:print(53, 41, button("c") .. tr(" 锁定", " Lock"), C.orange)
  t:print(66, 41, tr("ESC 暂停", "ESC Pause"), C.white)
  t:print(2, 43, tr("WASD 移动   鼠标转向", "WASD Move   Mouse Look"), C.gray)
  t:print(
    35,
    43,
    tr("击毁 ", "Kills ") .. (g.kills + g.airKills) .. "    " .. tr(f.name, f.en) .. "  LV." .. g.tier,
    C[f.color]
  )
  p:rect(338, 62, 57, 11, P.ink, 0.86)
  t:print(68, 13, string.format("WAVE %d/%d", g.wave, 1 + g.plan.waves), P.gold)
  if g.hero and g.hero.hp > 0 then
    t:print(3, 17, tr("精英机甲", "ACE"), C.red)
    p:rect(62, 85, 52, 4, C.black)
    p:rect(62, 85, math.ceil(52 * g.hero.hp / g.hero.max), 4, C.red)
  end
end
function Hud.draw(v, g)
  if g.mode == "play" then
    info(v, g)
    reticle(v.dst, g)
  end
end
return Hud
