-- 保留可读字符作为实体与地形标记，浮窗打开时撤去像素层。
local Dungeon = {}
local film

function Dungeon.init()
  phos.layer.create("lantern")
  film = phos.gfx.canvas(640, 360)
end

function Dungeon.draw(S, C, world, elapsed, show)
  film:clear()
  local px, py = S.playfield()
  local ox, oy = px + 2, py + 2
  local map = world.map
  -- 每帧仅构造有限级光照，避免按地格分配颜色对象。
  local shades = {}
  local strength = world.flash > 0 and 0.36 or world.hood and 0.08 or 0.21
  for i = 0, 12 do
    local k = strength * i / 12
    shades[i] = { C.mix(C.background, C.green, k), C.mix(C.gray, C.text, k), C.mix(C.dark_gray, C.text, k) }
  end

  for my = 0, map.h - 1 do
    for mx = 0, map.w - 1 do
      local tile = map.tiles[my][mx]
      -- 未探索不画；已探索但当前不可见用暗灰记忆色（§7.2）。地板不能因为"非墙"就画出来。
      if world:visible(mx, my) or map:explored_at(mx, my) then
        local vis = world:visible(mx, my)
        local ch, col
        if tile == 0 then
          ch, col = "#", C.gray
        elseif tile == 1 then
          ch, col = ".", C.gray
        elseif tile == 2 then
          ch, col = "+", C.orange
        else
          ch, col = ">", C.cyan
        end
        if not vis then col = C.dark_gray end -- 记忆地形：暗灰
        local bg = C.black
        if vis then
          local dx, dy = mx - world.p.x, my - world.p.y
          local k = math.max(0, 1 - math.sqrt(dx * dx + dy * dy) / (world.radius + 1))
          local shade = shades[math.floor(k * 12)]
          bg = shade[1]
          if tile == 0 then
            col = shade[2]
          elseif tile == 1 then
            col = shade[3]
          end
        end
        local x, y = (ox + mx) * 8, (oy + my) * 8
        if tile == 0 and show then
          -- 石砖交错砌缝，暗墙仍显示已探索的轮廓。
          local face = vis and C.gray or C.dark_gray
          local seam = (my % 2) * 4 + 1
          film:rect(x, y, 8, 7, face, vis and 0.5 or 0.23)
          film:rect(x, y, 8, 1, col, vis and 0.8 or 0.38)
          film:rect(x + seam, y, 1, 7, C.black, 0.7)
          film:rect(x + seam + 1, y + 1, 1, 4, col, 0.18)
          if (mx * 13 + my * 7) % 5 == 0 then film:plot(x + 4, y + 4, C.black, 0.7) end
        else
          S.put(ox + mx, oy + my, ch, col, bg)
          if show and vis and tile == 3 then film:glow(x + 4, y + 4, 12, C.cyan, 0.38) end
        end
      end
    end
  end

  -- 只画"当前可见"的实体（记忆里的怪物/物品不画，§7.2）
  for _, g in ipairs(world.gold) do
    if world:visible(g.x, g.y) then S.put(ox + g.x, oy + g.y, "$", C.yellow) end
  end
  for _, it in ipairs(world.items) do
    if world:visible(it.x, it.y) then
      if it.kind == "heart" then
        local blink = (world.turn % 20) < 10
        S.put(ox + it.x, oy + it.y, "*", blink and C.white or C.yellow)
      else
        S.put(ox + it.x, oy + it.y, it.def.glyph, C[it.def.color] or C.white)
      end
    end
  end
  for _, m in ipairs(world.monsters) do
    if world:visible(m.x, m.y) then
      S.put(ox + m.x, oy + m.y, m.glyph, C[m.color] or C.white)
      if show then
        local x, y = (ox + m.x) * 8, (oy + m.y) * 8
        if m.hp < m.max_hp then
          film:rect(x, y + 7, 8, 1, C.black)
          film:rect(x, y + 7, math.ceil(m.hp * 8 / m.max_hp), 1, C.red)
        end
        if m.awake then film:rect(x + 6, y, 2, 1, C.orange) end
      end
    end
  end
  S.put(ox + world.p.x, oy + world.p.y, "@", C.cyan)
  if show then
    local x, y = (ox + world.p.x) * 8, (oy + world.p.y) * 8
    local tone = world.riposte and C.orange or world.hood and C.blue or C.green
    local intensity = 0.3 + 0.06 * math.sin(elapsed * 4)
    film:glow(x + 4, y + 4, world.flash > 0 and 30 or world.hood and 8 or 15, tone, intensity)
    for _, dx in ipairs({ 0, 7 }) do
      for _, dy in ipairs({ 0, 7 }) do
        film:plot(x + dx, y + dy, tone)
      end
    end
  end
  film:present("lantern")
end

return Dungeon
