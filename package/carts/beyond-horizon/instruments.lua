-- 线路贴合救援面板的六个舱室。弹窗打开时只保留仪表边缘。
local M = {}
local panel
function M.init()
  phos.layer.create("instruments")
  panel = phos.gfx.canvas(640, 360)
end

function M.draw(s, time, warning)
  local C = phos.color
  panel:clear()
  for i = 0, 3 do
    local x = (2 + 19 * i) * 8
    local c = i == 3 and warning and C.danger or i == 2 and C.warning or C.accent
    panel:rect(x, 8, 144, 1, c, 0.6)
    panel:rect(x, 8, 2, 40, c, 0.65)
    panel:glow(x + 20, 26, 24, c, 0.22)
  end
  if not s.panel then
    local function cable(a, b, x, y, dx, dy, len)
      local live = s.room == a or s.room == b
      local c = live and C.accent or C.muted
      for offset = -3, 3, 3 do
        panel:line(
          x + offset * dy,
          y + offset * dx,
          x + offset * dy + dx * len,
          y + offset * dx + dy * len,
          c,
          0.36
        )
      end
      if live then
        local u = math.floor((time * 26) % len)
        if s.room == b then u = len - u end
        local px, py = x + u * dx, y + u * dy
        panel:glow(px, py, 9, c, 0.74)
        panel:disc(px, py, 1, C.text)
      end
    end
    for i = 1, 6 do
      local x, y = 84 + 128 * ((i - 1) % 3), 84 + 72 * ((i - 1) // 3)
      if i <= 3 then cable(i, i + 3, x, y + 20, 0, 1, 31) end
      if i % 3 ~= 0 then cable(i, i + 1, x + 52, y, 1, 0, 23) end
      local c = i == s.room and C.text or C.muted
      for side = -1, 1, 2 do
        for edge = -1, 1, 2 do
          local u, v = x - 1 + side * 52, y - 1 + edge * 20
          panel:line(u, v, u - side * 9, v, c)
          panel:line(u, v, u, v - edge * 6, c)
        end
      end
      if i == s.room then
        panel:rect(x - 45, y - 13, 90, 1, C.background, 0.45)
        panel:rect(x - 45, y - 13, math.floor(90 * (time % 2) / 2), 1, C.text)
      end
    end
  end
  panel:present("instruments")
end
return M
