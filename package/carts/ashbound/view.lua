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
  local function bar(x, row, w, value, max, c)
    S.back_rect(x, row, w, 1, C.surface)
    if value > 0 then
      S.back_rect(x, row, math.ceil(value / max * w), 1, c)
    end
  end
  local function line(row, text)
    center(row, text, a)
  end
  S.clear(fg, bg)
  local p, m = r.p, r.mode
  if m == "slots" then
    Art.sky(r.time, 1)
    Art.hero(40, 32, 3)
    center(1, T("烬 海 行 者    /    ASHBOUND", "A S H B O U N D"), y)
    line(4, T("十二关隘  ·  重燃海心炉", "Twelve passes to the sea furnace"))
    for i = 1, 3 do
      local data = r.slots[i]
      local desc = not data and T("空白旅程", "Empty")
        or data == "bad" and T("无法读取", "Unreadable")
        or fmt(
          T("等级 %02d   第 %d 轮   关隘 %02d", "LV %02d   Cycle %d   Stage %02d"),
          data.level,
          data.cycle + 1,
          data.stage
        )
      put(
        3,
        33 + i,
        (i == r.slot and "> " or "  ") .. i .. "   " .. desc .. (r.active == i and "   *" or ""),
        i == r.slot and y or dim
      )
    end
    line(
      38,
      key("a")
        .. T("读取 / 新建    ", "Load / New    ")
        .. key("z")
        .. T("重开    ", "Replace    ")
        .. key("c")
        .. T("清除", "Erase")
    )
    if p then
      line(
        40,
        key("x") .. T("另存至选中栏    ", "Copy to slot    ") .. key("b") .. T("返回", "Back")
      )
    end
    center(
      43,
      T(
        "上下选择  /  战后与升级时自动保存",
        "Up / Down   Auto-save after battles and upgrades"
      ),
      dim
    )
  elseif m == "fight" then
    local f = r.fight
    Art.sky(r.time, f.stage)
    Art.battle(f)
    put(2, 1, "HP " .. f.hp .. "/" .. f.max, f.hp < f.max * 0.3 and d or fg)
    bar(2, 2, 28, f.hp, f.max, f.hp < f.max * 0.3 and d or a)
    put(34, 1, "MP " .. math.floor(f.mp) .. "/100")
    bar(34, 2, 19, f.mp, 100, y)
    put(57, 1, (f.elite and "* " or "") .. label(G.maps[f.stage]), y)
    put(
      57,
      3,
      fmt(f.trial and T("四王 %d / 4", "RUSH %d / 4") or T("第 %d / 3 波", "WAVE %d / 3"), f.wave)
    )
    if f.trial then
      local tips = {
        T("狂暴后防冲击波", "Rage: jump the shockwave"),
        T("当心背后回射", "Watch for return fire"),
        T("狂暴后吸灵", "Rage: MP drain"),
        T("两侧夹击", "Crossfire"),
      }
      center(7, tips[f.wave], y)
    end
    local names = {
      { "破浪将", "Breaker" },
      { "风弩师", "Gale Archer" },
      { "鲸骨王", "Whale King" },
      { "焚海主", "Ash Regent" },
    }
    if f.trial or f.wave == 3 then
      local e = f.foes[1]
      if e.kind >= 3 then
        center(5, label(names[e.kind - 2]) .. "  " .. math.ceil(e.hp) .. " / " .. e.max, d)
      else
        center(5, T("清剿援军", "Reinforcements"), d)
      end
    end
    line(
      35,
      T("左右 移动    上 跳跃    ", "Arrows Move / Jump    ")
        .. key("a")
        .. T("按住连斩    ", "Hold slash    ")
        .. key("b")
        .. T("撤退", "Retreat")
    )
    local function ready(cd, cost)
      if cd > 0 then
        return fmt("%.1fs", cd)
      end
      return f.mp < cost and T("缺灵", "LOW") or "OK"
    end
    center(
      38,
      key("z")
        .. label(G.skills[1])
        .. " "
        .. f.waveCost
        .. "  "
        .. ready(f.burst, f.waveCost)
        .. "     "
        .. key("x")
        .. label(G.skills[2])
        .. " 40  "
        .. ready(f.heal, 40)
    )
    center(40, key("space") .. label(G.skills[4]) .. "  " .. ready(f.dash, 0), y)
    center(
      43,
      f.hazard and T("落火！跳起或离开红色地面", "ERUPTION! Jump or leave the marked ground")
        or T(
          "!! 即将攻击   /   跳过飞弹，影步可穿敌，近战命中回灵",
          "!! Attack soon   Jump bolts, dash through foes, slash to regain MP"
        ),
      dim
    )
  else
    local hp, atk, regen = G.stats(p)
    put(
      2,
      1,
      fmt(
        T("旅程 %d   第 %d 轮   等级 %d", "SAVE %d   CYCLE %d   LV %d"),
        r.active,
        p.cycle + 1,
        p.level
      ),
      y
    )
    put(49, 1, "XP  " .. p.xp .. " / " .. G.need(p))
    bar(49, 3, 27, p.xp, G.need(p), a)
    put(
      2,
      3,
      fmt(T("生命 %d   攻击 %d   回灵 %.1f/s", "HP %d   ATK %d   MP %.1f/s"), hp, atk, regen)
    )
    center(
      36,
      fmt(
        T("矿砂 %d      炉心 %d      技能点 %d", "ORE %d      CORES %d      SKILL POINTS %d"),
        p.ore,
        p.core,
        p.points
      ),
      y
    )
    if m == "camp" then
      local i = r.stage
      Art.sky(r.time, i)
      Art.hero(39, 32, 2)
      put(2, 5, fmt(T("刻印 %d/12", "SEALS %d/12"), G.sealCount(p)), dim)
      put(
        44,
        5,
        key("k")
          .. T("四王连战 ", "Boss Rush ")
          .. (G.sealCount(p) < 3 and T("需三刻印", "3 seals") or ("x" .. p.trials)),
        y
      )
      center(8, fmt("%02d / %02d    ", i, #G.maps) .. label(G.maps[i]), y)
      local slot = (i - 1) % 3 + 1
      center(
        11,
        T("掉落  /  ", "LOOT  /  ")
          .. (i <= 9 and label(A.sets[1 + (i - 1) // 3]) or T("随机套系", "Random set"))
          .. " / "
          .. label(G.items[slot])
          .. (p.book[slot] == 0 and T(" + 铸谱机会", " + blueprint chance") or ""),
        fg
      )
      if i % 3 == 0 and p.relic[i // 3] == 0 then
        center(14, T("制作书  /  ", "PLAN  /  ") .. label(G.relics[i // 3]), y)
      end
      center(
        16,
        key("y")
          .. (
            r.elite
              and T("封印试炼  /  强敌 · 双倍收益", "SEALED  /  Elite foes, double rewards")
            or T("普通  /  切换封印试炼", "NORMAL  /  Toggle sealed hunt")
          ),
        r.elite and d or a
      )
      if r.elite then
        center(
          18,
          G.sealed(p, i) and T("本关已刻印", "Seal earned")
            or T("首胜刻印  生命 +5  攻击 +1", "First seal: HP +5  ATK +1"),
          y
        )
      end
      center(34, T("左右选关    ", "Choose stage    ") .. key("a") .. T("出战", "Fight"), a)
      line(
        39,
        key("m")
          .. T("装备库  ", "Gear  ")
          .. key("h")
          .. T("法宝    ", "Relics    ")
          .. key("z")
          .. T("铸造    ", "Forge    ")
          .. key("x")
          .. T("技能    ", "Skills    ")
          .. key("b")
          .. T("存档管理", "Saves")
      )
      center(
        42,
        p.cleared and key("c") .. T("开启下一轮", "Next cycle")
          or T(
            "击败守关者解锁新关。重复刷关可获取铸谱与更强装备。",
            "Beat guardians to advance. Replay stages for plans and stronger gear."
          ),
        dim
      )
    elseif m == "armory" then
      local slot, set = r.index, r.family
      local function desc(pair)
        return T(pair[3], pair[4])
      end
      local id = A.id(slot, set)
      local have = p.rack[id] > 0
      local current = A.bonus(p)
      local icons = { { 1, 3, 6, 76, 56, 48, 72, 128 }, { 102, 255, 189, 60, 60, 60, 126, 126 }, {
        24,
        60,
        126,
        90,
        90,
        126,
        24,
        60,
      } }
      for i, icon in ipairs(icons) do
        for row, bits in ipairs(icon) do
          for col = 0, 7 do
            if bits & (128 >> col) ~= 0 then
              S.plot(26 + (i - 1) * 40 + col, 14 + row, slot == i and y or dim)
            end
          end
        end
      end
      center(
        6,
        T(
          "装备库   /   左右选部位，上下选套系",
          "ARMORY   /   Left-right: slot    Up-down: set"
        ),
        y
      )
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
      line(
        39,
        key("a")
          .. T("穿戴锁定  ", "Equip+lock  ")
          .. key("x")
          .. T("自动择优  ", "Auto  ")
          .. key("z")
          .. T("洗炼 6 矿  ", "Roll 6 ore  ")
          .. key("b")
          .. T("返回", "Back")
      )
    elseif m == "relic" then
      center(7, T("法 宝 炉  /  仅可佩戴一件", "RELICS  /  ONE ACTIVE"), a)
      for i, item in ipairs(G.relics) do
        local status = p.worn == i and T("佩戴中", "Active")
          or p.relic[i] == 2 and T("已制成", "Owned")
          or p.relic[i] == 1 and T("已有制作书", "Plan learned")
          or fmt(T("第 %d 关掉落", "Plan at stage %d"), i * 3)
        put(10, 8 + 4 * i, (r.index == i and "> " or "  ") .. label(item), r.index == i and y or fg)
        put(42, 8 + 4 * i, status, p.worn == i and a or dim)
      end
      local item = G.relics[r.index]
      center(28, T(item[3], item[4]), y)
      center(
        31,
        T("制作需 12 矿砂与 4 炉心。换装免费。", "Craft: 12 ore + 4 cores. Swap freely."),
        dim
      )
      line(
        40,
        key("a") .. T("制作 / 切换    ", "Craft / Toggle    ") .. key("b") .. T("返回", "Back")
      )
    elseif m == "forge" or m == "skill" then
      local skill = m == "skill"
      local list = skill and G.skills or G.items
      center(7, skill and T("传 习 堂", "SKILL HALL") or T("海 火 铸 坊", "SEA FORGE"), y)
      for i, item in ipairs(list) do
        local text = skill and ("LV " .. p.skill[i] .. " / 10")
          or fmt(
            T("品阶 %d    锻造 +%d    %s", "Rating %d   Forge +%d   %s"),
            p.gear[i],
            p.forge[i],
            p.book[i] == 1 and T("已习得", "Learned") or T("缺铸谱", "No plan")
          )
        put(10, 8 + i * 4, (r.index == i and "> " or "  ") .. label(item), r.index == i and y or fg)
        put(33, 8 + i * 4, text, r.index == i and a or dim)
      end
      local i = r.index
      if skill then
        local info = {
          { "双向剑气，伤害 +42% 攻击", "Wave damage +42% ATK" },
          { "治疗量 +3.5% 最大生命", "Heal +3.5% max HP" },
          { "每斩间隔缩短 0.012 秒", "Slash interval -0.012 s" },
          { "冲刺冷却缩短 0.08 秒", "Dash cooldown -0.08 s" },
        }
        center(28, label(info[i]), y)
        center(31, T("消耗 1 技能点", "Costs 1 skill point"))
      else
        local ore, core = G.cost(p, i)
        center(
          27,
          ({ T("攻击 +4", "ATK +4"), T("生命 +14", "HP +14"), T("每秒回灵 +1.2", "MP/s +1.2") })[i],
          a
        )
        center(29, fmt(T("消耗矿砂 %d  炉心 %d", "Costs %d ore / %d cores"), ore, core))
        center(
          32,
          fmt(
            T("铸谱来源  第 %d / %d / %d / %d 关", "Plans from stages %d / %d / %d / %d"),
            i,
            i + 3,
            i + 6,
            i + 9
          ),
          dim
        )
      end
      line(40, key("a") .. T("升级    ", "Upgrade    ") .. key("b") .. T("返回", "Back"))
    else
      local loot = r.reward
      center(
        9,
        m == "won" and T("关 隘 已 破", "PASS CLEARED") or T("败 退", "DEFEATED"),
        m == "won" and a or d
      )
      center(
        13,
        fmt(
          T("经验 +%d   矿砂 +%d   炉心 +%d", "XP +%d   Ore +%d   Core +%d"),
          loot.xp,
          loot.ore,
          loot.core
        )
      )
      if loot.plan then
        center(28, T("法宝制作书  /  ", "RELIC PLAN  /  ") .. label(G.relics[loot.plan]), y)
      end
      if loot.rating then
        local grades =
          { { "凡铁", "Common" }, { "精工", "Fine" }, { "稀世", "Rare" }, { "传说", "Legend" } }
        center(
          18,
          label(grades[loot.quality])
            .. "   "
            .. label(A.sets[loot.set])
            .. " "
            .. label(G.items[loot.slot])
            .. "  "
            .. loot.rating,
          y
        )
        center(
          21,
          loot.equipped and T("已自动装备，保留锻造等级", "Equipped. Forge levels retained.")
            or loot.stored and T("已收入装备库", "Stored in armory")
            or T("旧品已拆解为矿砂", "Salvaged for ore"),
          dim
        )
        if loot.book then
          center(25, T("获得铸谱  /  ", "NEW PLAN  /  ") .. label(G.items[loot.slot]), a)
        end
      end
      if loot.seal then
        center(15, T("获得刻印  生命 +5  攻击 +1", "SEAL  HP +5  ATK +1"), y)
      end
      center(
        31,
        r.saved and T("旅程已保存", "Saved")
          or T("保存失败，按确认重试", "Save failed. Confirm to retry."),
        r.saved and dim or d
      )
      line(40, key("a") .. T("再战    ", "Replay    ") .. key("b") .. T("回营", "Camp"))
    end
  end
  if r.confirm then
    S.fill(6, 15, 68, 12, " ", fg, bg)
    center(18, label(prompts[r.confirm]), d)
    line(23, key("a") .. T("确认    ", "Confirm    ") .. key("b") .. T("取消", "Cancel"))
  end
end
