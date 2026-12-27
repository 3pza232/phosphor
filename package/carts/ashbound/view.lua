local W = require("widgets")
local Icons = require("icons")
local A = require("armory")
local G = require("game")
local Art = require("art")
local fmt = string.format
local C = phos.color
local S = phos.screen
local T, label, key = W.T, W.label, W.key
local put, center, box, title = W.put, W.center, W.box, W.title
local section, dock, gauge, page = W.section, W.dock, W.gauge, W.page
local rule, plate = W.rule, W.plate
local bg, fg, dim, a, y, d = C.background, C.text, C.muted, C.accent, C.warning, C.danger

local workshop = require("workshop")
local battle = require("battle_hud")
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
  local p, m = r.p, r.mode
  S.clear(fg, bg)
  if r.confirm then
    box(7, 14, 66, 16, y)
    box(8, 15, 64, 14, bg)
    local slot = m == "slots" and r.slot or r.active
    center(17, fmt(T("确认操作    /    存档 %02d", "CONFIRM    /    FILE %02d"), slot), y)
    center(21, label(prompts[r.confirm]), fg)
    center(26, key("a") .. T("确认      ", "Confirm      ") .. key("b") .. T("取消", "Cancel"), a)
  elseif m == "slots" then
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
    battle(r)
  else
    if m == "camp" then
      local hp, atk, regen = G.stats(p)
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
    elseif m == "armory" or m == "forge" or m == "skill" or m == "relic" then
      workshop(r)
    else
      local loot = r.reward
      local win = m == "won"
      page(r, win and T("关隘已破", "VICTORY") or T("败退", "DEFEAT"))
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
end
