-- 按钮位置和输入共用一套布局，坐标为内容区格。
local E, D, City = require("evolution"), require("difficulty"), require("city")
local Menu = {}
local function tr(a, b) return phos.lang.pick({ zh = a, en = b }) end
function Menu.label(t) return tr(t[1], t[2]) end
function Menu.name(f) return tr(f.name, f.en) end
function Menu.open(m, id)
  m.page, m.index = id, id == "stages" and m.stage or 1
end
function Menu.buttons(g, p, m)
  local list = {}
  local function add(x, y, w, h, text, action, val, icon, active, locked)
    table.insert(list, {
      x = x,
      y = y,
      w = w,
      h = h,
      text = text,
      action = action,
      value = val,
      icon = icon,
      active = active,
      locked = locked,
    })
  end
  if m.page == "title" then
    add(46, 15, 30, 5, tr("出击", "Deploy") .. " / " .. Menu.label(City.names[m.stage]), "play", nil, "aim")
    add(46, 21, 30, 4, tr("选择街区", "Districts"), "stages", nil, "city")
    add(46, 26, 30, 4, tr("进化路线", "Evolution"), "tree", nil, "dna")
    add(46, 31, 30, 4, tr("通用天赋", "Talents"), "common", nil, "heart")
    add(46, 36, 30, 4, tr("灵敏度", "Mouse") .. "   " .. p.sensitivity .. " / 5", "sense", nil, "dial")
  elseif m.page == "stages" then
    for i = 1, 6 do
      add(
        4 + (i - 1) % 2 * 19,
        10 + (i - 1) // 2 * 8,
        18,
        7,
        string.format("%02d ", i) .. Menu.label(City.names[i]),
        "pick",
        i,
        nil,
        m.stage == i,
        i > p.stage
      )
    end
    for d = 1, 3 do
      add(45 + (d - 1) * 10, 15, 10, 4, Menu.label(D.names[d]), "difficulty", d, nil, p.difficulty == d)
    end
    add(45, 33, 30, 5, tr("出击", "Deploy"), "play", nil, "aim")
  elseif m.page == "tree" then
    add(3, 22, 10, 5, Menu.name(E.forms.base), "route", "base", nil, p.route == "base")
    for i, row in ipairs(E.tree) do
      for j, id in ipairs(row) do
        local f = E.forms[id]
        add(
          j == 1 and 17 or 31,
          8 + (i - 1) * 11 + ({ 3, 0, 6 })[j],
          j == 1 and 10 or 12,
          5,
          Menu.name(f),
          "route",
          id,
          nil,
          p.route == id,
          not p.owned[f.parent]
        )
      end
    end
    add(60, 40, 17, 4, tr("重置路线", "Reset tree"), "reset", nil, "reset", false, E.invested(p) == 0)
  elseif m.page == "reset" then
    add(20, 28, 19, 5, tr("取消", "Cancel"), "tree", nil, "back")
    add(41, 28, 19, 5, tr("确认重置", "Reset all"), "refund", nil, "reset")
  elseif m.page == "common" then
    for i, n in ipairs(E.common) do
      add(
        5,
        9 + (i - 1) * 6,
        36,
        5,
        Menu.label(n),
        "talent",
        i,
        ({ "heart", "claw", "wind", "bolt", "rush" })[i]
      )
    end
  elseif m.page == "pause" then
    add(26, 17, 28, 5, tr("继续战斗", "Continue"), "resume", nil, "aim")
    add(
      26,
      23,
      28,
      5,
      g.secured and tr("结算退出", "Settle") or tr("重新开始", "Retry"),
      g.secured and "settle" or "play",
      nil,
      "rush"
    )
    add(
      26,
      29,
      28,
      5,
      g.secured and tr("结算并返回", "Settle and exit") or tr("放弃本局", "Abandon"),
      g.secured and "leave" or "title",
      nil,
      "city"
    )
  else
    add(44, 25, 30, 4, tr("返回主界面", "Main menu"), "title", nil, "city")
    add(44, 30, 30, 4, tr("进化路线", "Evolution"), "tree", nil, "dna")
    add(44, 35, 30, 4, tr("再次出击", "Replay"), "play", nil, "aim")
  end
  if m.page == "stages" or m.page == "tree" or m.page == "common" then
    add(3, 40, 13, 4, tr("返回", "Back"), "title", nil, "back")
  end
  return list
end
function Menu.input(g, p, m, mouse)
  local I = phos.input.pressed
  local list = Menu.buttons(g, p, m)
  local vertical = (I("down") or I("s") or mouse.wheel < 0) and 1
    or (I("up") or I("w") or mouse.wheel > 0) and -1
    or 0
  local side = (I("right") or I("d")) and 1 or (I("left") or I("a")) and -1 or 0
  if m.page == "tree" and side ~= 0 and list[m.index].action == "route" then
    local i = m.index
    if side > 0 then
      m.index = i == 1 and 2 or i % 3 == 2 and i + 1 or i
    else
      m.index = i == 1 and 1 or i % 3 == 2 and 1 or i - (i % 3 == 0 and 1 or 2)
    end
  elseif m.page == "stages" and vertical ~= 0 and m.index <= 6 then
    m.index = m.index + vertical * 2
    if m.index < 1 then
      m.index = #list
    elseif m.index > 6 then
      m.index = 6 + p.difficulty
    end
  else
    m.index = (m.index - 1 + vertical + side) % #list + 1
  end
  local click = I("mouse1")
  local over = false
  if mouse.inside and (click or mouse.dx ~= 0 or mouse.dy ~= 0) then
    for i, b in ipairs(list) do
      if mouse.x >= b.x and mouse.x < b.x + b.w and mouse.y >= b.y and mouse.y < b.y + b.h then
        m.index, over = i, true
        break
      end
    end
  end
  if I("escape") or I("b") or I("mouse2") then
    if m.page == "reset" then return "tree" end
    return m.page == "pause" and "resume" or "title"
  end
  if I("start") or I("space") or click and over then
    local b = list[m.index]
    if b.locked then return "deny" end
    return b.action, b.value
  end
end
return Menu
