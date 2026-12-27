local E, D, City = require("evolution"), require("difficulty"), require("city")
local M, P = require("menu"), require("panels")
local C = phos.color
local function tr(a, b) return phos.lang.pick({ zh = a, en = b }) end
local function text(v, x, y, s, c, k) v.text:print(x, y, s, c or C.white, nil, k) end
local function header(v, title, sub, p)
  local d = v.dst
  P.grid(d)
  text(v, 4, 3, title, C.white, 2)
  text(v, 25, 4, sub, P.teal)
  d:rect(15, 33, 370, 1, P.line)
  d:rect(15, 33, 45, 2, P.gold)
  text(v, 42, 3, tr("进化点", "DNA"), C.gray)
  text(v, 61, 3, tr("天赋", "TP"), C.gray)
  P.icon(d, 269, 16, "dna", P.teal)
  text(v, 56, 3, tostring(p.dna), P.teal)
  P.icon(d, 330, 16, "heart", P.gold)
  text(v, 68, 3, tostring(p.talent), P.gold)
end
local function title(v, g, p, m)
  local d = v.dst
  local c = C[g.form.color]
  for i = 0, 19 do
    d:rect(212 - 2 * i, 0, 188 + i * 2, 225, P.ink, 0.12)
  end
  P.panel(d, 220, 9, 170, 199, P.gold)
  text(v, 46, 5, tr("终末灾兽", "CATACLYSM"), C.white, 3)
  text(v, 46, 10, tr("C A T A C L Y S M", "URBAN ASSAULT"), P.gold)
  text(v, 68, 10, M.label(D.names[p.difficulty]), P.teal)
  d:rect(230, 63, 150, 1, P.line)
  P.panel(d, 11, 10, 93, 16, c)
  text(v, 4, 3, string.format("BEST %08d", p.best), C.white)
  for _, x in ipairs({ 15, 198 }) do
    for _, y in ipairs({ 40, 157 }) do
      d:rect(x, y, 1, 9, c)
      d:rect(x == 15 and x or x - 8, y == 40 and y or y + 8, 9, 1, c)
    end
  end
  P.panel(d, 12, 174, 191, 34, c)
  text(v, 5, 36, M.name(g.form), c, 2)
  text(v, 5, 40, tr(g.form.skill, g.form.spell), C.white)
  local labels = { "HP", "ATK", "SPD" }
  for i, n in ipairs({ g.max / 270, g.damage / 1.5, g.speed / 21 }) do
    text(v, 21, 34 + i * 2, labels[i], C.gray)
    P.bar(d, 126, 171 + i * 10, 65, n, 1, c)
  end
  text(v, 3, 43, tr("鼠标选择   回车确认", "Click or Enter"), C.white)
  text(v, 53, 43, tr("ESC  主机菜单", "ESC  Console"), C.gray)
end
local function stages(v, p, m)
  header(v, tr("选择街区", "Districts"), "01 / CITY", p)
  local d = v.dst
  P.panel(d, 215, 42, 170, 151, P.gold)
  local plan = D.plan(m.stage, p.difficulty)
  text(v, 45, 10, M.label(City.names[m.stage]), C.white, 2)
  text(v, 63, 11, string.format("%08d", p.records[p.difficulty][m.stage]), P.gold)
  local list = {
    { tr("驻军 / 含增援", "Troops"), plan.total },
    { tr("部队耐久", "Enemy HP"), math.floor(plan.armor * 100 + 0.5) .. "%" },
    { tr("部队火力", "Firepower"), math.floor(plan.attack * 100 + 0.5) .. "%" },
    { tr("击毁目标", "Kills needed"), plan.quota },
  }
  for i, r in ipairs(list) do
    text(v, 45, 18 + i * 3, r[1], C.gray)
    text(v, 68, 18 + i * 3, tostring(r[2]), i == 4 and P.gold or P.teal)
    d:rect(225, 95 + 15 * i, 149, 1, P.line, 0.55)
  end
  text(v, 5, 36, tr("地标全毁   城市破坏率 50%", "All landmarks + 50% of city"), C.white)
  text(
    v,
    21,
    41,
    tr("选定街区和难度后点击出击", "Pick a district and difficulty, then deploy"),
    C.gray
  )
end
local function tree(v, p, focus)
  header(v, tr("进化路线", "Evolution"), "02 / DNA", p)
  local d = v.dst
  local id = focus.action == "route" and focus.value or p.route
  local f = E.forms[id]
  local c = C.mix(C[f.color], C.white, 0.23)
  d:rect(74, 67, 1, 111, P.line)

  for i, row in ipairs(E.tree) do
    local y = 67 + (i - 1) * 55
    local ink = p.owned[row[1]] and P.teal or P.line
    d:rect(74, y, 11, 1, ink)
    d:rect(135, y, 10, 1, ink)
    d:rect(145, y - 15, 1, 31, ink)
    for _, a in ipairs({ -15, 15 }) do
      d:rect(145, y + a, 10, 1, ink)
    end
  end
  -- 主干在中间层中心与初始形态相连。
  d:rect(65, 122, 10, 1, P.line)
  P.panel(d, 226, 42, 161, 152, c)
  text(v, 47, 10, M.name(f), c, 2)
  text(v, 47, 14, tr(f.skill, f.spell) .. "  /  " .. E.energy(f, p.levels[id] or 0) .. " EN", C.white)
  text(v, 47, 17, string.format("HP %d   ATK %d   SPD %d", f.hp, f.attack, f.speed), C.gray)
  local level = p.levels[id] or 0
  if f.steps then
    for i, step in ipairs(f.steps) do
      local y = 18 + i * 2
      local ink = i <= level and c or i == level + 1 and C.white or C.gray
      d:rect(236, y * 5, 5, 5, i <= level and c or P.line)
      if i == level + 1 then d:rect(237, y * 5 + 1, 3, 3, C.white) end
      text(v, 49, y, M.label(step), ink)
      text(v, 73, y, i <= level and "+" or tostring(E.cost[i]), ink)
    end
  else
    P.icon(d, 283, 112, id == "spine" and "heart" or id == "blade" and "wind" or "claw", c, 6)
    text(
      v,
      47,
      32,
      id == "base" and tr("初始形态", "Starting form")
        or tr("解锁后可向右进化", "Unlock to branch right"),
      C.gray
    )
  end
  local cost = E.price(p, id)
  local msg = focus.locked and tr("需先解锁前置形态", "Unlock parent first")
    or cost > 0 and (p.owned[id] and tr("精进", "Train") or tr("进化", "Evolve")) .. "  " .. cost .. tr(
      " 进化点",
      " DNA"
    )
    or id ~= p.route and tr("切换形态", "Equip")
    or f.steps and tr("已满级", "Mastered")
    or tr("当前形态", "Equipped")
  if cost > p.dna and not focus.locked then msg = msg .. tr("  不足", "  Low DNA") end
  text(v, 47, 36, msg, cost > p.dna and C.orange or P.gold)
  text(
    v,
    19,
    41,
    tr("点击解锁或切换，再点一次精进", "Unlock or equip. Click again to train."),
    C.white
  )
end
local function reset(v, p)
  header(v, tr("进化路线", "Evolution"), "02 / DNA", p)
  local d = v.dst
  P.panel(d, 82, 48, 236, 133, P.gold)
  P.icon(d, 100, 60, "reset", P.gold, 2)
  text(v, 25, 12, tr("重置全部路线？", "Reset all routes?"), C.white, 2)
  text(
    v,
    20,
    17,
    tr("回到幼兽，其他形态需重新解锁。", "Revert to Cub. Clear all forms and ranks."),
    C.white
  )
  text(
    v,
    20,
    20,
    tr("保留通用天赋、街区进度和纪录。", "Keep talents, districts and records."),
    C.gray
  )
  d:rect(100, 113, 200, 1, P.line)
  local refund = E.invested(p)
  text(v, 20, 24, tr("返还进化点", "DNA refund") .. "  +" .. refund, P.teal)
  text(v, 43, 24, tr("重置后", "Balance") .. "  " .. (p.dna + refund), P.gold)
end
local function common(v, g, p, m)
  header(v, tr("通用天赋", "Talents"), "03 / ALL", p)
  local d = v.dst
  P.panel(d, 221, 45, 162, 143, P.teal)
  local i = math.min(m.index, 5)
  local n = E.common[i]
  text(v, 47, 11, M.label(n), C.white, 2)
  P.icon(d, 349, 54, ({ "heart", "claw", "wind", "bolt", "rush" })[i], P.teal, 3)
  text(v, 47, 16, tr(n[3], n[4]), P.teal)
  for k = 1, 5 do
    d:rect(
      236 + (k - 1) * 26,
      133 - k * 6,
      22,
      k * 6,
      k <= p.common[i] and P.teal or k == p.common[i] + 1 and P.gold or P.line
    )
  end
  text(
    v,
    47,
    29,
    p.common[i] == 5 and tr("已满级", "Max level")
      or tr("升级消耗  ", "Cost  ") .. (1 + p.common[i]) .. tr(" 天赋点", " PT"),
    P.gold
  )
  text(v, 47, 34, tr("所有形态永久生效", "Applies to all forms"), C.gray)
  text(
    v,
    21,
    41,
    tr(
      "通关获得天赋点，每个难度首次通关有额外奖励",
      "Earn points on victory. Bonus for first clears."
    ),
    C.gray
  )
end
local function overlay(v, g, m)
  local d = v.dst
  d:rect(0, 0, 400, 225, P.ink, 0.57)
  if m.page == "pause" then
    P.panel(d, 113, 33, 174, 160, P.gold)
    text(v, 27, 9, tr("暂停", "Paused"), C.white, 2)
    text(v, 27, 13, M.label(City.names[g.stage]) .. "  /  " .. M.label(D.names[g.difficulty]), P.teal)
    text(
      v,
      26,
      36,
      g.secured and tr("已攻破，可安全结算", "Secured")
        or tr("放弃不保留本局收益", "Abandon forfeits rewards"),
      C.gray
    )
  else
    local c = g.secured and P.teal or C.red
    P.panel(d, 22, 30, 175, 164, c)
    P.panel(d, 209, 30, 173, 164, P.gold)
    text(v, 7, 10, g.secured and tr("街区攻破", "Secured") or tr("进攻失败", "Defeat"), c, 3)
    text(v, 7, 16, M.label(City.names[g.stage]) .. "  /  " .. M.label(D.names[g.difficulty]), C.gray)
    text(v, 7, 21, string.format("%08d", g.score), C.white, 2)
    for i, n in ipairs({ #g.targets - g.remaining, g.ruins, g.kills + g.airKills }) do
      local y = 24 + 3 * i
      P.icon(d, 35, y * 5, ({ "tower", "city", "unit" })[i], c)
      text(
        v,
        10,
        y,
        ({ tr("地标", "Landmarks"), tr("建筑", "Buildings"), tr("部队", "Troops") })[i],
        C.gray
      )
      text(v, 30, y, tostring(n), C.white)
    end
    text(v, 44, 10, tr("本局收益", "Rewards"), C.white, 2)
    text(v, 44, 16, tr("进化点", "DNA") .. "   +" .. g.gain, P.teal, 2)
    text(v, 44, 20, tr("天赋点", "Talent") .. "   +" .. g.bonus, P.gold)
  end
end
-- 街区卡片的两层天际线，以不同地标区分港区、双桥和要塞。
local function skyline(d, b, focus)
  local x, y, i = b.x * 5 + 4, b.y * 5 + 12, b.value
  local sky = ({ C.orange, C.magenta, C.blue, C.yellow, C.green, C.red })[i]
  if b.locked then sky = C.mix(P.line, sky, 0.36) end
  local dark = P.ink
  d:rect(x, y, 82, 20, dark)
  for j = 0, 18 do
    d:rect(x, y + j, 82, 1, sky, 0.12 + j * 0.035)
  end
  d:disc(x + 62 - i * 4, y + 8, 5, C.white, 0.7)
  for k = 0, 19 do
    local h = 2 + (k * 13 + k * k + i * 7) % 8
    d:rect(x + k * 4, y + 18 - h, 4, h, dark, 0.58)
  end
  for k = 0, 10 do
    local h = 3 + (k * 3 + i * k) % 8
    d:rect(x + 1 + k * 7, y + 19 - h, 6, h, dark)
    for j = 1, h // 3 do
      d:rect(x + 2 + k * 7, y + 19 - h + j * 2, 3, 1, sky, 0.74)
    end
  end
  if i == 2 or i == 1 then
    for k = 0, 1 do
      local px = x + 17 + k * 32
      d:rect(px, y + 2, 2, 16, dark)
      d:line(px, y + 2, px + 15, y + 12, dark)
      d:line(px, y + 2, px - 13, y + 12, dark)
      if i == 1 then d:rect(px - 5, y + 2, 22, 2, dark) end
    end
    d:rect(x, y + 12, 82, 2, dark)
  else
    for j = 1, i - 1 do
      local px = x + 8 + j * 10
      d:rect(px, y + 5, 5, 14, dark)
      d:rect(px + 2, y + 1, 1, 6, dark)
      d:rect(px + 2, y + 1, 1, 1, C.white)
    end
  end
  d:rect(x, y + 18, 82, 2, dark)
  if focus then d:rect(x, y + 19, 82, 1, C.white, 0.62) end
end
return function(v, g, p, m)
  local buttons = M.buttons(g, p, m)
  if m.page == "title" then
    title(v, g, p, m)
  elseif m.page == "stages" then
    stages(v, p, m)
  elseif m.page == "tree" then
    tree(v, p, buttons[m.index])
  elseif m.page == "reset" then
    reset(v, p)
  elseif m.page == "common" then
    common(v, g, p, m)
  else
    overlay(v, g, m)
  end
  for i, b in ipairs(buttons) do
    local focus = i == m.index
    local d = v.dst
    P.button(v, b, focus, b.action == "route" and C[E.forms[b.value].color] or P.gold)
    local ink = focus and not b.locked and P.ink or C.gray
    if b.action == "pick" then
      skyline(d, b, focus)
      if b.locked then P.icon(d, b.x * 5 + 73, b.y * 5 + 6, "lock", ink) end
    elseif b.action == "talent" then
      for j = 1, 5 do
        d:rect(
          108 + j * 15,
          b.y * 5 + 10,
          12,
          6,
          j <= p.common[i] and (focus and P.ink or P.teal) or P.line,
          0.78
        )
      end
    elseif b.action == "route" and E.forms[b.value].steps then
      for j = 1, 6 do
        d:rect(b.x * 5 + j * 8, b.y * 5 + 20, 6, 2, j <= (p.levels[b.value] or 0) and ink or P.line)
      end
    elseif b.action == "tree" and m.page == "title" then
      text(v, 66, b.y + 2, tostring(p.dna), ink)
    elseif b.action == "common" then
      text(v, 66, b.y + 2, tostring(p.talent), ink)
    end
  end
end
