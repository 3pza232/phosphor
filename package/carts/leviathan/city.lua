-- 地块中心相隔 16。目标先占地，普通楼只在空位上生成。
local City = { step = 16, limit = 54 }
City.names = {
  { "西港", "Docks" },
  { "双桥", "Bridges" },
  { "市中心", "Midtown" },
  { "货场", "Freight" },
  { "工业园", "Factory" },
  { "要塞", "Fort" },
}
local districts = {
  { { 0, 0 } },
  { { -2, -1 }, { 2, 2 } },
  { { -2, 1 }, { 2, 1 }, { 0, 3, "heart" } },
  { { -2, -2 }, { 0, 0 }, { 2, 2 } },
  { { -2, 2 }, { 2, -2 }, { -2, -2 }, { 2, 2 } },
  { { -2, 0 }, { 2, 0 }, { 0, 1 }, { 0, 3, "heart" } },
}

function City.build(stage, random)
  local buildings, targets, taken = {}, {}, {}
  local function add(i, j, kind, height, width, hp, skin)
    local b = {
      x = i * City.step,
      z = j * City.step,
      kind = kind,
      h = height,
      w = width,
      hp = hp,
      max = hp,
      skin = skin,
    }
    buildings[#buildings + 1] = b
    taken[i * 10 + j] = true
    return b
  end
  for _, slot in ipairs(districts[stage]) do
    local core = slot[3] == "heart"
    local b = add(
      slot[1],
      slot[2],
      slot[3] or "sonar",
      core and 17 or 12,
      8,
      core and 460 + stage * 70 or 105 + stage * 90,
      4
    )
    b.shield = core
    targets[#targets + 1] = b
  end
  for j = -3, 3 do
    for i = -3, 3 do
      local plaza = stage == 2 and (j == 0 or i == 0) or stage == 3 and math.abs(i) == math.abs(j)
      if stage == 4 then
        plaza = i == 1 or i == -1
      elseif stage == 5 then
        plaza = i == 0 or j == 1
      elseif stage == 6 then
        plaza = math.abs(i) + math.abs(j) == 3
      end
      if not plaza and not taken[i * 10 + j] and not (i == 0 and j == -3) then
        local h = random(5, 11) + stage + ((math.abs(i) == 3 or j == 3) and 3 or 0)
        if i == 0 and j == -2 then h = 5 end
        add(i, j, "block", h, random(7, 10), h > 12 and 78 or 40, random(1, 3))
      end
    end
  end
  return buildings, targets
end

return City
