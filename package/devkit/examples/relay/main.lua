-- API 11 组合示例。贴图来自可重绘画布，灯光和粒子都使用世界坐标。
local Game, Art = require("game"), require("art")
local C, I, gfx = phos.color, phos.input, phos.gfx
local floor, pick = math.floor, phos.lang.pick
local scene, hud, art, game, beam, sparks, walk, weld
local lamps = {}

function init()
    phos.layer.create("world")
    phos.layer.create("hud", {z=1})
    scene = gfx.canvas(320,180)
    hud = phos.ui.region(0,0,80,45,{layer="hud"})
    art, game = Art.new(), Game.new()
    local walls = art.map:collision({1,2,3,4})
    beam = gfx.light(walls, 10, 83)
    for i in ipairs(Game.stations) do lamps[i] = gfx.light(walls, 10, 34) end
    sparks = gfx.particles(128, 713)
    walk = gfx.animation({{frame=2, time=.12}, {frame=3, time=.12}})
    weld = gfx.animation({
        {frame=4, time=.12, event="spark"}, {frame=5, time=.14, event="spark"},
        {frame=4, time=.15, event="spark"}, {frame=5, time=.14},
    }, false)
    phos.observe({
        mode=function() return game.mode end,
        x=function() return game.x end,
        near=function() return Game.near(game) or 0 end,
        online=function() return game.count end,
        lamp=function() return game.lamp end,
        sparks=function() return sparks.count end,
    })
end

function update(dt)
    local dx = (I.down("right") and 1 or 0) - (I.down("left") and 1 or 0)
    local event = Game.step(game, dt, dx, I.pressed("a"), I.pressed("b"))
    if event == "reset" then
        game = Game.new()
        sparks:clear()
        walk:reset()
        return
    end
    if event == "repair" then weld:reset() end
    sparks:update(dt)
    if game.moving then walk:update(dt) end
    if game.mode == "repair" then
        for _, marker in ipairs(weld:update(dt)) do
            if marker == "spark" then
                phos.audio.beep(640, .065, {wave="noise", volume=.07, release=.045})
                sparks:emit(floor(game.x)+game.facing*8, 121, 24, C.warning, {
                    angle=-1.57, spread=3.9, speed=63, life=.65, gravity=132, trail=.05,
                })
            end
        end
        if weld.finished then
            Game.complete(game)
            phos.audio.beep(460, .14, {sweep=850, volume=.11})
        end
    end
end

local function towers(view)
    for i, world in ipairs(Game.stations) do
        local x = world - view
        local ink = game.fixed[i] and C.accent or C.danger
        if x > -38 and x < 358 then
            scene:rect(x-3, 84, 7, 46, C.background)
            scene:rect(x-1, 85, 2, 45, C.dark_gray)
            scene:rect(x, 69, 1, 16, C.background)
            for j = 0, 2 do
                scene:rect(x-6+j, 79+j*4, 13-j*2, 2, C.background)
            end
            scene:rect(x-7, 106, 15, 24, C.background)
            scene:rect(x-6, 107, 13, 18, C.surface)
            scene:rect(x-4, 110, 9, 5, ink, .65)
            for j = 1, 3 do scene:rect(x-3, 116+j*2, 7, 1, C.background) end
            local intensity = game.fixed[i] and .5 or .24 + .12*math.sin(game.time*4)
            lamps[i]:draw(scene,world,85,ink,{view_x=view,opacity=intensity})
            scene:disc(x, 69, 1, ink)
            scene:glow(x, 69, 9, ink, intensity)
            if game.fixed[i] then
                for j = 1, 3 do
                    local offset = 3 * j
                    scene:line(x-offset, 66-offset, x+offset, 66-offset, ink, .8-j*.15)
                end
            elseif game.mode == "walk" and Game.near(game) == i then
                local y = 96 + floor(math.sin(game.time*5)*2)
                scene:line(x-3,y,x,y+3,C.warning)
                scene:line(x+3,y,x,y+3,C.warning)
            end
        end
    end
end

local function interface()
    local label = pick{zh="余晖中继站",en="AFTERGLOW RELAY"}
    hud:print(2,1,label,C.accent)
    local status = pick{zh="已连接",en="LINKS"} .. "  " .. game.count .. " / " .. #Game.stations
    hud:print(62,1,status,C.text)
    local action = pick{zh="靠近中继站",en="FIND A RELAY"}
    if game.mode=="online" then action=pick{zh="重启",en="RESTART"}
    elseif game.mode~="walk" then action=pick{zh="修复中",en="REPAIRING"}
    elseif Game.near(game) then action=pick{zh="修复",en="REPAIR"} end
    if game.mode=="online" then
        hud:print(32, 1, pick{zh="全线恢复", en="LINK RESTORED"}, C.warning)
    end
    hud:print(2,41,I.key_name("left").." / "..I.key_name("right")..pick{zh="  移动",en="  MOVE"}, C.muted)
    hud:print(33,41,I.key_name("a").."  "..action,C.warning)
    hud:print(60,41,I.key_name("b")..pick{zh="  手电",en="  LAMP"}, C.text)
end

function draw()
    art.refresh()
    local x = floor(game.x)
    local view = floor(phos.math.clamp(x-126, 0, Game.width-320))
    scene:clear(C.background)
    scene:blit(art.sky,0,0)
    scene:blit(art.horizon,-floor(view*.5),0)
    art.map:draw(scene,view,0)
    towers(view)
    if game.lamp then
        local light = C.background.g > C.text.g and C.background or C.warning
        beam:draw(scene,x+game.facing*5,116,light,{
            angle=game.facing==1 and .08 or math.pi-.08,arc=.58,view_x=view,opacity=.49,
        })
    end
    local frame = game.mode=="repair" and weld.frame or game.moving and walk.frame or 1
    art.player:draw(scene,frame,x-view,Game.floor,{anchor_x=8,anchor_y=20,flip=game.facing<0})
    sparks:draw(scene,view,0)
    scene:rect(0,0,320,13,C.background)
    scene:rect(0,152,320,28,C.background)
    -- 进度条显示世界位置，三个刻度与地图上的站点一一对应。
    scene:rect(8,154,304,1,C.surface)
    for i, station in ipairs(Game.stations) do
        local u = 8 + floor(303 * station / Game.width)
        scene:rect(u-1,153,3,3,game.fixed[i] and C.accent or C.danger)
    end
    scene:rect(8 + floor(303 * x / Game.width),152,1,5,C.warning)
    scene:present("world")
    interface()
end
