local Beast, Scenery, Hud = require("beast"), require("scenery"), require("hud")
local W, H = 400, 225
local View = {}
function View.new()
  phos.layer.create("world", { z = 1 })
  local labels = phos.layer.create("labels", { z = 2 })
  local art = Scenery.new()
  local cam = phos.gfx.camera3d(W, H, math.rad(60), 0.35, 180)
  return {
    cam = cam,
    parts = Beast.new(),
    art = art,
    dst = phos.gfx.canvas(W, H),
    layer = labels,
    text = phos.ui.region(0, 0, 80, 45, { layer = "labels" }),
  }
end

local function frame(camera, g)
  local title = g.mode == "title"
  local yaw = title and 2.46 + 0.18 * math.sin(g.time * 0.34) or g.yaw
  local sx, sz = math.sin(yaw), math.cos(yaw)
  local d = title and 12.5 or 14.3
  local offset = title and 3.5 or 1.85
  local eye = { x = g.x - d * sx + offset * sz, y = title and 5.9 or 10.4, z = g.z - d * sz - offset * sx }
  eye.y = eye.y + g.shake * math.sin(g.time * 86)
  local ahead = title and 0 or 6
  camera:look_at(
    eye.x,
    eye.y,
    eye.z,
    g.x + ahead * sx + offset * sz,
    title and 4 or 4.9,
    g.z + ahead * sz - offset * sx
  )
  return yaw, eye
end

function View.draw(v, g, best)
  v.layer:clear()
  local yaw, eye = frame(v.cam, g)
  Scenery.sky(v.dst, v.cam, yaw, eye, g)
  Beast.draw(v.parts, v.cam, v.dst, g)
  Scenery.effects(v.art, v.cam, v.dst, g)
  Scenery.city(v.art, v.cam, v.dst, g, eye)
  Scenery.atmosphere(v.cam, v.dst, g)
  Hud.draw(v, g, best)
  v.dst:present("world")
end

function View.pause(v)
  Hud.pause(v)
  v.dst:present("world")
end
return View
