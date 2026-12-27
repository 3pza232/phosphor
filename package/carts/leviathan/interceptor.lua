-- 截击机锁定后沿原航线俯冲。吐息可击落，冲撞可迎头拦截。
local Interceptor = {}
local sin, cos = math.sin, math.cos

function Interceptor.step(g, dt)
  if g.stage == 1 then return end
  local jet = g.jet
  if not jet then
    g.scramble = g.scramble - dt
    if g.scramble > 0 then return end
    local a = g.yaw
    jet = { x = g.x + 42 * sin(a), z = g.z + 42 * cos(a), yaw = a + math.pi, y = 23, t = 0 }
    g.jet = jet
    g.events.siren = true
  end
  jet.t = jet.t + dt
  if jet.t < 1.15 then
    jet.yaw = math.atan(g.x - jet.x, g.z - jet.z)
    jet.y = 23 - jet.t * 6
  else
    jet.y = math.max(4, 16 - (jet.t - 1.15) * 12)
  end
  local speed = jet.t < 1.15 and 11 or 30
  jet.x, jet.z = jet.x + dt * speed * sin(jet.yaw), jet.z + dt * speed * cos(jet.yaw)
  local dx, dz = jet.x - g.x, jet.z - g.z
  local caught = jet.y <= 9 and dx * dx + dz * dz < 23
  local b = g.beam
  local shot = false
  if b and b.life > 0.25 then
    local x, z = jet.x - b.x, jet.z - b.z
    local forward = x * sin(b.yaw) + z * cos(b.yaw)
    shot = forward > 0 and forward < 60 and math.abs(x * cos(b.yaw) - z * sin(b.yaw)) < 6
  end
  if shot or caught then
    g.events.blast = true
    if shot or g.dash > 0 or g.phase > 0 then
      g.score = g.score + 800
      g.airKills = g.airKills + 1
      g.power = math.min(100, g.power + 30)
      g.events.intercept = true
      g.intercept = 1.3
      if shot then b.arc = { x = jet.x, y = jet.y, z = jet.z } end
    elseif g.hurt <= 0 then
      g.hp = math.max(0, g.hp - math.ceil(18 * g.plan.attack))
      g.hurt, g.shake = 0.5, 0.3
      g.events.hurt = true
    end
    g.jet = nil
  elseif jet.t > 3 then
    g.jet = nil
  end
  if not g.jet then g.scramble = g.stage % 3 == 0 and 3 or 3.5 end
  if shot or caught then return jet end
end

return Interceptor
