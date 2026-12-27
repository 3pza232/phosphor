local Beast, Scenery, Hud = require("beast"), require("scenery"), require("hud")
local dashboard, Forces = require("dashboard"), require("forces")
local W, H = 400, 225
local View = {}
function View.new()
  phos.layer.create("world", { z = 1 })
  local labels = phos.layer.create("labels", { z = 2 })
  local art = Scenery.new()
  local cam = phos.gfx.camera3d(W, H, math.rad(60), 0.35, 180)
  return {
    cam = cam,
    forces = Forces.new(),
    art = art,
    dst = phos.gfx.canvas(W, H),
    layer = labels,
    text = phos.ui.region(0, 0, 80, 45, { layer = "labels" }),
  }
end

local function frame(camera, g)
  local title = g.mode == "title"
  local yaw = title and 2.65 + 0.24 * math.sin(g.time * 0.34) or g.yaw
  local sx, sz = math.sin(yaw), math.cos(yaw)
  local d = title and 14.1 or 18.3
  -- 战斗镜头与攻击轴共面，抬高视点，让准星越过背脊。
  local offset = title and 4.15 or 0
  local eye =
    { x = g.x - d * sx + offset * sz, y = title and 5.9 or 13.55 + g.pitch, z = g.z - d * sz - offset * sx }
  eye.y = eye.y + g.shake * math.sin(g.time * 86)
  local ahead = title and 0 or 6
  camera:look_at(
    eye.x,
    eye.y,
    eye.z,
    g.x + ahead * sx + offset * sz,
    title and 4 or 8.1,
    g.z + ahead * sz - offset * sx
  )
  return yaw, eye
end

function View.draw(v, g, p, m)
  v.layer:clear()
  local yaw, eye = frame(v.cam, g)
  Scenery.sky(v.dst, v.cam, yaw, eye, g)
  if v.form ~= g.form or v.tier ~= g.tier then
    v.form, v.tier = g.form, g.tier
    v.parts = Beast.new(g.form, g.tier)
  end
  Beast.draw(v.parts, v.cam, v.dst, g)
  if g.mode ~= "title" then Forces.draw(v, g) end
  Scenery.effects(v.art, v.cam, v.dst, g, v.parts.ray)
  Scenery.city(v.art, v.cam, v.dst, g, eye)
  Scenery.atmosphere(v.cam, v.dst, g)
  if m.page == "play" then
    Hud.draw(v, g)
  else
    dashboard(v, g, p, m)
  end
  v.dst:present("world")
end

return View
