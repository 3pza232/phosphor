-- 世界按 8 像素/格投影。独立画布将光晕、边墙和细胞裁在上下读数之间。
local Game = require("game")
local Ocean = {}
local frame, sea, w, h
local hues = { "red", "orange", "yellow", "magenta", "green", "blue", "purple" }
local floor, sin, cos = math.floor, math.sin, math.cos

function Ocean.init()
  local _, _, width, height = phos.screen.playfield()
  w, h = width * 8, (height - 2) * 8
  sea = phos.gfx.canvas(w, h)
  frame = phos.gfx.canvas(640, 360)
  phos.layer.create("ocean")
end

local function visible(x, y, r) return x + r >= 0 and y + r >= 0 and x - r < w and y - r < h end

local function orbit(x, y, r, phase, col, rays)
  for i = 1, 48 do
    local a = phase + i * math.pi / 24
    local u, v = cos(a), sin(a)
    local endR = rays and (i % 4 == 0 and r or r * 0.73) or r
    local startR = rays and r * 0.62 or r - 2
    sea:line(x + floor(u * startR), y + floor(v * startR), x + floor(u * endR), y + floor(v * endR), col)
  end
end

local function cell(x, y, r, b, game, zoom)
  local C = phos.color
  local me = b.role == "player"
  local col = me and C.cyan or C[hues[(b.hue - 1) % #hues + 1]]
  local edge = me and (game.dash > 0 and C.white or C.accent) or col
  sea:glow(x, y, r + 9, col, 0.38)
  sea:disc(x, y, r, edge)
  sea:disc(x, y, r - 1, C.mix(col, C.black, 0.57))
  sea:disc(x, y - 1, r - 2, col, 0.57)
  sea:disc(x - r // 3, y - r // 3, math.max(1, r // 6), C.white, 0.9)
  sea:disc(x + r // 5, y + r // 5, r // 4, edge)
  if me then
    if game.pull > 0 then orbit(x, y, floor(14 * (game.pull * 2 % 1) * zoom), 0, C.cyan) end
    local top = y - r - 6
    for i = 0, 3 do
      sea:rect(x - 3 + i, top + i, 7 - i * 2, 1, C.white)
    end
    if b.merge_t > 0 then orbit(x, y, r + 4, game.time, C.yellow) end
  end
end

function Ocean.draw(game, camera)
  local C = phos.color
  local zoom = 8 / camera.scale
  local function X(x) return floor((x - camera.x) * zoom + w / 2) end
  local function Y(y) return floor((y - camera.y) * zoom + h / 2) end
  sea:clear(C.background)
  for x = math.max(0, floor((camera.x - w / zoom / 2) / 5) * 5), math.min(Game.WORLD_W, camera.x + w / zoom / 2), 5 do
    for y = math.max(0, floor((camera.y - h / zoom / 2) / 5) * 5), math.min(Game.WORLD_H, camera.y + h / zoom / 2), 5 do
      sea:plot(X(x), Y(y), C.muted, 0.5)
      if x % 20 == 0 and y % 20 == 0 then
        sea:rect(X(x) - 2, Y(y), 5, 1, C.cyan, 0.21)
        sea:rect(X(x), Y(y) - 2, 1, 5, C.cyan, 0.21)
      end
    end
  end
  local l, r, t, b = X(0), X(Game.WORLD_W), Y(0), Y(Game.WORLD_H)
  sea:rect(l, t, r - l, 2, C.gray)
  sea:rect(l, b, r - l, 2, C.gray)
  sea:rect(l, t, 2, b - t, C.gray)
  sea:rect(r, t, 2, b - t, C.gray)

  local tide = game.tide
  local tx, ty = X(tide.x), Y(tide.y)
  local radius = floor((12 + sin(game.time * 3) * 0.4) * zoom)
  sea:glow(tx, ty, radius, C.warning, 0.16)
  orbit(tx, ty, radius, game.time * 0.12, C.warning)
  for _, f in ipairs(game.food) do
    local x, y = X(f.x), Y(f.y)
    if visible(x, y, 10) then
      local col = f.gold and C.warning or f.ej and C.white or C.green
      sea:glow(x, y, 9, col, 0.5)
      sea:disc(x, y, math.max(1, floor(zoom * (f.gold and 0.5 or 0.3))), col)
      sea:plot(x, y - 1, C.white)
    end
  end
  for _, s in ipairs(game.spikes) do
    local x, y, sr = X(s.x), Y(s.y), floor(Game.SPIKE_R * zoom)
    if visible(x, y, sr) then
      sea:disc(x, y, floor(sr * 0.67), C.danger, 0.45)
      orbit(x, y, sr, game.time * 0.3, C.orange, true)
      sea:rect(x - 1, y - 5, 3, 7, C.white)
      sea:rect(x - 1, y + 3, 3, 2, C.white)
    end
  end
  for _, fx in ipairs(game.bursts) do
    orbit(X(fx.x), Y(fx.y), floor(zoom * (5 - fx.t * 10)), fx.t, C.yellow)
  end
  local blobs = game:ranked()
  for i = #blobs, 1, -1 do
    local blob = blobs[i]
    local x, y, sr = X(blob.x), Y(blob.y), math.max(3, floor(blob.r * zoom))
    if visible(x, y, sr + 9) then cell(x, y, sr, blob, game, zoom) end
  end
  frame:clear()
  frame:blit(sea, 0, 8)
  frame:present("ocean")
end

return Ocean
