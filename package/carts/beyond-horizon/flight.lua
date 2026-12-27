-- 不接触输入、音频和存档。时间与资源结算顺序直接用于下一步预报。
local R = {}
local deadline = 18
R.interval = 5
local energy = { lift = -1, power = 6, charge = 1, cell = 2, log = -1, radio = -2, pods = -3, dock = -2 }

function R.clock(s)
  local left = math.max(0, deadline - s.turn)
  local next_wave = R.interval - s.turn % R.interval
  return left, next_wave <= left and next_wave or nil
end

-- 作业先结算，再扣呼吸和辐射。预览与实际推进共用同一次序。
function R.preview(s, id)
  local power = s.power + (energy[id] or 0)
  if power < 0 then return nil, -power end
  if id == "dock" then return s.oxygen, power end
  local air = s.oxygen + (id == "air" and 8 or 0) - 1
  if (s.turn + 1) % R.interval == 0 then
    if s.shield and power > 0 then return air, power - 1, "blocked" end
    return air - 2, power, "storm"
  end
  return air, power
end

function R.spend(s, report)
  s.oxygen, s.power, s.pulse = R.preview(s, report)
  s.report, s.turn = report, s.turn + 1
  if s.turn >= deadline or s.oxygen <= 0 then s.ending = "lost" end
  if s.ending ~= "" then s.report = s.ending end
end

function R.lift(s)
  if not s.grid then return end
  if s.room == 3 then return 4 end
  if s.room == 4 then return 3 end
end

function R.destination(room, key)
  if key == "left" and room % 3 ~= 1 then return room - 1 end
  if key == "right" and room % 3 ~= 0 then return room + 1 end
  if key == "up" and room > 3 then return room - 3 end
  if key == "down" and room <= 3 then return room + 3 end
end

function R.launch(s)
  s.oxygen, s.power = R.preview(s, "dock")
  s.ending = s.pods and (s.log and "truth" or "family") or (s.log and "proof" or "alone")
  s.report = s.ending
end

-- 三个相邻触点一起翻转，边缘不回绕。五灯全亮即锁定。
local masks = { 3, 7, 14, 28, 24 }
function R.flip(s)
  s.mask = s.mask ~ masks[s.cursor]
  return s.mask == 31
end

return R
