-- 每个坐标占两字节，列 a..m 从左到右，行 1..9 从上到下。
-- 同类可连续写多个坐标。用固定展开顺序保证碰撞顺序及回放可重现。
local levels = {}
local order = {
  "bee",
  "red",
  "blue",
  "moth",
  "slime",
  "wasp",
  "boss",
  "rock",
  "flower",
  "thorn",
  "honey",
  "gate",
  "wood",
}
local function board(name, par, tip, map)
  local items = {}
  for _, k in ipairs(order) do
    local s = map[k] or ""
    for n = 1, #s, 2 do
      items[#items + 1] = { k = k, x = 48 + (s:byte(n) - 97) * 32, y = 68 + (s:byte(n + 1) - 49) * 30 }
    end
  end
  levels[#levels + 1] = { name = name, par = par, tip = tip, items = items }
end

-- 苜蓿地 · 直线、借边、回弹
board("第一球", 1, "不用转向，直接发射就能击中红虫。", {
  bee = "c5",
  red = "j5",
})
board("上下两路", 2, "瞄准一只，再看反弹后会去哪里。", {
  bee = "b5",
  red = "i2i8",
})
board("绕石", 2, "石头打不碎，试着从上沿反弹。", {
  bee = "b5",
  red = "k5g2c8",
  rock = "g5",
})
board("硬壳", 2, "蓝甲虫要撞两下。试试正面回弹。", {
  bee = "d5",
  blue = "l5",
  red = "g8",
  rock = "h2",
})
board("三叶草", 2, "擦过虫子边缘能改变反弹角度。", {
  bee = "g8",
  red = "c4g2k4",
  rock = "g5",
  honey = "k8",
})
board("花心", 3, "撞花能飞得更远，经过蜂蜜能补血。", {
  bee = "b5",
  flower = "g5",
  red = "d2d8k5",
  blue = "j2",
  honey = "j8",
})
board("窄门", 3, "沿中线打进窄门，再清理两侧。", {
  bee = "b5",
  blue = "k5",
  red = "k2k8c2",
  rock = "g3g7",
  flower = "c8",
})
board("双塔", 3, "沿上边回弹，两只蓝甲虫都在那一排。", {
  bee = "g5",
  blue = "b2l2",
  red = "b8l8",
  rock = "e5i5",
  flower = "g8",
  honey = "g2",
})
board("田埂", 3, "对准上方的花，争取一次多撞几只。", {
  bee = "b8",
  flower = "b2k8",
  rock = "e3h6",
  red = "e7h2k4",
  blue = "l1c5",
  honey = "g9",
})
board("草间蜂后", 4, "对准蜂后直打，让它把你弹回去。", {
  bee = "c5",
  boss = "k5",
  red = "g2g8",
  flower = "a5",
  honey = "m2",
  rock = "j1j9",
})

-- 石榴园 · 抢先处理黄蜂，控制反弹避免刺球
board("急性子", 3, "黄蜂出手快，先打掉最近的一只。", {
  bee = "b7",
  wasp = "g7k3",
  blue = "d2",
  red = "l8",
  rock = "g4",
  flower = "b4",
})
board("带刺的果子", 3, "碰刺球会受伤，试试从上边绕过去。", {
  bee = "b5",
  thorn = "g5",
  wasp = "k5",
  red = "e2i8",
  blue = "c8",
  honey = "k2",
})
board("井口", 3, "先打井口的黄蜂，再进井里。", {
  bee = "g1",
  wasp = "g4",
  thorn = "e4i4",
  rock = "e7i7",
  blue = "g8",
  red = "b5l5",
  honey = "k1",
})
board("石榴籽", 3, "沿边打黄蜂，避开中间的刺球。", {
  bee = "b5",
  wasp = "b2b8",
  blue = "k3k7",
  flower = "m5",
  thorn = "e5h5",
  red = "g2",
  honey = "g8",
})
board("树杈", 3, "两条斜线都通向树梢。", {
  bee = "g5",
  rock = "e3i3g8",
  wasp = "b1l1",
  red = "d7j7",
  blue = "g1",
  flower = "a5m5",
  honey = "c3",
})
board("落果", 4, "从下边打回去，别急着碰花。", {
  bee = "j7",
  thorn = "d4g6j4",
  flower = "g2",
  red = "a3m3g9",
  wasp = "d8",
  blue = "b6l1",
  honey = "g4",
})
board("围栏", 5, "墙后有蜂蜜，绕到背后再打。", {
  bee = "m5",
  rock = "i3i7e3e7",
  thorn = "i5",
  blue = "b2b8",
  wasp = "g5",
  red = "l2l8",
  honey = "a5",
  flower = "e5",
})
board("晒场", 3, "沿对角线切过晒场，留意黄蜂。", {
  bee = "c8",
  wasp = "e6k2",
  blue = "d2k8",
  red = "h4b5",
  thorn = "g1g9",
  flower = "a1m9",
  honey = "j5",
})
board("夹道", 4, "先打同一排，再借花转向。", {
  bee = "b2",
  red = "b8l2",
  blue = "h2e8",
  wasp = "e2i8",
  thorn = "c5k5",
  rock = "g5",
  flower = "l8",
  honey = "a5",
})
board("果园蜂后", 5, "先除黄蜂。直击蜂后可避开两侧的刺。", {
  bee = "g8",
  boss = "g3",
  wasp = "c7k7",
  blue = "m2",
  flower = "a2",
  thorn = "d4j4",
  honey = "e9i9",
})

-- 薄荷溪 · 可破坏的木头、会治疗的飞蛾
board("浮木", 3, "木头撞一次就碎，先给自己开条路。", {
  bee = "b5",
  wood = "f3f5f7",
  wasp = "j5",
  red = "l2l8",
  blue = "b2",
  flower = "b8",
  honey = "h8",
})
board("扑翅", 3, "飞蛾会给受伤的同伴回血，优先击落。", {
  bee = "g8",
  moth = "g2",
  blue = "c3k3",
  rock = "e5i5",
  red = "b8l8",
  honey = "g5",
})
board("小木桥", 3, "从桥面直打，木头碎了再打飞蛾。", {
  bee = "b5",
  wood = "e5i5",
  moth = "l5",
  blue = "g2g8",
  wasp = "c2",
  flower = "c8",
  rock = "k2k8",
  honey = "g5",
})
board("分水", 4, "先选一侧，别让飞蛾反复治疗蓝甲虫。", {
  bee = "g5",
  moth = "b2l8",
  red = "d7j3",
  blue = "b8l2",
  rock = "g2g8",
  wood = "e4i6",
  flower = "a5m5",
})
board("水车", 4, "顺着水车的空隙斜打。", {
  bee = "a5",
  flower = "g5",
  rock = "d4h2j6f8",
  wood = "f4h6",
  blue = "b1l9",
  moth = "l3",
  wasp = "c8",
  red = "m6",
  honey = "i8",
})
board("漂来的刺", 3, "打穿木头后，小心后面的刺球。", {
  bee = "b8",
  wood = "e2e5e8",
  thorn = "g2g8",
  moth = "k5",
  blue = "l2l8",
  wasp = "c4",
  flower = "m5",
  honey = "g5",
})
board("浅滩", 4, "两只黄蜂都在同一条斜线上。", {
  bee = "c2",
  rock = "f3h7",
  wood = "b5l5",
  blue = "f8k1",
  wasp = "g5k8",
  moth = "b8",
  red = "i3",
  flower = "m9",
  honey = "d5",
})
board("双闸", 4, "从中间借边，打掉闸门外的飞蛾。", {
  bee = "g5",
  wood = "d2d5d8j2j5j8",
  moth = "a5m5",
  blue = "b2l8",
  wasp = "f1h9",
  flower = "g3g7",
  honey = "l2",
})
board("折返", 4, "两排蓝甲虫都靠近边线，沿边回弹。", {
  bee = "g8",
  moth = "g2",
  blue = "b2b8l2l8",
  wood = "e5i5",
  thorn = "c5k5",
  red = "e2i8",
  honey = "a5m5",
  flower = "g5",
})
board("桥下蜂后", 4, "先沿边打飞蛾，再拆桥。", {
  bee = "c8",
  boss = "k5",
  moth = "c2",
  wasp = "l1l9",
  wood = "g3g5g7",
  thorn = "e1e9",
  flower = "b5",
  honey = "i2i8",
})
-- 菌木坡 · 分裂后的幼虫会改变下次回弹
board("绿团子", 3, "绿虫会分裂，给第二次出手留点余地。", {
  bee = "b5",
  slime = "i5",
  red = "d2d8",
  blue = "l2",
  flower = "l8",
  honey = "g2",
})
board("两朵伞", 3, "先清一侧，别让小虫占满中路。", {
  bee = "g5",
  slime = "c5k5",
  red = "b2l2",
  rock = "e3i3",
  wood = "c8k8",
  flower = "g8",
  honey = "g1",
})
board("蛀洞", 4, "木头挡着飞蛾，也能帮你反弹。", {
  bee = "b2",
  moth = "l2",
  wood = "e2i2",
  slime = "g6",
  blue = "c8k8",
  wasp = "c5",
  rock = "k5",
  flower = "g9",
  honey = "g2",
})
board("沿坡滚", 4, "斜着打，顺便撞开下方的木头。", {
  bee = "l2",
  slime = "h4d7",
  red = "e2i8",
  wasp = "b4",
  thorn = "j6",
  rock = "f5",
  wood = "b8",
  flower = "m8",
  honey = "a1",
})
board("菌圈", 5, "先处理圈里的绿虫，打空再出圈。", {
  bee = "g6",
  slime = "g4",
  rock = "d5j5",
  wood = "e2i2e8i8",
  blue = "a5m5",
  wasp = "b1l9",
  flower = "b9l1",
  honey = "g8",
})
board("朽木堆", 5, "飞蛾在木堆背后，木钻能帮你穿过去。", {
  bee = "a5",
  wood = "d3d5d7g3g7j3j5j7",
  slime = "b1l9",
  moth = "m5",
  blue = "g5",
  flower = "b9",
  honey = "l1",
})
board("小径", 4, "沿下边回弹，绕开刺球。", {
  bee = "b5",
  thorn = "e3i6",
  rock = "d7j2",
  slime = "b2l8",
  wasp = "g4",
  blue = "l4",
  red = "g8",
  flower = "a9",
  honey = "g1",
})
board("三胞胎", 4, "集中处理一团，再换下一团。", {
  bee = "g5",
  slime = "c7g2k7",
  flower = "b2l2",
  wood = "e5i5",
  red = "g9",
  honey = "a5m5",
})
board("交错", 4, "留意上方的飞蛾和下方的黄蜂。", {
  bee = "c3",
  moth = "l2",
  wasp = "c8k8",
  slime = "e6i4",
  blue = "g1",
  rock = "b5l5",
  wood = "g5",
  thorn = "g8",
  honey = "e1i9",
})
board("树洞蜂后", 5, "瞄准蜂后的正面，别把绿虫一起撞散。", {
  bee = "g9",
  boss = "g3",
  slime = "b5l5",
  wood = "e6i6",
  flower = "b2l2",
  thorn = "d3j3",
  honey = "c8k8",
})

-- 紫藤架 · 两个花洞连接不相邻的路线
board("穿花", 3, "两个花洞相通，瞄准最近的入口。", {
  bee = "b7",
  gate = "e7i3",
  red = "l3b2",
  blue = "l8",
  rock = "g5g8g2",
  flower = "d4",
  honey = "i7",
})
board("侧门", 3, "从上方的花洞绕到石墙后面。", {
  bee = "c8",
  gate = "c3k7",
  rock = "g1g3g5g7g9",
  wasp = "k3",
  blue = "i5m5",
  red = "e2",
  flower = "b5",
  honey = "i9",
})
board("吊篮", 4, "黄蜂就在出口旁，先解决它。", {
  bee = "a5",
  gate = "d5g2",
  wood = "e3i3",
  thorn = "g5",
  wasp = "j2",
  blue = "c8k8",
  slime = "l5",
  flower = "g8",
  honey = "b2",
})
board("藤结", 4, "用花洞切到另一边，避开中间的刺。", {
  bee = "g5",
  gate = "b5l5",
  rock = "e2i8",
  thorn = "g3g7",
  moth = "a2m8",
  blue = "c8k2",
  red = "e6i4",
  honey = "k6",
  flower = "c4",
})
board("倒挂", 4, "向下打进花洞，看看另一头的落点。", {
  bee = "c2",
  gate = "c6k2",
  slime = "k6",
  wasp = "f8",
  blue = "g2b9",
  wood = "g4g6",
  flower = "m9",
  red = "m4",
  honey = "a4",
})
board("回廊", 4, "沿墙的两端都能绕过去。", {
  bee = "g5",
  gate = "b2l8",
  rock = "d3d5d7j3j5j7",
  moth = "b8",
  blue = "l2i1e9",
  wasp = "g2g8",
  flower = "a5m5",
  honey = "f3h7",
})
board("斜插", 3, "斜着穿过入口，处理下方的虫群。", {
  bee = "a1",
  gate = "d4i5",
  slime = "l8c8",
  thorn = "f4h6",
  rock = "k2",
  flower = "g1",
  red = "m5",
  blue = "g9",
  wasp = "b6",
  honey = "e7",
})
board("藏花", 4, "从花洞钻到木头后面。", {
  bee = "g2",
  gate = "g8g4",
  wood = "e6g6i6",
  slime = "b5",
  blue = "b2l8",
  moth = "l2",
  wasp = "b8l5",
  rock = "e4i4",
  flower = "a7m3",
  honey = "e1i9",
})
board("串铃", 4, "从两端切入，逐个击破。", {
  bee = "g5",
  gate = "c5k5",
  slime = "g2g8",
  thorn = "e5i5",
  blue = "c2k8",
  moth = "k2",
  wasp = "c8",
  flower = "a1m9",
  honey = "a9m1",
})
board("藤架蜂后", 5, "从花洞进入对面，留意上方的飞蛾。", {
  bee = "b5",
  gate = "e5i5",
  boss = "l5",
  rock = "g2g4g6g8",
  moth = "k1",
  slime = "c8",
  wasp = "d2",
  flower = "l9",
  honey = "a2i8",
})

-- 日光房 · 组合题
board("花架", 4, "两只飞蛾分别在花架两端。", {
  bee = "g9",
  moth = "a5m5",
  blue = "d2g2j2",
  slime = "g5",
  wood = "c5k5",
  rock = "e7i7",
  flower = "b8l8",
  honey = "b1l1",
})
board("折扇", 5, "先打中路的蓝甲虫，再打两侧的黄蜂。", {
  bee = "g8",
  wasp = "c4g2k4",
  slime = "a2m2",
  thorn = "e5i5",
  blue = "g5",
  wood = "d8j8",
  honey = "b7l7",
})
board("修枝", 4, "中间一排木头的后面藏着刺球。", {
  bee = "b5",
  wood = "e2e5e8i2i5i8",
  slime = "g2g8",
  wasp = "k5",
  blue = "b2l8",
  thorn = "g5",
  moth = "l2",
  honey = "b8",
  flower = "m5",
})
board("盆栽", 5, "三个花盆里各有一只绿虫。", {
  bee = "g1",
  slime = "c5g5k5",
  wood = "c7g7k7",
  rock = "e6i6",
  wasp = "b2l2",
  blue = "g9",
  flower = "a8m8",
  honey = "e3i3",
})
board("花窗", 4, "四个角都有蓝甲虫，先打飞蛾。", {
  bee = "g5",
  gate = "g1g9",
  blue = "b2l2b8l8",
  moth = "d5j5",
  wasp = "e2i8",
  rock = "i2e8",
  thorn = "a5m5",
  honey = "f7h3",
})
board("对开门", 5, "先从一边入手，再从花洞换边。", {
  bee = "g5",
  gate = "b5l5",
  slime = "b2l8",
  blue = "b8l2",
  moth = "g1",
  wood = "e3e5e7i3i5i7",
  wasp = "g9",
  flower = "m3a7",
  honey = "d1j9",
})
board("高低台", 5, "对面有两只黄蜂，斜打可以绕过刺球。", {
  bee = "b8",
  gate = "b3l2",
  wasp = "l5l8",
  thorn = "e2i8",
  rock = "d5j5",
  slime = "g3g7",
  blue = "a5j1",
  flower = "g5",
  honey = "e8i2",
})
board("蝴蝶结", 4, "从中央切入，两边都能借花延长航程。", {
  bee = "g8",
  slime = "d3j3",
  blue = "c7k7",
  moth = "g2",
  thorn = "e5i5",
  wasp = "g5",
  flower = "a4m4",
  wood = "a8m8",
  honey = "e1i1",
})
board("最后一排", 4, "三只绿虫都在上排，先清前面的黄蜂。", {
  bee = "g8",
  slime = "c2g2k2",
  wasp = "e6i6",
  moth = "a5m5",
  blue = "g5",
  wood = "e3i3",
  thorn = "d8j8",
  flower = "a9m9",
  honey = "b7l7",
})
board("日光房蜂后", 5, "先清飞蛾和黄蜂，再贴近蜂后直打。", {
  bee = "g9",
  boss = "g3",
  wasp = "d7j7",
  moth = "g6",
  slime = "b3l3",
  gate = "a8m8",
  flower = "d1j1",
  thorn = "d4j4",
  honey = "b6l6",
})

return levels
