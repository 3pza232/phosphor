local maps = dofile("package/carts/bumble/gardens.lua")
assert(#maps == 60)
local function r(k) return k == "boss" and 24 or k == "bee" and 14 or 16 end
local names, min, count = {}, math.huge, 0
for i, map in ipairs(maps) do
  local c = {}
  assert(not names[map.name])
  names[map.name] = true
  assert(utf8.len(map.tip) <= 21)
  for j, o in ipairs(map.items) do
    count = count + 1
    c[o.k] = (c[o.k] or 0) + 1
    local a = r(o.k)
    assert(o.x >= 19 + a and o.x <= 461 - a and o.y >= 43 + a and o.y <= 333 - a)
    for t = 1, j - 1 do
      local p = map.items[t]
      local d = math.sqrt((o.x - p.x) ^ 2 + (o.y - p.y) ^ 2) - a - r(p.k)
      min = math.min(min, d)
      if d <= 10 then print(i, map.name, o.k, o.x, o.y, p.k, p.x, p.y, d) end
    end
  end
  assert(c.bee == 1 and map.items[1].k == "bee")
  assert((c.gate or 0) == 0 or c.gate == 2)
  assert((c.boss or 0) == (i % 10 == 0 and 1 or 0))
end
print(#maps, count, min)
assert(min > 10)
-- Conservative connectivity on a 2 px grid. Treat breakable wood as cleared;
-- consider teleports links and all other scenery permanent solids.
for i, m in ipairs(maps) do
  local blocked, links, queue, seen = {}, {}, {}, {}
  local function id(x, y) return x + 512 * y end
  for _, o in ipairs(m.items) do
    if o.k == "rock" or o.k == "flower" or o.k == "thorn" then
      for x = o.x - 32, o.x + 32, 2 do
        for y = o.y - 32, o.y + 32, 2 do
          if (x - o.x) ^ 2 + (y - o.y) ^ 2 < 32 ^ 2 then blocked[id(x, y)] = true end
        end
      end
    elseif o.k == "gate" then
      links[#links + 1] = id(o.x, o.y)
    end
  end
  local function add(key)
    local x, y = key % 512, key // 512
    if x >= 32 and x <= 448 and y >= 56 and y <= 320 and not (blocked[key] or seen[key]) then
      seen[key] = true
      queue[#queue + 1] = key
    end
  end
  add(id(m.items[1].x, m.items[1].y))
  for _, key in ipairs(queue) do
    if key == links[1] then add(links[2]) end
    if key == links[2] then add(links[1]) end
    add(key + 2)
    add(key - 2)
    add(key + 1024)
    add(key - 1024)
  end
  for _, o in ipairs(m.items) do
    if o.k ~= "rock" and o.k ~= "thorn" and o.k ~= "flower" then
      assert(seen[id(o.x, o.y)], m.name .. " " .. o.k)
    end
  end
end
print("Connectivity OK")
