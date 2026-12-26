-- 桥面坐标以世界像素计。规则只依赖输入和动画事件。
local G = { width = 720, height = 180, floor = 130, stations = {204, 405, 627} }

function G.new()
    return { x = 111, facing = 1, time = 0, count = 0, fixed = {}, mode = "walk", lamp = true }
end

function G.near(g)
    for i, station in ipairs(G.stations) do
        if not g.fixed[i] and math.abs(station - g.x) <= 26 then return i end
    end
end

function G.step(g, dt, direction, action, toggle)
    g.time = g.time + dt
    if toggle then g.lamp = not g.lamp end
    g.moving = false
    if g.mode == "online" then
        if action then return "reset" end
    elseif g.mode == "approach" then
        local gap = G.stations[g.target] - g.facing * 13 - g.x
        local step = 108 * dt
        if math.abs(gap) <= step then
            g.x, g.mode = g.x + gap, "repair"
            return "repair"
        end
        g.x = g.x + (gap < 0 and -step or step)
        g.moving = true
    elseif g.mode == "walk" then
        local id = G.near(g)
        if action and id then
            g.mode, g.target = "approach", id
            g.facing = G.stations[id] < g.x and -1 or 1
            return
        end
        if direction ~= 0 then
            local next_x = math.max(12, math.min(G.width - 12, g.x + direction * dt * 72))
            g.moving, g.x, g.facing = next_x ~= g.x, next_x, direction
        end
    end
end

function G.complete(g)
    if g.mode ~= "repair" then return end
    g.fixed[g.target] = true
    g.count, g.target = g.count + 1, nil
    g.mode = g.count == #G.stations and "online" or "walk"
end

return G
