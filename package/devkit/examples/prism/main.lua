-- 两个世界图层分别提交实验室和晶体，最上层保留原生文字。
local gfx, M, C = phos.gfx, phos.math, phos.color
local W, H, TILE = 320, 180, 10
local room, model, label, walls
local angle, clock, running, lamp = 0, 0, true, true
local localized = phos.lang.pick

local plan = {}
for row = 1, H // TILE do
    local pillars = row >= 8 and row <= 13
    plan[row] = pillars and ".......##..............##......." or string.rep(".", W // TILE)
end

function init()
    phos.layer.create("room", {z = 1})
    phos.layer.create("model", {z = 2})
    phos.layer.create("label", {z = 3})
    label = phos.ui.region(0, 0, 80, 45, {layer = "label"})
    room, model = gfx.canvas(W, H), gfx.canvas(W, H)
    walls = phos.collision.grid(plan)
    phos.observe({
        angle = function() return angle end,
        running = function() return running end,
        lamp = function() return lamp end,
    })
end

function update(dt)
    local I = phos.input
    if I.pressed("a") then running = not running end
    if I.pressed("b") then lamp = not lamp end
    local turn = (I.down("right") and 1 or 0) - (I.down("left") and 1 or 0)
    angle = (angle + dt * (turn * 2.5 + (running and .6 or 0))) % (2 * math.pi)
    if running then clock = clock + dt end
end

local function chamber()
    local edge = C.mix(C.background, C.accent, .19)
    room:clear(C.background)
    for x = 0, W - 1, TILE do
        for y = 20, H - 21, TILE do
            room:rect(x, y, TILE - 1, TILE - 1, C.surface, .46)
            room:plot(x, y, edge)
        end
    end
    if lamp then
        room:light(walls, TILE, 160, 89, 126, C.accent, .35)
    end
    for _, x in ipairs({70, 230}) do
        room:rect(x, 70, 20, 60, C.background)
        room:rect(x + 1, 71, 18, 58, edge)
        room:rect(x + 2, 73, 16, 55, C.surface)
        for i = 0, 5 do room:line(x + 4, 83 + i * 6, x + 14, 79 + i * 6, C.background) end
        room:rect(x + 4, 119, 12, 2, C.warning)
        room:glow(x + 10, 120, 13, C.warning, .3)
    end
    for i = 0, 47 do
        local u, v = M.rotate(69, 0, math.pi * i / 24)
        room:disc(160 + math.floor(u), 89 + math.floor(v), i % 6 == 0 and 1 or 0, C.accent)
    end
    local step = gfx.frame(clock, 4, 7)
    for i = 1, 7 do
        room:rect(106 + 12 * i, 148, 9, 2, i <= step and C.accent or edge)
    end
end

-- 相机沿 +Z 看。三个顶点各自保留相机深度，面可以任意顺序提交。
local function prism()
    model:clear()
    local function vertex(x, y, z)
        x, z = M.rotate(x, z, angle)
        y, z = M.rotate(y, z, -.21)
        return {M.project(x, y, z + 4, 135, 160, 87 + math.sin(clock * 2) * 3)}
    end
    local function face(a, b, c, ink)
        model:triangle(a[1],a[2],a[3], b[1],b[2],b[3], c[1],c[2],c[3], ink)
    end
    local top, tip = vertex(0, -1.63, 0), vertex(0, 1.52, 0)
    local belt = {}
    for i = 1, 6 do
        local x, z = M.rotate(1.06, 0, i * math.pi / 3)
        belt[i] = vertex(x, -.11, z)
    end
    for i = 1, 6 do
        local a, b = belt[i], belt[i % 6 + 1]
        local shade = .5 + .5 * math.cos(angle + (i + .5) * math.pi / 3 + 2.25)
        local ink = C.mix(C.blue, C.accent, .2 + .8 * shade)
        face(top, a, b, C.mix(ink, C.text, shade ^ 4))
        face(tip, b, a, C.mix(ink, C.background, .65 - .50 * shade))
    end
    for i = 1, 20 do
        local u, v = M.rotate(45 + i % 9, 0, i * 2.4 + clock * .32)
        model:disc(math.floor(160 + u), math.floor(87 + v), i % 7 == 0 and 1 or 0, C.warning)
    end
end

function draw()
    chamber()
    prism()
    room:present("room")
    model:present("model")
    local key = phos.input.key_name
    label:print(2, 2, "PRISM   /   10", C.accent)
    label:print(64, 2, "320 x 180  RGBA", C.muted)
    label:print(2, 42, key("left") .. " / " .. key("right") .. localized{zh="  旋转", en="  TURN"}, C.text)
    local action = running and localized{zh="暂停", en="PAUSE"} or localized{zh="继续", en="RESUME"}
    label:print(33, 42, key("a") .. "  " .. action, C.text)
    label:print(59, 42, key("b") .. localized{zh="  光源", en="  LIGHT"}, C.warning)
end
