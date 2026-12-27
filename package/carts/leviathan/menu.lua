local E, City = require("evolution"), require("city")
local C = phos.color
local Menu = {}
local function tr(zh, en) return phos.lang.pick({ zh = zh, en = en }) end
local function label(f) return tr(f.name, f.en) end
local function city(i) return tr(City.names[i][1], City.names[i][2]) end

-- 界面与热区共用格坐标，背景按画布倍率绘制。
local function layout(g, p, m)
  local list = {}
  local function add(x, y, w, h, text, action, value, active, disabled)
    list[#list + 1] = {
      x = x,
      y = y,
      w = w,
      h = h,
      text = text,
      action = action,
      value = value,
      active = active,
      disabled = disabled,
    }
  end
  if m.page == "title" then
    add(
      45,
      16,
      30,
      4,
      (m.siege and tr("围剿", "Siege") or tr("出击", "Deploy")) .. "   /   " .. city(m.stage),
      "play"
    )
    add(45, 21, 30, 4, tr("选择街区", "Districts"), "stages")
    add(45, 26, 30, 4, tr("进化", "Evolution") .. "   + " .. E.free(p), "tree")
    add(45, 31, 30, 4, tr("鼠标灵敏度", "Sensitivity") .. "   " .. p.sensitivity .. " / 5", "sense")
  elseif m.page == "stages" then
    for i = 1, 6 do
      local s = i > p.stage and tr("未开放", "LOCK")
        or string.format("%06d", (m.siege and p.siege or p.records)[i])
      add(
        42,
        8 + i * 4 - 4,
        34,
        3,
        string.format("%02d  %-14s %s", i, city(i), s),
        "pick",
        i,
        i == m.stage,
        i > p.stage
      )
    end
    add(
      42,
      32,
      34,
      3,
      m.siege and tr("围剿 / 清剿三波部队", "Siege / Destroy 3 waves")
        or tr("普通 / 点击切换围剿", "Normal / Toggle siege"),
      "siege"
    )
    add(42, 36, 34, 3, tr("返回", "Back"), "title")
  elseif m.page == "tree" then
    for i, f in ipairs(E.forms) do
      add(
        13,
        6 + (i - 1) * 3,
        15,
        2,
        label(f) .. "  " .. E.tier(p.ranks[i]) .. "/5",
        "route",
        i,
        p.route == i
      )
    end
    for i = 1, #E.nodes do
      local node = E.node(p.route, i)
      local tier = (i + 1) // 2
      add(
        38 + (i - 1) % 2 * 20,
        9 + (tier - 1) * 5,
        18,
        4,
        tr(node[1], node[2]) .. "  " .. p.ranks[p.route][i] .. "/3",
        "node",
        i,
        p.ranks[p.route][i] > 0,
        tier > g.tier + 1
      )
    end
    add(38, 36, 18, 4, tr("退回本路线", "Refund"), "refund")
    add(58, 36, 18, 4, tr("装备并返回", "Equip / Back"), "title")
  elseif m.page == "pause" then
    add(25, 17, 30, 4, tr("继续战斗", "Resume"), "resume")
    add(25, 22, 30, 4, tr("重新开始", "Retry"), "play")
    add(25, 27, 30, 4, tr("返回主界面", "Main menu"), "title")
  else
    add(
      25,
      24,
      30,
      4,
      g.mode == "won" and g.stage < 6 and tr("下一区", "Next district") or tr("再来一次", "Replay"),
      "next"
    )
    add(25, 29, 30, 4, tr("进化", "Evolution"), "tree")
    add(25, 34, 30, 4, tr("主界面", "Main menu"), "title")
  end
  return list
end
function Menu.open(m, page)
  m.page, m.index = page, 1
end
function Menu.input(g, p, m, mouse)
  local pressed = phos.input.pressed
  local list = layout(g, p, m)
  local delta = (pressed("down") or pressed("s") or mouse.wheel < 0) and 1
    or (pressed("up") or pressed("w") or mouse.wheel > 0) and -1
    or 0
  local side = (pressed("right") or pressed("d")) and 1 or pressed("left") and -1 or 0
  if m.page == "tree" then
    if side > 0 and m.index <= 10 then
      m.index = 11
    elseif side < 0 and m.index > 10 and m.index % 2 == 1 then
      m.index = p.route
    elseif side ~= 0 and m.index > 10 then
      m.index = math.min(22, m.index + side)
    elseif m.index > 10 then
      m.index = 11 + (m.index - 11 + delta * 2) % 12
    else
      m.index = 1 + (m.index - 1 + delta) % 10
    end
  else
    m.index = 1 + (m.index - 1 + delta + side) % #list
  end
  local click = pressed("mouse1")
  local over = false
  if mouse.inside and (click or mouse.dx ~= 0 or mouse.dy ~= 0) then
    for i, b in ipairs(list) do
      if mouse.x >= b.x and mouse.x < b.x + b.w and mouse.y >= b.y and mouse.y < b.y + b.h then
        m.index, over = i, true
        break
      end
    end
  end
  if pressed("escape") or pressed("b") or pressed("mouse2") then
    return m.page == "pause" and "resume" or "title"
  end
  if pressed("start") or pressed("a") or pressed("space") or (click and over) then
    local b = list[m.index]
    if not b.disabled then return b.action, b.value end
    return "deny"
  end
end
function Menu.draw(v, g, p, m)
  local t, d = v.text, v.dst
  local f = g.form
  local color = C.mix(C[f.color], C.white, f.id == "spine" and 0.43 or 0.06)
  local function panel(x, y, w, h)
    d:rect(x * 5, y * 5, w * 5, h * 5, C.black, 0.93)
    d:rect(x * 5, y * 5, 24, 2, color)
  end
  if m.page == "title" then
    panel(42, 3, 36, 39)
    t:print(45, 6, tr("终末灾兽", "CATACLYSM"), C.white, nil, 3)
    t:print(45, 10, "C A T A C L Y S M    //   06", color)
    t:print(45, 13, label(f) .. "   /   " .. tr(f.skill, f.spell) .. "   LV." .. g.tier, C.white)
    t:print(45, 37, string.format("BEST     %08d", p.best), C.gray)
    t:print(45, 39, tr("鼠标选择   ESC 系统菜单", "Click to select   ESC System"), C.gray)
  elseif m.page == "stages" then
    panel(40, 2, 38, 40)
    t:print(42, 4, tr("选择街区", "DISTRICTS"), C.white, nil, 2)
    t:print(42, 40, tr("通关后开放下一区，首胜加 3 点", "Clear to unlock. First win +3"), color)
  elseif m.page == "tree" then
    panel(1, 1, 29, 40)
    panel(32, 1, 47, 40)
    t:print(3, 3, tr("进化路线", "EVOLUTION"), C.white, nil, 2)
    d:rect(10, 46, 1, 121, C.gray)
    for i = 1, 5 do
      local y = 7 + (i - 1) * 6
      d:rect(10, y * 5 + 7, 51, 1, C.dark_gray)
      d:rect(59, y * 5, 1, 16, color)
      t:print(3, y, tr(E.forms[i * 2].family, ({ "Armor", "Volt", "Wing", "Ice", "Hunt" })[i]), C.gray)
    end
    t:print(3, 37, tr("选中即切换，可随时退点", "Switch or refund freely"), C.gray)
    t:print(35, 3, label(f) .. " / " .. tr(f.skill, f.spell), color, nil, 2)
    t:print(66, 3, "PT " .. E.free(p), C.yellow)
    t:print(35, 6, tr(f.tip, f.help), C.white)
    for i = 1, 5 do
      local y = 9 + (i - 1) * 5
      d:rect(179, y * 5, 1, 25, i <= g.tier and color or C.dark_gray)
      d:rect(176, y * 5 + 7, 7, 7, i <= g.tier and color or C.gray)
      d:rect(180, y * 5 + 10, 117, 1, C.dark_gray)
    end
    local n = E.node(p.route, m.index - 10)
    t:print(
      36,
      34,
      n and (tr(n[1], n[2]) .. "   " .. n[3] .. "   / LV")
        or tr("每层至少投 1 点开放下一层", "Spend 1 per tier to unlock the next"),
      C.yellow
    )
  else
    panel(22, 8, 36, 33)
    local pause = m.page == "pause"
    t:print(
      25,
      11,
      pause and tr("暂停", "PAUSED")
        or g.mode == "won" and tr("街区已摧毁", "CLEARED")
        or tr("战斗失败", "DEFEAT"),
      C.white,
      nil,
      2
    )
    t:print(25, 15, city(g.stage) .. string.format("    %07d", g.score), color)
    if not pause then
      t:print(25, 18, tr("建筑 ", "Blocks ") .. g.ruins .. tr("   部队 ", "   Kills ") .. g.kills, C.gray)
      t:print(25, 21, tr("进化点  +", "Points  +") .. g.gain, C.yellow)
    else
      t:print(25, 34, tr("返回主界面将放弃本局", "Leaving forfeits this run"), C.gray)
    end
  end
  for i, b in ipairs(layout(g, p, m)) do
    local focus = m.index == i
    local ink = b.disabled and C.gray or focus and C.black or b.active and color or C.white
    d:rect(
      b.x * 5,
      b.y * 5,
      b.w * 5,
      b.h * 5,
      focus and not b.disabled and color or b.disabled and C.mix(C.black, C.dark_gray, 0.55) or C.dark_gray,
      1
    )
    if focus or b.active then d:rect(b.x * 5, b.y * 5, 2, b.h * 5, focus and C.white or color) end
    t:print(b.x + 1, b.y + b.h // 2, phos.text.fit(b.text, b.w - 1), ink)
  end
  if m.page == "tree" then
    t:print(
      3,
      42,
      tr("方向键选择   回车加点   右键返回", "Arrows select   Enter spend   RMB back"),
      C.white
    )
  end
end
return Menu
