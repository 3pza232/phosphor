-- 相机的每个世界子格占 4×4 像素，界面和伤害文字仍在更高的字符图层。
local Physics = require("physics")
local Weapons = require("weapons")
local Worms = require("worms")
local Hud = require("hud")
local Scene = {}
local film, backdrop, cached
local SOLID = string.byte("1")

function Scene.init()
  film = phos.gfx.canvas(640, 360)
  backdrop = phos.gfx.canvas(640, 360)
  cached = {}
end

local function in_view(scene, i, j) return i >= 0 and i < scene.w and j >= 0 and j < scene.h end

local function put_at(scene, S, x, y, ch, col)
  local i, j = scene.camera:cell_of(x, y)
  if in_view(scene, i, j) then S:put(i, j, ch, col) end
end

local function pixel(scene, x, y)
  return math.floor((x - scene.ox) * 4) + 2, math.floor((y - scene.oy) * 4) + 2
end

-- 远景以相机三分之一速度平移，山脊只占天空的下半部。
local function ridge(scene, C)
  local offset = scene.ox * 1.3
  for x = 0, scene.w * 8 - 2, 2 do
    local u = x + offset
    local y = math.floor(
      265 - scene.oy * 1.6 + 21 * math.sin(u * 0.025) + 10 * math.sin(u * 0.053) + 3 * math.sin(u * 0.16)
    )
    if y < scene.h * 8 then
      backdrop:rect(x, y, 2, scene.h * 8 - y, C.background, 0.22)
      backdrop:rect(x, y, 2, 1, C.gray, 0.18)
    end
  end
end

local function landscape(scene, C)
  local soil = scene.terrain
  local lip = C.mix(C.background, C.green, 0.68)
  local vein = C.mix(C.background, C.orange, 0.28)
  local rock = C.mix(C.background, C.gray, 0.17)
  local water = C.mix(C.background, C.blue, 0.32)
  -- 纹理固定在世界坐标，镜头移动与爆破后仍能接上原有岩层。
  for row = 0, scene.h * 2 - 1 do
    local y = scene.oy + row
    local line, above = soil.rows[y], soil.rows[y - 1]
    local py = row * 4
    if y >= soil.WATER_Y then
      backdrop:rect(0, py, scene.w * 8, 4, water)
    elseif line then
      local depth = math.max(0, math.min(1, (soil.WATER_Y - y) / (soil.WATER_Y - 30)))
      local ground = C.mix(C.background, C.green, 0.1 + 0.2 * depth)
      for col = 0, scene.w * 2 - 1 do
        local x = scene.ox + col
        if line:byte(x) == SOLID then
          local px = col * 4
          local band = (y + math.floor(3 * math.sin(x * 0.14))) % 13
          local hash = (x * 17 + y * 23 + x * y) % 31
          backdrop:rect(px, py, 4, 4, band < 2 and rock or ground)
          if not above or above:byte(x) ~= SOLID then
            backdrop:rect(px, py, 4, 2, lip)
            backdrop:plot(px + hash % 4, py - 1, lip)
          elseif hash < 6 then
            backdrop:rect(px + 1, py + hash % 3, 2, 1, hash == 1 and vein or C.black, 0.65)
          end
        end
      end
    end
  end
end

-- 地形用不可变行字符串存储。检查视口上方一行，因为它决定草皮轮廓。
local function draw_backdrop(scene, C)
  local rows = scene.terrain.rows
  local dirty = cached.x ~= scene.ox or cached.y ~= scene.oy or cached.w ~= scene.w or cached.h ~= scene.h
  for i = -1, scene.h * 2 - 1 do
    local row = rows[scene.oy + i]
    if cached[i] ~= row then
      cached[i] = row
      dirty = true
    end
  end
  if dirty then
    backdrop:clear()
    ridge(scene, C)
    landscape(scene, C)
    cached.x, cached.y, cached.w, cached.h = scene.ox, scene.oy, scene.w, scene.h
  end
  film:blit(backdrop, 0, 0)
  for y = scene.terrain.WATER_Y, scene.oy + scene.h * 2 - 1 do
    local py = (y - scene.oy) * 4
    for x = 0, scene.w * 8 - 10, 24 do
      local ripple = math.floor(5 * math.sin(scene.flash * 3 + x + y))
      film:rect(x + ripple, py, 9, 1, C.blue, 0.55)
    end
  end
end

-- 空投箱：吊着降落伞往下飘，落地后伞收掉、只剩箱子。
-- 落地后一闪一闪——它是有时限的东西，"还剩多久"要一眼看得出来
local function draw_crate(S, C, scene)
  local supply, flash = scene.supply, scene.flash
  local c = supply and supply.crate
  if not c then return end
  if not c.landed then
    -- 伞：三个点当伞盖，两根绳连到箱子（一格一个字形，这样就读得出是降落伞）
    put_at(scene, S, c.x - 2, c.y - 8, ".", C.gray)
    put_at(scene, S, c.x, c.y - 8, "-", C.gray)
    put_at(scene, S, c.x + 2, c.y - 8, ".", C.gray)
    for k = 0, 4 do
      put_at(scene, S, c.x - 2, c.y - 6 + k, "|", C.gray)
      put_at(scene, S, c.x + 2, c.y - 6 + k, "|", C.gray)
    end
  end
  local lit = (not c.landed) or (math.floor(flash * 3) % 2 == 0)
  local tone = lit and C.yellow or C.orange
  put_at(scene, S, c.x - 3, c.y, "[", tone)
  put_at(scene, S, c.x - 1, c.y, "#", tone)
  put_at(scene, S, c.x + 1, c.y, "#", tone)
  put_at(scene, S, c.x + 3, c.y, "]", tone)
end

local function draw_effects(S, C, scene)
  local fx, fires, strikes = scene.particles, scene.fires, scene.strikes
  local projectiles, flash = scene.projectiles, scene.flash
  draw_crate(S, C, scene)
  for _, f in ipairs(fx) do
    local k = 1 - f.t / f.life -- 0 生 → 1 灭
    if f.kind == "ring" then
      local r = f.r * (0.35 + 0.85 * k)
      local col = (k > 0.66) and C.red or (k > 0.33 and C.orange or phos.color.warning)
      for a = 0, 15 do
        local ang = a * math.pi / 8
        put_at(scene, S, f.x + math.cos(ang) * r, f.y + math.sin(ang) * r, "*", col)
      end
    elseif f.kind == "spark" then
      -- 前半程是亮点，后半程变成被掀起来的土块，落回地面色
      put_at(
        scene,
        S,
        f.x,
        f.y,
        (k > 0.5) and "*" or "#",
        (k > 0.5) and phos.color.warning or phos.color.green
      )
    else
      put_at(scene, S, f.x, f.y, "·", phos.color.muted)
    end
  end
  for _, f in ipairs(fires) do
    for d = -f.radius, f.radius, 2 do
      put_at(scene, S, f.x + d, f.y, "~", C.orange)
    end
  end
  -- 天基炮：等待期画闪烁的落点标记（要让人有机会跑开），释放期画贯天光柱
  for _, s in ipairs(strikes) do
    local half = (s.spec.width or 6) / 2
    if s.t > 0 then
      if math.floor(flash * 8) % 2 == 0 then
        -- 落点标记：比光柱窄一格（两端各收一个子格）。**纯外观** ——
        -- 挖地与判伤用的是 s.x0/s.x1 那一对世界子格，与这里无关
        for d = -half + 1, half - 1, 1 do
          put_at(scene, S, s.x + d, s.y, (d == 0) and "V" or "-", C.cyan)
        end
      end
    elseif s.x0 then
      local x = (s.x0 - scene.ox) * 4
      local y = math.floor((s.tip - scene.oy) * 4)
      local width = (s.x1 - s.x0 + 1) * 4
      if y > 0 then
        film:rect(x, 0, width, y, C.cyan, 0.45)
        film:rect(x + width // 2, 0, 2, y, C.white)
        film:glow(x + width // 2, y, 28, C.cyan, 0.7)
      end
    end
  end
  for _, p in ipairs(projectiles) do
    local x, y = pixel(scene, p.x, p.y)
    local lastX, lastY = x, y
    for k = #p.trail, 1, -1 do
      local point = p.trail[k]
      local u, v = pixel(scene, point[1], point[2])
      film:line(lastX, lastY, u, v, C.orange, 0.65 * k / #p.trail)
      lastX, lastY = u, v
    end
    film:glow(x, y, 14, C.orange, 0.65)
    film:disc(x, y, 2, C.text)
  end
end

-- 瞄准杆表示方向与力度，青点只预演开火后半秒，远处落点仍要靠估风。
local function draw_aim(S, C, scene)
  local w, turn, camera = scene.current, scene.turn, scene.camera
  local charge_mode, aim_power = scene.charge, scene.power
  local VIEW_CW, VIEW_CH = scene.w, scene.h
  local a = math.rad(w.angle)
  local ux, uy = math.cos(a) * w.facing, -math.sin(a)
  local ox, oy = Physics.muzzle_of(w)
  local col = charge_mode and C.yellow or C.orange

  local len = 12 + aim_power * 96
  local x, y = pixel(scene, ox, oy)
  local u, v = pixel(scene, ox + ux * 3, oy + uy * 3)
  film:line(x, y, u, v, col)
  for d = 4, len, 2 do
    local tx, ty = ox + ux * d, oy + uy * d
    local i, j = pixel(scene, tx, ty)
    local buried = scene.terrain:solid(math.floor(tx), math.floor(ty))
    film:disc(i, j, d < 22 and 1 or 0, buried and C.gray or col)
  end

  -- 读数贴在虫子旁边并用底色垫住：角度与力度必须是"扫一眼就知道"的东西
  local i, j = camera:cell_of(w.x, w.y - 1)
  local bar_w = 14
  local filled = math.floor(aim_power * bar_w + 0.5)
  local spec = scene.weapon
  if spec and (spec.id == "shell" or spec.id == "cluster") then
    -- 复用实际积分器，只读碰撞。仅显示前半秒，远距离仍须估风。
    local ghost = Weapons.fire(spec, w)
    for frame = 1, 30 do
      local hit = Physics.step(ghost, 1 / 60, turn.wind, scene.probe)
      if hit then break end
      if frame % 4 == 0 then
        local gx, gy = pixel(scene, ghost.x, ghost.y)
        film:disc(gx, gy, 1, C.cyan)
      end
    end
    local fuse = (w.burst_time or 0) > 0 and string.format("%.1fs", w.burst_time)
      or phos.lang.pick({ zh = "触地", en = "IMPACT" })
    S:print(
      math.max(0, math.min(i - 7, VIEW_CW - 16)),
      math.min(j + 4, VIEW_CH - 1),
      phos.input.key_name("c") .. phos.lang.pick({ zh = " 引信 ", en = " FUSE " }) .. fuse,
      C.cyan
    )
  end
  local left = spec and (w.ammo[spec.id] or 0) or 0
  local ammo_txt = (left < 0) and "∞" or tostring(left)
  local label =
    string.format("%4d° %3d%%  x%s", math.floor(w.angle + 0.5), math.floor(aim_power * 100 + 0.5), ammo_txt)
  local bar = "[" .. string.rep("#", filled) .. string.rep(".", bar_w - filled) .. "]"
  local lx = math.max(0, math.min(VIEW_CW - #bar - 1, i - 7))
  local ly = math.min(VIEW_CH - 2, j + 2)
  -- 两行都**不垫底板**：省略底色 = 保留该格原有的底（世界自己的色），于是读数
  -- 只是"压在画面上的一层字"，既不会挖出一块块黑方块，也没有"底比字身宽一格"
  -- 这件事。可读性靠配色：白/黄/绿与地形（偏绿、偏暗）拉得开
  S:print(lx, ly, label, charge_mode and C.yellow or C.white)
  S:print(lx, ly + 1, bar, charge_mode and C.yellow or C.green)
end

local function draw_actors(S, C, scene)
  local camera = scene.camera
  for _, w in ipairs(scene.worms.list) do
    if w.alive then
      local col = scene.team_color(C, w.team, scene.turn.team == w.team)
      local x, y = pixel(scene, math.floor(w.x), math.floor(w.y))
      film:rect(x - 2, y - 5, 4, 7, col)
      film:rect(x - 2, y - 3, 4, 2, C.black)
      film:plot(x + (w.facing > 0 and 1 or -2), y - 3, C.white)
      film:rect(x - 2, y, 4, 1, C.black, 0.55)
      -- 选标与血条都画在角色**上方**（血条，再上是选标）：压在角色身上会看成"角色变高了"
      local i, j = camera:cell_of(w.x, w.y)
      if in_view(scene, i, j) then
        Hud.hp_bar(S, C, i, j - 2, w.hp / Worms.MAX_HP)
        if w == scene.current and scene.human then
          local blink = (math.floor(scene.flash * 4) % 2 == 0)
          S:put(i, j - 3, blink and "V" or "^", C.white)
        end
      end
    end
  end
end

function Scene.draw(scene)
  local C = phos.color
  scene.ox, scene.oy = scene.camera:origin()
  scene.weather:draw_sky(scene.base, C, scene.ox, scene.oy)
  film:clear()
  draw_backdrop(scene, C)
  draw_effects(scene.fx, C, scene)
  if scene.turn.phase == "aim" and scene.human and not scene.winner and scene.current then
    draw_aim(scene.aim, C, scene)
  end
  draw_actors(scene.actors, C, scene)
  film:present("fx")
end

return Scene
