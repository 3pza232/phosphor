local charts = require("charts")
local G = { count = #charts, keys = { "right", "up", "left", "down", "a" } }
local offset =
  { right = 1, left = -1, up = -7, down = 7, a = 0, [">"] = 1, ["<"] = -1, ["^"] = -7, v = 7, ["-"] = 0 }

function G.new(index)
  local chart = charts[index]
  local map = table.concat(chart, "", 4)
  assert(#map == 35)
  local bits, count = {}, 0
  for p = 1, #map do
    if map:sub(p, p) == "M" then
      bits[p] = 1 << count
      count = count + 1
    end
  end
  return {
    channels = map:find("[<>^v]") ~= nil,
    chart = chart,
    tide = chart[3],
    map = map,
    bits = bits,
    total = count,
    dock = map:find("H"),
    start = { p = map:find("S"), mail = 0, turn = 0, n = 0 },
  }
end

local function sail(g, p, d)
  local q = p + d
  if q < 1 or q > 35 or math.abs((q - 1) % 7 - (p - 1) % 7) > 1 or g.map:sub(q, q) == "#" then return p end
  return q
end

function G.won(g, s) return s.p == g.dock and s.n == g.total end

-- 主动撞礁不走时。随潮撞礁则停船，两段路径都能收信。
function G.step(g, s, key)
  local mid = sail(g, s.p, offset[key])
  if mid == s.p and key ~= "a" then return end
  local phase = s.turn % #g.tide + 1
  local p = mid
  local tile = g.map:sub(mid, mid)
  if tile ~= "o" then
    local current = offset[tile] or offset[g.tide:sub(phase, phase)]
    p = sail(g, mid, current)
  end
  local mail, n = s.mail, s.n
  for _, pos in ipairs({ mid, p }) do
    local bit = g.bits[pos] or 0
    if mail & bit == 0 and bit ~= 0 then
      n = n + 1
      mail = mail | bit
    end
  end
  return { p = p, mail = mail, n = n, turn = s.turn + 1, mid = mid }
end

return G
