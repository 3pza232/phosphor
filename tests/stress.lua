-- engine_stress.py 在打包时注入局部变量 workload。每次采样启动独立的 Player。
local frames, contacts = 0, 0
local world, particles, canvas
local layers = {}
local C = phos.color

function init()
    if workload == "layers" then
        for i = 1, 6 do
            local name = "plane" .. i
            phos.layer.create(name, {z = i})
            layers[i] = phos.ui.region(0, 0, 80, 45, {layer = name})
        end
    elseif workload == "particles" then
        phos.layer.create("fx")
        canvas = phos.gfx.canvas(320, 180)
        particles = phos.gfx.particles(2048, 117)
        particles:emitter(160, 90, 4096, C.cyan, {life = 1, speed = 55, end_color = C.blue})
    elseif workload == "collision" then
        -- 80 条互不相交的轨道。错开反弹时刻，让同一步内出现多轮碰撞。
        world = phos.collision.world({cell = 8})
        for i = 1, 80 do
            local x, y = (i % 16) * 64, math.floor(i / 16) * 16
            world:add({x = x, y = y, w = 1, h = 6, mass = 0})
            world:add({x = x + 42, y = y, w = 1, h = 6, mass = 0})
            world:add({x = x + 1.25 + (i % 40), y = y, w = 1, h = 1, vx = -120, bounce = 1})
        end
    else
        assert(workload == "idle")
    end
    phos.observe({
        frames = function() return frames end,
        contacts = function() return contacts end,
        particles = function() return particles and particles.count or 0 end,
    })
end

function update(dt)
    frames = frames + 1
    if particles then particles:update(dt) end
    if world then
        local hits, left = world:step(dt)
        assert(left == 0, "collision budget exhausted")
        contacts = contacts + #hits
        local body = world:body(3)
        assert(body.x >= 65 and body.x <= 105)
    end
end

function draw()
    if particles then
        canvas:clear(C.black)
        particles:draw(canvas)
        canvas:present("fx")
    end
    for i, layer in ipairs(layers) do
        for y = i - 1, 44, 6 do
            layer:print((y + frames) % 60, y, "PHOSPHOR", C.white)
        end
    end
    phos.screen.print(0, 0, tostring(frames), C.yellow)
end
