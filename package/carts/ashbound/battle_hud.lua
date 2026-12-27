local W = require("widgets")
local Icons = require("icons")
local G = require("game")
local Art = require("art")
local fmt = string.format
local T, label, key = W.T, W.label, W.key
local put, box = W.put, W.box
local gauge = W.gauge
local rule, plate = W.rule, W.plate
local C = phos.color
local fg, dim, a, y, d = C.text, C.muted, C.accent, C.warning, C.danger

return function(r)
  local f = r.fight
  Art.sky(r.time, f.stage)
  Art.battle(f)
  local low = f.hp < f.max * 0.3
  local function meter(x, id, text, ratio, c)
    Icons.draw(x, 0, id, c, 1)
    put(x + 5, 1, text, c)
    gauge(x + 5, 3, 20, ratio, c)
  end
  meter(2, 15, T("生命 ", "HP ") .. f.hp .. "/" .. f.max, f.hp / f.max, low and d or a)
  meter(29, 16, T("魔力 ", "MP ") .. math.floor(f.mp) .. "/100", f.mp / 100, y)
  put(57, 1, (f.elite and "* " or "") .. label(G.maps[f.stage]), fg)
  put(
    57,
    3,
    fmt(f.trial and T("首领 %d / 4", "RUSH %d / 4") or T("第 %d / 3 波", "WAVE %d / 3"), f.wave),
    dim
  )
  local e = f.foes[1]
  if e and e.kind >= 3 then
    local boss = ({
      T("守卫", "Guard"),
      T("弩手", "Crossbowman"),
      T("捕鲸人", "Whaler"),
      T("炉厂老板", "Foreman"),
    })[e.kind - 2]
    put(2, 5, boss .. (e.enraged and T(" 狂暴", " RAGE") or ""), d)
    gauge(21, 5, 40, e.hp / e.max, d)
    local posture = e.broken and fmt(T("破防 %.1fs", "BREAK %.1fs"), e.stun) or T("破防", "Break")
    put(2, 6, posture, e.broken and a or y)
    for i = 1, G.breakLimit do
      box(21 + (i - 1) * 14, 6, 12, 1, e.broken and a or (e.pressure or 0) >= i and y or rule)
    end
    put(63, 5, math.ceil(e.hp) .. "/" .. e.max, fg)
    if e.ward and not e.broken then put(63, 6, T("刀气减半", "Wave RES 50%"), y) end
  else
    put(2, 5, fmt(T("剩余敌人  %d", "FOES  %d"), #f.foes), dim)
  end
  local function slot(i, k, skill, cd, full, cost)
    local x = 1 + (i - 1) * 20
    local lowMP = f.mp < cost
    local locked = skill == 2 and f.hp >= f.max
    local c = cd > 0 and dim or lowMP and d or locked and dim or a
    box(x, 35, 18, 5, plate)
    Icons.draw(x + 1, 35, 3 + skill, c, 1)
    put(x + 6, 35, phos.text.fit(key(k), 12), fg, plate)
    put(x + 6, 37, label(G.skills[skill]), c, plate)
    local status = cd > 0 and fmt("%.1fs", cd)
      or lowMP and T("魔力不足", "LOW MP")
      or locked and T("满血", "FULL")
      or skill == 3 and fmt("%d / 3", f.combo)
      or cost > 0 and ("MP " .. cost)
      or T("就绪", "READY")
    put(x + 6, 39, status, c, plate)
    gauge(x, 40, 18, 1 - cd / full, c)
  end
  slot(1, "a", 3, f.swing, G.skillValue[3](f.skill[3]), 0)
  slot(2, "z", 1, f.burst, G.waveCD, f.riposte > 0 and 0 or f.waveCost)
  slot(3, "x", 2, f.heal, G.healCD, G.healCost)
  slot(4, "space", 4, f.dash, G.skillValue[4](f.skill[4]), 0)
  local tips = {
    T("跳过冲击波", "Rage: jump shockwaves"),
    T("留意身后的箭", "Watch for return fire"),
    T("小心被吸走魔力", "Rage: MP drain"),
    T("两侧夹击", "Crossfire"),
  }
  local tip = f.hazard and T("小心落火！下劈打断或跳开", "Slam to interrupt or jump away")
    or f.quenched > 0 and T("已打断落火，可以反击", "Interrupted! Counter now")
    or f.riposte > 0 and fmt(
      T("反击 %.1fs   %s 五倍 / %s 不耗魔", "Counter %.1fs   %s x5 / %s free"),
      f.riposte,
      key("a"),
      key("z")
    )
    or e and e.broken and T("破防！伤害 +50%", "Broken! Damage +50%")
    or e and e.kind >= 3 and (e.enraged and tips[e.kind - 2] or T(
      "弹反、下劈与第三斩可破防",
      "Parry, slam or 3rd hit to break"
    ))
    or T("弹反后可接斩击或刀气", "Parry then slash or wave")
  local function action(x, k, name, cd, active)
    local status = active and T(" 生效", " ON") or cd > 0 and fmt(" %.1fs", cd) or ""
    put(x, 42, phos.text.fit(key(k) .. name .. status, 25), active and y or cd > 0 and dim or a)
  end
  action(2, "c", T("弹反", "Parry"), f.guardCD, f.guard > 0)
  action(28, "down", T("空中下劈", "Air slam"), f.diveCD, f.diving)
  put(64, 42, key("b") .. T("撤退", "Retreat"), dim)
  put(2, 44, T("左右移动  上跳跃", "Arrows move / jump"), dim)
  put(28, 44, tip, f.hazard and d or y)
end
