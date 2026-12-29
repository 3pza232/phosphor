-- 重用同一宿主反复装卡。每轮都要经历资源释放、快照持有和带资源退出。
local G, C = phos.gfx, phos.color
local tick, canvas = 0, nil

local function empty()
    local r = G.resources()
    assert(r.pixels == 0 and r.depth_bytes == 0 and r.pending_pixels == 0)
    assert(r.snapshot_bytes == 0 and r.cached == 0)
end

function init()
    empty()
    phos.screen.put(0, 0, "I", C.white)
    assert(not phos.input.released("a") and phos.input.text() == "")
    phos.sys.capture_escape(true)
    phos.input.capture_mouse(true)
end

function update()
    tick = tick + 1
    if tick == 1 and not phos.input.down("a") then assert(require("transitions")) end
    if tick % 20 == 1 then
        if canvas then
            canvas:release()
            phos.layer.remove("world")
        end
        empty()
        phos.layer.create("world")
        canvas = G.canvas(160, 90)
        canvas:triangle(0, 0, 1, 20, 0, 1, 20, 20, 1, C.white)
        local r = G.resources()
        assert(r.pixels == 160 * 90 and r.depth_bytes > 0)
    end
    if phos.input.pressed("x") then error("soak update failure") end
end

function draw()
    canvas:present("world")
    if tick % 20 == 1 then assert(G.resources().snapshot_bytes >= 160 * 90 * 4) end
    if phos.input.pressed("y") then error("soak draw failure") end
end

-- Lua 关闭时仍可执行终结回调。它们触及的宿主状态也必须随本次会话回收。
sentinel = setmetatable({}, {__gc = function()
    phos.layer.create("late")
    phos.input.capture_mouse(true)
    phos.sys.capture_escape(true)
    require("late")
end})
