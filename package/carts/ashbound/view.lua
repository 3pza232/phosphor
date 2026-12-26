local Icons = require("icons")
local A = require("armory")
local G = require("game")
local Art = require("art")
local function T(zh, en)
  return phos.lang.pick({ zh = zh, en = en })
end
local function label(pair)
  return T(pair[1], pair[2])
end
local function key(k)
  return "[" .. phos.input.key_name(k) .. "] "
end
local fmt = string.format
local prompts = {
  clear = { "永久清除这份旅程？", "Permanently erase this journey?" },
  copy = { "用当前旅程覆盖目标存档？", "Overwrite this slot with your current journey?" },
  new = { "重开将覆盖原进度，确认？", "Replace this journey with a new one?" },
  retreat = { "放弃本次战斗？本场无收益。", "Abandon battle and forfeit rewards?" },
  cycle = {
    "进入下一轮？保留成长，重置关卡。",
    "Next cycle? Keep upgrades and reset stages.",
  },
}
return function(r)
  local C, S = phos.color, phos.screen
  local bg, fg, dim, a, y, d = C.background, C.text, C.muted, C.accent, C.warning, C.danger
  local function put(x, row, text, c, b)
    S.print(x, row, phos.text.fit(text, 80 - x), c or fg, b or bg)
  end
  local function center(row, text, c)
    put(math.max(0, 40 - phos.text.width(text) // 2), row, text, c)
  end
  S.clear(fg, bg)
  local p, m = r.p, r.mode
  local plate = C.surface
  local rule = C.mix(bg, fg, 0.24)
  local function box(x, row, w, h, c)
    S.fill(x, row, w, h, " ", c, c)
  end
  local function title(x, row, text, c, b)
    S.print(x, row, text, c, b or bg, 2)
  end
  local function dock(top, bottom)
    box(2, 38, 76, 1, rule)
    center(40, top, a)
    center(43, bottom or "", fg)
  end
  local function gauge(x, row, w, ratio, c)
    S.back_rect(x, row, w, 1, rule)
    local filled = math.min(w, math.ceil(w * ratio))
    if filled > 0 then
      S.back_rect(x, row, filled, 1, c)
    end
  end
  local function section(x, row, w, text)
    box(x, row, w, 1, rule)
    put(x, row, " " .. text .. " ", bg, a)
  end
  local function page(text)
    title(2, 1, text, y)
    put(32, 1, fmt("LV %02d", p.level), a)
    put(45, 1, fmt("XP  %d / %d", p.xp, G.need(p)), dim)
    gauge(45, 3, 32, p.xp / G.need(p), a)
    put(2, 4, fmt(T("旅程 %d   周目 %d", "SAVE %d   CYCLE %d"), r.active, p.cycle + 1), dim)
    box(2, 34, 76, 4, plate)
    for i, v in ipairs({ p.ore, p.core, p.points }) do
      local x = 4 + (i - 1) * 25
      Icons.draw(x, 34, i + 11, y, 1)
      put(
        x + 5,
        36,
        ({ T("矿砂", "ORE"), T("炉心", "CORES"), T("技能点", "POINTS") })[i] .. "  " .. v,
        fg,
        plate
      )
    end
  end
  if m == "slots" then
    Art.sky(r.time, 1, 35)
    Art.hero(24, 32, 3, r.time)
    title(3, 1, T("烬 海 行 者", "ASHBOUND"), y)
    put(3, 3, T("ASHBOUND   /   重燃海心炉", "REKINDLE THE SEA FURNACE"), dim)
    box(43, 0, 37, 34, bg)
    section(45, 2, 33, T("旅程档案", "VOYAGES"))
    for i = 1, 3 do
      local data = r.slots[i]
      local selected = i == r.slot
      local row = 5 + (i - 1) * 10
      local b = selected and C.mix(bg, y, 0.15) or plate
      box(45, row, 33, 8, b)
      box(45, row, 1, 8, selected and y or rule)
      put(
        48,
        row + 1,
        fmt("FILE   /   %02d", i) .. (r.active == i and T("   使用中", "   ACTIVE") or ""),
        selected and y or dim,
        b
      )
      if type(data) == "table" then
        put(48, row + 3, fmt("LV.%02d   ", data.level) .. label(G.maps[data.stage]), fg, b)
        put(
          48,
          row + 5,
          fmt(
            T("第 %d 轮   刻印 %d/12", "Cycle %d   Seals %d/12"),
            data.cycle + 1,
            G.sealCount(data)
          ),
          a,
          b
        )
        gauge(48, row + 7, 27, (data.cleared and 12 or data.stage - 1) / 12, a)
      else
        put(
          48,
          row + 4,
          data and T("无法读取", "Unreadable") or T("+  新旅程", "+  New journey"),
          data and d or fg,
          b
        )
      end
    end
    put(
      3,
      35,
      T(
        "上下选档   /   战后与升级自动保存",
        "Select with up/down   /   Autosave after combat and upgrades"
      ),
      dim
    )
    local data = r.slots[r.slot]
    local actions = data == "bad" and ""
      or key("a") .. (data and T("继续", "Continue") or T("新建", "New"))
    if data then
      actions = actions
        .. "    "
        .. key("z")
        .. T("重开    ", "Replace    ")
        .. key("c")
        .. T("清除", "Erase")
    end
    dock(
      actions,
      p and key("x") .. T("另存到此栏    ", "Copy here    ") .. key("b") .. T("返回", "Back")
        or ""
    )
  elseif m == "fight" then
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
    meter(29, 16, T("灵力 ", "MP ") .. math.floor(f.mp) .. "/100", f.mp / 100, y)
    put(57, 1, (f.elite and "* " or "") .. label(G.maps[f.stage]), fg)
    put(
      57,
      3,
      fmt(f.trial and T("四王 %d / 4", "RUSH %d / 4") or T("第 %d / 3 波", "WAVE %d / 3"), f.wave),
      dim
    )
    local e = f.foes[1]
    if e and e.kind >= 3 then
      local boss = ({
        T("破浪将", "Breaker"),
        T("风弩师", "Gale Archer"),
        T("鲸骨王", "Whale King"),
        T("焚海主", "Ash Regent"),
      })[e.kind - 2]
      put(2, 5, boss .. (e.enraged and T(" 狂暴", " RAGE") or ""), d)
      gauge(21, 5, 40, e.hp / e.max, d)
      local posture = e.broken and fmt(T("破势 %.1fs", "BREAK %.1fs"), e.stun) or T("破势", "Break")
      put(2, 6, posture, e.broken and a or y)
      for i = 1, G.breakLimit do
        box(21 + (i - 1) * 14, 6, 12, 1, e.broken and a or (e.pressure or 0) >= i and y or rule)
      end
      put(63, 5, math.ceil(e.hp) .. "/" .. e.max, fg)
      if e.ward and not e.broken then
        put(63, 6, T("抗浪 50%", "Wave RES 50%"), y)
      end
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
        or lowMP and T("缺灵", "LOW MP")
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
      T("狂暴后防冲击波", "Rage: jump shockwaves"),
      T("当心背后回射", "Watch for return fire"),
      T("狂暴后吸灵", "Rage: MP drain"),
      T("两侧夹击", "Crossfire"),
    }
    local tip = f.hazard and T("落火！跳起或离开标记", "ERUPTION! Jump or move")
      or f.riposte > 0 and fmt(
        T("反击 %.1fs   A 五倍 / Z 免灵", "Counter %.1fs   A x5 / Z free"),
        f.riposte
      )
      or e and e.broken and T("破势！伤害 +50%", "Broken! Damage +50%")
      or e and e.kind >= 3 and (e.enraged and tips[e.kind - 2] or T(
        "弹反、下劈与第三斩可破势",
        "Parry, slam or 3rd hit to break"
      ))
      or T("受击前弹反，可接 A 或 Z 反击", "Parry before impact, then A or Z")
    local function action(x, k, name, cd, active)
      local status = active and T(" 生效", " ON") or cd > 0 and fmt(" %.1fs", cd) or ""
      put(x, 42, phos.text.fit(key(k) .. name .. status, 25), active and y or cd > 0 and dim or a)
    end
    action(2, "c", T("弹反", "Parry"), f.guardCD, f.guard > 0)
    action(28, "down", T("空中下劈", "Air slam"), f.diveCD, f.diving)
    put(64, 42, key("b") .. T("撤退", "Retreat"), dim)
    put(2, 44, T("左右移动  上跳跃", "Arrows move / jump"), dim)
    put(28, 44, tip, f.hazard and d or y)
  else
    local hp, atk, regen = G.stats(p)
    if m == "camp" then
      local i = r.stage
      local seals = G.sealCount(p)
      Art.sky(r.time, i, 34)
      Art.hero(24, 32, 2, r.time)
      box(43, 5, 37, 28, bg)
      put(2, 1, fmt(T("旅程 %d  /  周目 %d", "SAVE %d  /  CYCLE %d"), r.active, p.cycle + 1), dim)
      put(2, 3, fmt("LV.%02d   XP %d / %d", p.level, p.xp, G.need(p)), a)
      gauge(2, 4, 38, p.xp / G.need(p), a)
      put(45, 1, fmt(T("生命 %d    攻击 %d", "HP %d    ATK %d"), hp, atk))
      put(45, 3, fmt(T("回灵 %.1f/s   刻印 %d/12", "MP %.1f/s   Seals %d/12"), regen, seals), dim)
      section(45, 6, 33, fmt(" %02d / 12 ", i))
      title(46, 8, label(G.maps[i]), y)
      local slot = (i - 1) % 3 + 1
      put(
        46,
        12,
        T("掉落  /  ", "LOOT  /  ")
          .. (i <= 9 and label(A.sets[1 + (i - 1) // 3]) or T("随机", "Any"))
          .. " "
          .. label(G.items[slot]),
        fg
      )
      if i % 3 == 0 and p.relic[i // 3] == 0 then
        put(46, 14, T("制作书  ", "PLAN  ") .. label(G.relics[i // 3]), a)
      elseif p.book[slot] == 0 then
        put(46, 14, T("可获得部位铸谱", "Forge plan available"), a)
      end
      section(45, 17, 33, T("出征", "SORTIE"))
      put(
        46,
        19,
        key("y") .. (r.elite and T("封印试炼  x2", "Sealed hunt  x2") or T("普通模式", "Normal")),
        r.elite and d or fg
      )
      put(
        46,
        21,
        G.sealed(p, i) and T("刻印已获取", "Seal claimed")
          or T("试炼首胜  生命+5 攻击+1", "First seal: HP +5 ATK +1"),
        dim
      )
      put(
        46,
        24,
        key("k")
          .. T("四王连战 ", "Rush ")
          .. (seals < 3 and fmt("%d/3", seals) or ("x" .. p.trials)),
        seals < 3 and dim or y
      )
      put(46, 27, T("左右选关", "Arrows choose stage"), dim)
      box(45, 29, 33, 3, y)
      put(55, 30, key("a") .. T("出战", "Fight"), bg, y)
      for n = 1, #G.maps do
        local x = 2 + 3 * (n - 1)
        local selected = n == i
        put(x, 34, fmt("%02d", n), selected and bg or n <= p.stage and a or dim, selected and y or bg)
        if G.sealed(p, n) then
          put(x, 35, "==", a)
        end
      end
      put(
        45,
        34,
        fmt(T("矿砂%d 炉心%d 技能点%d", "Ore %d Core %d SP %d"), p.ore, p.core, p.points),
        y
      )
      dock(
        key("m")
          .. T("装备库  ", "Gear  ")
          .. key("h")
          .. T("法宝  ", "Relics  ")
          .. key("z")
          .. T("铸造  ", "Forge  ")
          .. key("x")
          .. T("技能  ", "Skills  ")
          .. key("b")
          .. T("存档", "Saves"),
        p.cleared and key("c") .. T("开启下一轮", "Next cycle")
          or T("关卡下方的刻痕代表已完成试炼", "Underlined stages have a seal")
      )
    elseif m == "armory" then
      page(T("装备库", "ARMORY"))
      local slot, set = r.index, r.family
      local function desc(pair)
        return T(pair[3], pair[4])
      end
      local id = A.id(slot, set)
      local have = p.rack[id] > 0
      local current = A.bonus(p)
      for i = 1, 3 do
        Icons.draw(13 + (i - 1) * 20, 8, i, slot == i and y or dim, 1)
      end
      center(6, T("左右选部位，上下选套系", "Left-right: slot    Up-down: set"), y)
      for i, item in ipairs(G.items) do
        put(
          18 + (i - 1) * 20,
          9,
          label(item) .. (p.lock[i] == 1 and " [L]" or ""),
          slot == i and y or fg
        )
      end
      for family, name in ipairs(A.sets) do
        local row = 10 + family * 4
        put(2, row, label(name) .. " " .. current[family] .. "/3", family == set and y or dim)
        for i = 1, 3 do
          local idx = A.id(i, family)
          local text = p.set[i] == family and "* " or "  "
          text = text
            .. (p.rack[idx] > 0 and fmt("%02d ", p.rack[idx]) .. label(A.traits[p.traits[idx]]) or "--")
          local selected = idx == id
          local plate = selected and y or C.surface
          S.back_rect(17 + (i - 1) * 20, row - 1, 16, 3, plate)
          put(18 + (i - 1) * 20, row, text, selected and bg or p.set[i] == family and a or fg, plate)
        end
      end
      if have then
        local nh, na, nr = G.stats(p, slot, set)
        center(
          25,
          desc(A.traits[p.traits[id]])
            .. fmt(
              T("    换装  生命%+d  攻击%+d  回灵%+.1f", "    Equip  HP%+d  ATK%+d  MP%+.1f"),
              nh - hp,
              na - atk,
              nr - regen
            ),
          a
        )
      else
        center(
          25,
          fmt(T("未收集   /   第 %d 关定向掉落", "Missing   /   Hunt stage %d"), id),
          dim
        )
      end
      local family = A.sets[set]
      if have then
        local after = A.bonus(p, slot, set)
        center(
          27,
          fmt(
            T(
              "换装后   赤锋 %d   玄潮 %d   岩骨 %d",
              "After equip   Ember %d   Tide %d   Stone %d"
            ),
            after[1],
            after[2],
            after[3]
          ),
          dim
        )
      end
      center(
        29,
        T("两件  ", "2pc  ")
          .. desc(family)
          .. "      "
          .. T("三件  ", "3pc  ")
          .. T(family[5], family[6]),
        y
      )
      center(
        31,
        T(
          "* 已穿戴   [L] 锁定套系   同套升级保留词缀",
          "* Equipped   [L] Set locked   Upgrades keep traits"
        ),
        dim
      )
      dock(
        key("a")
          .. T("穿戴锁定  ", "Equip+lock  ")
          .. key("x")
          .. T("自动择优  ", "Auto  ")
          .. key("z")
          .. T("洗炼 6 矿  ", "Roll 6 ore  ")
          .. key("b")
          .. T("返回", "Back")
      )
    elseif m == "skill" or m == "forge" or m == "relic" then
      local skill, relic = m == "skill", m == "relic"
      local list = skill and G.skills or relic and G.relics or G.items
      local i = r.index
      local function icon(n)
        return n + (skill and 3 or relic and 7 or 0)
      end
      page(
        skill and T("传习堂", "SKILLS")
          or relic and T("法宝炉", "RELICS")
          or T("海火铸坊", "FORGE")
      )
      section(2, 7, 32, T("上下选择", "SELECT"))
      section(37, 7, 41, T("详情", "DETAILS"))
      for n, item in ipairs(list) do
        local row = 9 + (n - 1) * 6
        local b = i == n and C.mix(bg, y, 0.16) or plate
        box(2, row, 32, 5, b)
        box(2, row, 1, 5, i == n and y or rule)
        Icons.draw(4, row, icon(n), i == n and y or dim, 1)
        put(10, row + 1, label(item), i == n and y or fg, b)
        local status
        if skill then
          status = fmt("LV %02d / 10", p.skill[n])
          gauge(23, row + 3, 9, p.skill[n] / 10, a)
        elseif relic then
          status = p.worn == n and T("佩戴中", "Active")
            or p.relic[n] == 2 and T("已制成", "Owned")
            or p.relic[n] == 1 and T("已有制作书", "Plan learned")
            or fmt(T("第 %02d 关掉落", "Stage %02d"), n * 3)
        else
          status = fmt(T("品阶 %d   锻造 +%d", "Tier %d   Forge +%d"), p.gear[n], p.forge[n])
        end
        put(10, row + 3, status, relic and p.worn == n and a or dim, b)
      end
      Icons.draw(39, 10, icon(i), y, 2)
      put(50, 12, label(list[i]), y)
      local action = T("升级", "Upgrade")
      local function missing(ore, core)
        if p.ore >= ore and p.core >= core then
          return
        end
        return fmt(
          T("还缺  矿砂 %d  炉心 %d", "Need %d ore / %d cores"),
          math.max(0, ore - p.ore),
          math.max(0, core - p.core)
        )
      end
      local reason
      if skill then
        local n = p.skill[i]
        local function effect(level)
          local value = G.skillValue[i](level)
          if i == 1 then
            return fmt("%.0f%% ATK", value * 100)
          end
          if i == 2 then
            return fmt("%.1f%% HP", value * 100)
          end
          return fmt(i == 3 and "%.3f s" or "%.2f s", value)
        end
        put(50, 15, "LV " .. n .. " / 10", dim)
        put(
          38,
          20,
          ({
            T("双向剑气基础伤害", "Base wave damage"),
            T("恢复最大生命", "Restore max HP"),
            T("挥击间隔", "Slash interval"),
            T("影步冷却", "Dash cooldown"),
          })[i]
        )
        put(38, 23, effect(n) .. (n < 10 and "  >  " .. effect(n + 1) or ""), a)
        put(38, 27, T("消耗  1 技能点", "Cost: 1 point"), dim)
        reason = n == 10 and T("已满级", "MAX LEVEL")
          or p.points == 0 and T("缺少技能点", "No points")
      elseif relic then
        local item = list[i]
        local owned = p.relic[i] == 2
        action = p.worn == i and T("卸下", "Remove")
          or owned and T("佩戴", "Equip")
          or T("制作并佩戴", "Craft + equip")
        put(50, 15, T("限佩戴一件", "One active"), dim)
        put(38, 20, T(item[3], item[4]), a)
        put(38, 24, fmt(T("制作书   第 %02d 关", "Plan: stage %02d"), i * 3))
        if not owned then
          put(38, 27, T("消耗  12 矿砂  4 炉心", "Cost: 12 ore / 4 cores"), dim)
          reason = p.relic[i] == 0 and T("尚缺制作书", "Plan required") or missing(12, 4)
        end
      else
        local ore, core = G.cost(p, i)
        put(50, 15, "+" .. p.forge[i] .. "  >  +" .. (p.forge[i] + 1), a)
        put(
          38,
          20,
          ({
            T("基础攻击 +4", "Base ATK +4"),
            T("基础生命 +14", "Base HP +14"),
            T("回灵 +1.2/s", "MP +1.2/s"),
          })[i]
        )
        put(
          38,
          23,
          fmt(
            T("铸谱  %02d / %02d / %02d / %02d", "Plans  %02d / %02d / %02d / %02d"),
            i,
            i + 3,
            i + 6,
            i + 9
          ),
          dim
        )
        put(38, 27, fmt(T("消耗  %d 矿砂  %d 炉心", "Cost: %d ore / %d cores"), ore, core))
        reason = p.book[i] == 0 and T("尚缺铸谱", "Plan required") or missing(ore, core)
      end
      put(38, 31, reason or T("已就绪", "READY"), reason and d or a)
      dock(
        key("a") .. action .. "       " .. key("b") .. T("返回", "Back"),
        T("成功后自动保存", "Changes save automatically")
      )
    else
      local loot = r.reward
      local win = m == "won"
      page(win and T("关隘已破", "VICTORY") or T("败退", "DEFEAT"))
      section(2, 7, 76, r.trial and T("四王连战", "BOSS RUSH") or label(G.maps[r.stage]))
      for i, n in ipairs({ loot.xp, loot.ore, loot.core }) do
        local x = 2 + 26 * (i - 1)
        box(x, 9, 24, 6, plate)
        Icons.draw(x + 2, 10, ({ 14, 12, 13 })[i], a, 1)
        put(x + 9, 10, ({ T("经验", "XP"), T("矿砂", "ORE"), T("炉心", "CORES") })[i], dim, plate)
        put(x + 9, 13, "+" .. n, fg, plate)
      end
      if loot.rating then
        Icons.draw(7, 18, loot.slot, y, 3)
        local grades =
          { T("凡铁", "Common"), T("精工", "Fine"), T("稀世", "Rare"), T("传说", "Legend") }
        put(
          24,
          18,
          grades[loot.quality]
            .. "  /  "
            .. label(A.sets[loot.set])
            .. "  "
            .. label(G.items[loot.slot])
            .. "  +"
            .. loot.rating,
          y
        )
        put(
          24,
          21,
          loot.equipped and T("已装备，保留锻造等级", "Equipped. Forge levels retained.")
            or loot.stored and T("已收入装备库", "Stored in armory")
            or T("已分解，矿砂计入上方收益", "Salvaged. Ore included above."),
          a
        )
        if loot.book then
          put(24, 24, T("+ 铸谱  ", "+ PLAN  ") .. label(G.items[loot.slot]))
        end
        if loot.plan then
          put(24, 26, T("+ 制作书  ", "+ RELIC PLAN  ") .. label(G.relics[loot.plan]))
        end
        if loot.seal then
          put(24, 28, T("+ 刻印  生命 +5  攻击 +1", "+ SEAL  HP +5  ATK +1"), y)
        end
      else
        title(30, 19, T("整备再战", "REGROUP"), d)
        center(
          25,
          T("跳跃躲避飞弹，影步可穿过敌人。", "Jump over shots or dash through enemies."),
          dim
        )
      end
      if loot.parries > 0 then
        center(
          30,
          fmt(
            T("弹反 %d 次   矿砂加成 +%d（已计入）", "Parries %d   Ore bonus +%d included"),
            loot.parries,
            loot.bonus
          ),
          y
        )
      end
      center(
        32,
        r.saved and T("旅程已保存", "Saved") or T("保存失败，请重试", "Save failed. Retry."),
        r.saved and a or d
      )
      dock(key("a") .. T("再战    ", "Replay    ") .. key("b") .. T("回营", "Camp"))
    end
  end
  if r.confirm then
    box(7, 14, 66, 16, y)
    box(8, 15, 64, 14, bg)
    local slot = m == "slots" and r.slot or r.active
    center(17, fmt(T("确认操作    /    存档 %02d", "CONFIRM    /    FILE %02d"), slot), y)
    center(21, label(prompts[r.confirm]), fg)
    center(26, key("a") .. T("确认      ", "Confirm      ") .. key("b") .. T("取消", "Cancel"), a)
  end
end
