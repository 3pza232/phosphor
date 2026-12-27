local W = require("widgets")
local Icons = require("icons")
local A = require("armory")
local G = require("game")
local fmt = string.format
local C = phos.color
local S = phos.screen
local T, label, key = W.T, W.label, W.key
local put, center, box = W.put, W.center, W.box
local section, dock, gauge, page = W.section, W.dock, W.gauge, W.page
local rule, plate = W.rule, W.plate
local bg, fg, dim, a, y, d = C.background, C.text, C.muted, C.accent, C.warning, C.danger

return function(r)
  local p, m = r.p, r.mode
  if m == "armory" then
    local hp, atk, regen = G.stats(p)
    page(r, T("装备库", "ARMORY"))
    local slot, set = r.index, r.family
    local function desc(pair) return T(pair[3], pair[4]) end
    local id = A.id(slot, set)
    local have = p.rack[id] > 0
    local current = A.bonus(p)
    for i = 1, 3 do
      Icons.draw(13 + (i - 1) * 20, 8, i, slot == i and y or dim, 1)
    end
    center(6, T("左右选部位，上下选套装", "Left-right: slot    Up-down: set"), y)
    for i, item in ipairs(G.items) do
      put(18 + (i - 1) * 20, 9, label(item) .. (p.lock[i] == 1 and " [L]" or ""), slot == i and y or fg)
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
            T("    换装  生命%+d  攻击%+d  回魔%+.1f", "    Equip  HP%+d  ATK%+d  MP%+.1f"),
            nh - hp,
            na - atk,
            nr - regen
          ),
        a
      )
    else
      center(25, fmt(T("未收集   /   第 %d 关掉落", "Missing   /   Hunt stage %d"), id), dim)
    end
    local family = A.sets[set]
    if have then
      local after = A.bonus(p, slot, set)
      center(
        27,
        fmt(
          T("换装后   强攻 %d   回魔 %d   重甲 %d", "After equip   Assault %d   Focus %d   Armor %d"),
          after[1],
          after[2],
          after[3]
        ),
        dim
      )
    end
    center(
      29,
      T("两件  ", "2pc  ") .. desc(family) .. "      " .. T("三件  ", "3pc  ") .. T(family[5], family[6]),
      y
    )
    center(
      31,
      T(
        "* 已穿戴   [L] 锁定套装   同套升级保留属性",
        "* Equipped   [L] Set locked   Upgrades keep traits"
      ),
      dim
    )
    dock(
      key("a")
        .. T("穿戴锁定  ", "Equip+lock  ")
        .. key("x")
        .. T("自动选择  ", "Auto  ")
        .. key("z")
        .. T("重抽 6 矿  ", "Roll 6 ore  ")
        .. key("b")
        .. T("返回", "Back")
    )
  else
    local skill, relic = m == "skill", m == "relic"
    local list = skill and G.skills or relic and G.relics or G.items
    local i = r.index
    local function icon(n) return n + (skill and 3 or relic and 7 or 0) end
    page(
      r,
      skill and T("技能升级", "SKILLS") or relic and T("饰品制作", "RELICS") or T("装备强化", "FORGE")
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
          or p.relic[n] == 2 and T("已制作", "Owned")
          or p.relic[n] == 1 and T("已有配方", "Plan learned")
          or fmt(T("第 %02d 关掉落", "Stage %02d"), n * 3)
      else
        status = fmt(T("等级 %d   强化 +%d", "Tier %d   Forge +%d"), p.gear[n], p.forge[n])
      end
      put(10, row + 3, status, relic and p.worn == n and a or dim, b)
    end
    Icons.draw(39, 10, icon(i), y, 2)
    put(50, 12, label(list[i]), y)
    local action = T("升级", "Upgrade")
    local function missing(ore, core)
      if p.ore >= ore and p.core >= core then return end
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
        if i == 1 then return fmt("%.0f%% ATK", value * 100) end
        if i == 2 then return fmt("%.1f%% HP", value * 100) end
        return fmt(i == 3 and "%.3f s" or "%.2f s", value)
      end
      put(50, 15, "LV " .. n .. " / 10", dim)
      put(
        38,
        20,
        ({
          T("双向刀气基础伤害", "Base wave damage"),
          T("恢复最大生命", "Restore max HP"),
          T("挥击间隔", "Slash interval"),
          T("闪避冷却", "Dash cooldown"),
        })[i]
      )
      put(38, 23, effect(n) .. (n < 10 and "  >  " .. effect(n + 1) or ""), a)
      put(38, 27, T("消耗  1 技能点", "Cost: 1 point"), dim)
      reason = n == 10 and T("已满级", "MAX LEVEL") or p.points == 0 and T("缺少技能点", "No points")
    elseif relic then
      local item = list[i]
      local owned = p.relic[i] == 2
      action = p.worn == i and T("卸下", "Remove")
        or owned and T("佩戴", "Equip")
        or T("制作并佩戴", "Craft + equip")
      put(50, 15, T("限佩戴一件", "One active"), dim)
      put(38, 20, T(item[3], item[4]), a)
      put(38, 24, fmt(T("配方   第 %02d 关", "Plan: stage %02d"), i * 3))
      if not owned then
        put(38, 27, T("消耗  12 矿砂  4 炉心", "Cost: 12 ore / 4 cores"), dim)
        reason = p.relic[i] == 0 and T("尚缺配方", "Plan required") or missing(12, 4)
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
          T("回魔 +1.2/s", "MP +1.2/s"),
        })[i]
      )
      put(
        38,
        23,
        fmt(
          T("图纸  %02d / %02d / %02d / %02d", "Plans  %02d / %02d / %02d / %02d"),
          i,
          i + 3,
          i + 6,
          i + 9
        ),
        dim
      )
      put(38, 27, fmt(T("消耗  %d 矿砂  %d 炉心", "Cost: %d ore / %d cores"), ore, core))
      reason = p.book[i] == 0 and T("尚缺图纸", "Plan required") or missing(ore, core)
    end
    put(38, 31, reason or T("已就绪", "READY"), reason and d or a)
    dock(
      key("a") .. action .. "       " .. key("b") .. T("返回", "Back"),
      T("成功后自动保存", "Changes save automatically")
    )
  end
end
