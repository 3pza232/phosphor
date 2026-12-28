local D, P, L = require("data"), require("paint"), require("gardens")
local arena = require("arena")
local Relay = require("relay")
local S = require("stamps")
local V = { init = P.init, loadBoard = P.loadBoard, hit = P.hit, resetAreas = P.resetAreas }
function V.pointer(mouse)
  if P.c.mouse then return P.c:mouse() end
  -- 兼容发行版 API 13。
  return mouse.x * P.c.width / 80, mouse.y * P.c.height / 45, mouse.inside
end
local txt, mid, box, btn, key, foot = P.txt, P.mid, P.box, P.button, P.key, P.footer
local function nav() foot("方向键 选择      " .. key("a") .. " 确认      " .. key("b") .. " 返回") end
local glyph = {
  B = { "11110", "11001", "11001", "11110", "11001", "11001", "11110" },
  U = { "11001", "11001", "11001", "11001", "11001", "11001", "01110" },
  M = { "10001", "11011", "11111", "11011", "11001", "11001", "11001" },
  L = { "11000", "11000", "11000", "11000", "11000", "11000", "11111" },
  E = { "11111", "11000", "11000", "11110", "11000", "11000", "11111" },
}
local function logo(c)
  for i = 1, 6 do
    local k = ("BUMBLE"):sub(i, i)
    for j, row in ipairs(glyph[k]) do
      for x = 1, 5 do
        if row:byte(x) == 49 then
          local u, v = 31 + (i - 1) * 42 + x * 7 - j, 60 + j * 7
          c:rect(u + 1, v + 6, 8, 8, P.rust)
          c:rect(u, v, 8, 8, j < 3 and P.white or P.gold)
        end
      end
    end
  end
end
local function page(title, tag)
  box(6, 4, 68, 36, P.ink)
  txt(10, 7, title, P.gold)
  txt(68 - phos.text.width(tag), 7, tag, P.mint)
  P.c:rect(80, 78, 480, 1, P.line)
  nav()
end
local function total(p, diff)
  local s = 0
  for i = 1, 60 do
    s = s + p.best[i + 60 * (diff - 1)] // 1000
  end
  return s
end
local function title(g)
  logo(P.c)
  txt(5, 5, "蜂 球    /    花 园 弹 射", P.mint)
  for i, s in ipairs({ "开始游戏", "玩法手册", "声音与画面" }) do
    btn(g, 5, 17 + i * 5, 25, i, s)
  end
  txt(5, 39, "上下选择    " .. key("a") .. " 确认", P.dim)
end
local function slots(g)
  page("花园手记", "自动保存  /  每杆结束")
  for i, v in ipairs(g.slots) do
    local y = 12 + (i - 1) * 9
    local p, on = v.p, i == g.focus
    box(10, y, 60, 7, on and P.jade or P.pine, on and P.gold or P.line)
    P.area(10, y, 60, 7, i)
    txt(12, y + 3, "0" .. i, on and P.gold or P.dim)
    if p then
      P.icon(P.hero(p.bee), 157, y * 8 + 28)
      txt(24, y + 2, D.regions[D.zone(p.n)] .. "   " .. string.format("%02d", p.n) .. "   " .. L[p.n].name)
      txt(
        24,
        y + 4,
        "已过 " .. p.cleared .. "/60   " .. D.modes[p.diff] .. "   " .. total(p, p.diff) .. " 星",
        P.dim
      )
      txt(
        58,
        y + 3,
        p.run and "接力 " .. p.run.index or v.b and "第" .. (v.b.turn + 1) .. "杆" or "选关",
        P.mint
      )
    else
      txt(18, y + 3, v.err or "新游戏", v.err and P.red or P.white)
    end
  end
  foot(
    key("a")
      .. " 新建或继续    "
      .. key("x")
      .. " 覆盖    "
      .. key("y")
      .. " 清除    "
      .. key("b")
      .. " 返回"
  )
end
local function map(g)
  local n, p = g.level, g.p
  local z = D.zone(n)
  local l = L[n]
  local _, count = p.badges:gsub("1", "")
  page(
    "0" .. z .. "    " .. D.regions[z],
    "花章 " .. count .. "/60    " .. D.modes[p.diff] .. "   " .. total(p, p.diff) .. " / 180 星"
  )
  for i = 1, 10 do
    local id = (z - 1) * 10 + i
    local x = 10 + (i - 1) * 6
    local on, lock = id == n, id > p.cleared + 1
    box(x, 12, 5, 5, on and P.gold or lock and P.ink or P.jade, on and P.white or P.line)
    txt(x + 1, 14, string.format("%02d", id), on and P.ink or lock and P.line or P.white)
    if p.badges:sub(id, id) == "1" then P.star(x * 8 + 32, 104, 6, on and P.rust or P.mint) end
    P.area(x, 12, 5, 5, i)
    for j = 1, 3 do
      P.star(x * 8 + j * 10, 147, 4, j <= p.best[id + (p.diff - 1) * 60] // 1000 and P.gold or P.jade)
    end
  end
  local v = p.best[n + (p.diff - 1) * 60]
  P.icon(n % 10 == 0 and 7 or P.hero(p.bee), 121, 214, 2)
  txt(
    23,
    21,
    l.name .. "    /    " .. (n > p.cleared + 1 and "尚未开放" or "目标 " .. l.par .. " 杆"),
    P.gold
  )
  txt(23, 24, l.tip)
  txt(23, 27, (p.badges:sub(n, n) == "1" and "已获花章  " or "花章  ") .. S.label(n), P.mint)
  txt(
    23,
    30,
    "最佳  " .. (v > 0 and v % 1000 .. " 杆" or "--") .. "     过关进度  " .. p.cleared .. " / 60",
    P.dim
  )
  box(10, 32, 60, 5)
  txt(13, 34, D.bees[p.bee][1] .. "    " .. D.gear[p.one][1] .. " + " .. D.gear[p.two][1], P.mint)
  txt(57, 34, key("x") .. "  整备", P.gold)
  P.area(10, 32, 60, 5, nil, "x")
  foot(
    "左右选台 上下换园  "
      .. key("y")
      .. " 难度  "
      .. key("select")
      .. " 接力赛  "
      .. key("a")
      .. " 开打  "
      .. key("b")
      .. " 返回"
  )
end
local function gear(g)
  local p = g.p
  page("出发前整备", "左右切换  /  随时可换")
  local b, u, v = D.bees[p.bee], D.gear[p.one], D.gear[p.two]
  P.icon(P.hero(p.bee), 147, 156, 3)
  local data = {
    { "小蜂", b[1], b[3] },
    { "配件一", u[1], u[2] },
    { "配件二", v[1], v[2] },
    { "难度", D.modes[p.diff], D.rules[p.diff] },
  }
  for i, d in ipairs(data) do
    btn(g, 30, 8 + i * 4, 39, i, d[1] .. "    < " .. d[2] .. " >")
  end
  txt(11, 29, data[g.focus][3], P.mint)
  local nextOne = "已经收齐全部小蜂与配件"
  for i = p.cleared + 1, 60 do
    if D.unlock(i) then
      nextOne = "通过第 " .. i .. " 台可获得  " .. D.unlock(i)
      break
    end
  end
  txt(11, 34, nextOne, P.gold)
  foot("上下选择    左右切换    " .. key("b") .. " 保存并返回")
end
local help = {
  {
    "第一杆",
    1,
    2,
    "借边反弹，清掉所有虫。每杆结束后，虫群行动。",
    "左右旋转，上下换力度。换目标键可直瞄下一只虫。",
    "鼠标在台内瞄准，左键发射，滚轮调力度。",
    "短按微调角度，按住发射键能加快飞行。",
  },
  {
    "看懂虫群",
    3,
    6,
    "小圆牌是行动倒数，红圈表示这杆结束时行动。",
    "红虫、甲虫、黄蜂和绿虫各打 1 点，蜂后打 2 点。",
    "每杆虫群总伤害最多 3 点。刺球另算。",
    "蓝甲要撞两次，蜂后要撞五次。黄蜂行动快。",
  },
  {
    "球台机关",
    9,
    12,
    "粉花多飞 150 像素，连续弹花也有航程上限。",
    "蜂蜜补 2 点。每颗刺球每杆最多伤你 1 点。",
    "石头反弹，木块撞碎。紫色洞口成对传送。",
    "飞蛾行动时给每只伤虫补 1 点，绿虫会分成两只。",
  },
  {
    "技能与配件",
    14,
    15,
    "每次直接撞虫充能一格。满五格可选技能再发射。",
    "花炮首击震伤附近敌人。针尾穿虫，薄荷止攻回血。",
    "过关解锁小蜂和配件。在选台页按整备键自由换装。",
    "换难度保留进度，每个难度单独记录星数和杆数。",
  },
  {
    "摘星",
    7,
    11,
    "过关得一星，目标杆数内再得一星。",
    "一杆清台，或单杆连撞三次，再得一星。",
    "目标不足三杆时，连撞次数只需达到目标杆数。",
    "花章需单局完成额外目标并过关。三档难度共用。",
  },
}
local function manual(g)
  local d = help[g.focus]
  page(d[1], "玩法手册    0" .. g.focus .. " / 05")
  P.icon(d[2], 256, 130, 2)
  P.icon(d[3], 384, 130, 2)
  for i = 4, 7 do
    txt(11, 23 + (i - 4) * 4, d[i], i == 4 and P.gold or P.white)
  end
  foot("左右翻页    " .. key("a") .. " 下一页    " .. key("b") .. " 返回")
end
local function small(g, label, items)
  box(20, 6, 40, 33, P.ink)
  mid(40, 10, label, P.gold)
  for i, v in ipairs(items) do
    btn(g, 25, 11 + i * 4, 30, i, v)
  end
  nav()
end
local function result(g)
  local b = g.b
  local won = g.mode == "win"
  local last = b.n == 60
  page(
    won and (last and "六座花园全部通过" or "清台成功") or "体力用完了",
    string.format("%02d   ", b.n) .. L[b.n].name
  )
  P.icon(won and P.hero(b.bee) or (b.n % 10 == 0 and 7 or 6), 174, 167, 3)
  if won then
    for i = 1, 3 do
      P.star(290 + i * 46, 118, 18, i <= g.stars and P.gold or P.jade)
    end
  else
    txt(37, 14, "先处理红圈内的虫。", P.red)
  end
  txt(37, 19, "用杆 " .. b.turn .. "   /   目标 " .. L[b.n].par)
  txt(37, 22, "连击 " .. b.peak .. "   /   体力 " .. b.hp)
  txt(
    37,
    26,
    won and (g.unlock and "已解锁  " .. g.unlock or "已记录本次成绩") or "整备时可以换难度",
    P.mint
  )
  if won and b.stamp then txt(37, 29, "花章已收集", P.gold) end
  local items = won and { last and "查看整备" or "下一台", "再打一次", "选台" }
    or { "再试一次", "整备", "选台" }
  for i, t in ipairs(items) do
    btn(g, 11 + 19 * (i - 1), 32, 18, i, t)
  end
end
local function cup(g)
  local p = g.p
  page("十二台接力赛", D.modes[p.diff] .. "   最高 " .. p.records[p.diff] .. " 分")
  P.icon(P.hero(p.bee), 145, 169, 3)
  txt(29, 13, "六座花园，每园两台。体力和能量保留。", P.gold)
  txt(29, 17, "出发后不能换装或重试。体力耗尽即结算。")
  txt(29, 21, "每台二选一。第 4、8、12 台挑战蜂后。")
  txt(29, 25, "达到目标多得 20 分，每少一杆再加 20。")
  btn(g, 13, 32, 26, 1, "开始接力")
  btn(g, 41, 32, 26, 2, "返回")
end
local function route(g)
  local r = g.p.run
  page(
    "接力赛   " .. r.index .. " / 12",
    "体力 " .. r.hp .. "/" .. r.max .. "   能量 " .. r.energy .. "   " .. r.score .. " 分"
  )
  for i = 1, 2 do
    local n = Relay.offer(r, i)
    local x = 10 + (i - 1) * 31
    box(x, 12, 29, 24, P.pine, i == g.focus and P.gold or P.line)
    P.icon(n % 10 == 0 and 7 or (i == 1 and 11 or 6), x * 8 + 116, 145, 2)
    mid(x + 14, 24, D.regions[D.zone(n)] .. " / " .. L[n].name)
    mid(x + 14, 27, i == 1 and "补 2 点体力" or "充 2 格，虫群提前行动", P.mint)
    btn(g, x + 2, 31, 25, i, i == 1 and "花径  +100" or "险路  +180")
    P.area(x, 12, 29, 24, i)
  end
  foot("左右选路线    " .. key("a") .. " 开打     " .. key("b") .. " 保存回标题")
end
local function summary(g)
  local r = g.summary
  page(r.index > 12 and "接力赛完成" or "接力赛结束", D.modes[g.p.diff])
  P.icon(P.hero(g.p.bee), 320, 145, 3)
  mid(
    40,
    27,
    "通过 "
      .. (r.index - 1)
      .. " 台    "
      .. r.score
      .. " 分    最高 "
      .. g.p.records[g.p.diff]
      .. " 分",
    P.gold
  )
  btn(g, 27, 32, 26, 1, "返回花园")
end
local screens = {
  cup = cup,
  route = route,
  summary = summary,
  title = title,
  slots = slots,
  map = map,
  gear = gear,
  help = manual,
  win = result,
  lose = result,
  pause = function(g)
    small(g, "休息一下", {
      "继续",
      g.p.run and "玩法手册" or "重新开球",
      g.p.run and "退出接力赛" or "放弃并选台",
      "声音与画面",
      "保存回标题",
    })
    mid(40, 34, g.p.run and "接力 " .. g.p.run.index .. " / 12" or "花章  " .. S.label(g.b.n), P.mint)
    mid(40, 36, "飞行中退出会回到本杆开始", P.dim)
  end,
  settings = function(g)
    local rows = {}
    for i, t in ipairs({ "配乐", "音效", "粒子", "快速飞行" }) do
      rows[i] = t .. "     " .. (g.options[i] and "开" or "关")
    end
    small(g, "声音与画面", rows)
  end,
  confirm = function(g)
    small(
      g,
      ({
        stop = "结束本次接力赛？",
        new = "覆盖这份手记？",
        erase = "清除这份手记？",
        retry = "重新开始本台？",
        leave = "放弃本台进度？",
      })[g.action],
      { "确定", "取消" }
    )
    mid(40, 30, "此操作无法撤销", P.red)
  end,
}
function V.draw(g)
  local c = P.c
  P.resetAreas()
  if g.mode == "aim" or g.mode == "fly" or g.endAge and g.endAge > 0 then
    arena(g)
  else
    c:blit(P.cover, 0, 0)
    for j = 1, 25 do
      local x = math.floor((j * 171 + math.sin(g.clock + j) * 7) % 640)
      local y = math.floor((j * 93 - g.clock * 8) % 360)
      c:disc(x, y, j % 2 + 1, P.gold, 0.5 + 0.3 * math.sin(g.clock * 2 + j))
    end
    if g.mode ~= "title" then c:rect(0, 0, 640, 360, P.ink, 0.55) end
    screens[g.mode](g)
  end
  if g.failed then
    P.footer(g.saveError)
  elseif g.timer > 0 then
    P.footer(g.message)
  end
  if g.age < 0.14 and g.mode ~= "aim" and g.mode ~= "fly" and (not g.endAge or g.endAge <= 0) then
    c:rect(0, 0, 640, 360, P.ink, 0.35 * (1 - g.age / 0.14))
  end
  c:present("paint")
end
return V
