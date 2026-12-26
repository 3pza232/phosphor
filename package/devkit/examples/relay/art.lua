local G = require("game")
local gfx, C, mix = phos.gfx, phos.color, phos.color.mix
local Art = {}
local function paper()
    local bg, fg = C.background, C.text
    return bg.r + 2*bg.g + bg.b > fg.r + 2*fg.g + fg.b
end
local function band(dst, y, color)
    dst:rect(0, y, dst.width, 1, color)
end

local function sky(dst)
    local base, warm = C.background, C.warning
    local light = paper()
    local horizon = mix(C.orange, warm, .3)
    for y = 0, 118 do
        local t = y / 118
        local sky_color = light and mix(base, C.blue, .17 * (1-t)) or mix(base,horizon,.08 + .79*t*t)
        band(dst, y, sky_color)
    end
    for i = 1, 73 do
        dst:plot(i * 193 % 320, i * i * 13 % 56, C.text, i % 5 * .1)
    end
    local sun = light and mix(C.danger, C.orange, .28) or mix(warm, C.text, .52)
    dst:glow(226, 72, 70, warm, light and .08 or .25)
    dst:disc(226, 72, 27, sun)
    for i = 1, 6 do
        dst:rect(198, 70 + i * 4, 56, i // 2, light and base or C.orange, .55)
    end
    for i = 1, 22 do
        local x, y = i * i * 43 % 320, 30 + i * 23 % 65
        dst:rect(x, y, 12 + i * 13 % 67, 1 + i % 2, C.muted, .15)
    end
    for ridge = 1, 2 do
        local color = light and mix(base,C.muted,.22 + ridge*.17) or mix(base,horizon,.49 - ridge*.14)
        for x = 0, 319 do
            local y = math.floor(77 + ridge * 10 + 7 * math.sin(x * .034 + ridge)
                + 4 * math.sin(x * .081) + (x * 7 // 11) % 3)
            dst:rect(x, y, 1, 130 - y, color)
        end
    end
    for i = 1, 32 do
        local x = i * 11 - 15
        local y = 76 + (i * 47 % 35) + (x > 170 and 11 or 0)
        local ink = light and mix(base, C.text, .46) or mix(base, C.orange, .21)
        dst:rect(x, y, 7 + i % 8, 130 - y, ink)
        dst:rect(x + 2, y - i % 5, 4, 6, ink)
        if i % 3 == 0 then dst:rect(x + 4, y - 14, 1, 16, ink) end
        for j = 1, 4 do
            dst:rect(x + 2, y + 3 * j, 2 + j % 2, 1, C.warning, (j * i % 4) * .15)
        end
    end
end

local function pylon(dst, x, y, ink)
    for side = -1, 1, 2 do
        dst:line(x + side * 2, y, x + side * 12, 130, ink)
        dst:line(x + side * 3, y, x + side * 13, 130, ink)
    end
    for n = 0, 6 do
        local w = 3 + n
        local a = y + (130-y) * n // 7
        local b = y + (130-y) * (n+1) // 7
        dst:line(x-w, a, x+w+1, b, ink)
        dst:line(x+w, a, x-w-1, b, ink)
        dst:line(x-w, a, x+w, a, ink)
    end
    for j = 0, 1 do
        local v = y + 9 + j * 15
        dst:rect(x-15, v, 31, 2, ink)
        dst:line(x-15, v, x, v-6, ink)
        dst:line(x+15, v, x, v-6, ink)
        for dx = -14, 14, 28 do dst:rect(x+dx, v, 2, 5, ink) end
    end
    dst:rect(x, y - 10, 1, 16, ink)
    dst:plot(x, y - 10, C.danger)
end

local function skyline(dst)
    local ink = paper() and mix(C.background, C.text, .74) or mix(C.background, C.orange, .085)
    for x = 0, dst.width - 1 do
        local y = 110 + (x // 17 * 19 % 9)
        dst:rect(x, y, 1, 136 - y, ink)
    end
    for i, x in ipairs({52, 305, 515}) do
        local y = 26 + (i-1) * 13
        pylon(dst, x, y, ink)
        for j = 0, 1 do
            local last = y + 14 + j * 15
            local span = i == 1 and 253 or 210
            for u = 1, span do
                local t = u / span
                local v = math.floor(y + 14 + j * 15 + 13 * t + 4 * t * (1-t) * (29 - j * 6))
                dst:line(x+u-1, last, x+u, v, ink)
                last = v
            end
        end
    end
end

local function tiles(dst)
    local steel = mix(C.background, C.accent, .33)
    local rim = mix(C.background, C.text, .45)
    -- 面板、警示条、支架、挡板，单格 10 × 10。
    for x = 0, 10, 10 do
        dst:rect(x, 0, 10, 10, C.background)
        dst:rect(x, 0, 10, 1, rim)
        dst:rect(x, 2, 9, 2, steel)
        dst:rect(x, 5, 10, 1, C.surface)
        dst:plot(x+2, 7, rim)
    end
    for i = 0, 3 do dst:line(11+i, 3, 14+i, 0, C.warning) end
    dst:rect(20, 0, 10, 10, C.background)
    dst:line(20, 0, 29, 9, steel)
    dst:line(29, 0, 20, 9, steel)
    dst:rect(30, 0, 10, 10, C.background)
    dst:rect(31, 1, 8, 8, steel)
    dst:rect(32, 3, 6, 5, C.surface)
    dst:line(32, 3, 37, 7, steel)
end

local function suit(dst)
    local colors = {
        k=C.background, j=C.orange, a=C.warning, w=C.text,
        s=C.dark_gray, v=C.accent, b=C.blue,
    }
    local body = {
        ".....kkkkkk.....", "....kaaaaajk....", "...kaawaaajjk...",
        "...kaakkkkkkk...", "...kjkvvvvwvk...", "...kjkbbvvvkk...",
        "....kjkkkkkk....", "..kkkaaaaajjk...", ".kskkjjjjjjk....",
        ".kvkkasssask....", ".kvkkajjkjjk....", ".kskkajjkjjk....",
        "..kkkjjjkssk....", "...kjjjjkkjk....", "...kkskksskk....",
    }
    local feet = {
        {"....ksk.ksk.....","....ksk.ksk.....","...kkk..kkk.....","...kssk.kssk...."},
        {"...ksk...ksk....","..ksk....ksk....","..kkk....kkk....","..kssk...kssk..."},
        {"....ksk..ksk....","....ksk.ksk.....","....kkk.kkk.....","....ksskkssk...."},
    }
    for i = 1, 5 do
        local x = (i-1)*16
        dst:sprite(x, i == 3 and 0 or 1, body, colors)
        dst:sprite(x, 16, feet[i] or feet[1], colors)
        if i >= 4 then
            local y = i == 4 and 8 or 12
            dst:line(x+10, 11, x+14, y, C.warning)
            dst:rect(x+14, y-1, 2, 2, C.text)
        end
    end
end

function Art.new()
    local skybox, horizon = gfx.canvas(320, 130), gfx.canvas(540, 140)
    local sheet, actor = gfx.canvas(40, 10), gfx.canvas(80, 20)
    local lines = {}
    for y = 0, 17 do
        local row = {}
        for x = 0, G.width // 10 - 1 do
            local tile = "."
            if y == 13 then tile = x % 7 < 2 and "!" or "=" end
            if y == 14 then tile = "X" end
            if y == 12 and x % 18 == 14 then tile = "#" end
            row[x+1] = tile
        end
        lines[y+1] = table.concat(row)
    end
    local map = gfx.tilemap(gfx.atlas(sheet,10,10), lines, {["."]=0, ["="]=1, ["!"]=2, X=3, ["#"]=4})
    local palette
    local function refresh()
        if palette == C.key() then return end
        palette = C.key()
        skybox:clear()
        horizon:clear()
        sheet:clear()
        actor:clear()
        sky(skybox)
        skyline(horizon)
        tiles(sheet)
        suit(actor)
    end
    return {sky=skybox, horizon=horizon, map=map, player=gfx.atlas(actor,16,20), refresh=refresh}
end

return Art
