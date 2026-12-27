-- 400×225 像素面板。标题与交互标签使用独立文字层。
local C = phos.color
local P = {
  ink = C.rgb(11, 18, 26),
  line = C.rgb(64, 81, 87),
  slate = C.rgb(28, 42, 50),
  gold = C.rgb(255, 181, 88),
  teal = C.rgb(100, 225, 207),
}
local glyphs = {
  base = "22411C3E36221C",
  rhino = "01070F1F3C7020",
  spine = "3E414141221408",
  blade = "04427F423C1800",
  prism = "081C2A492A1C08",
  flare = "08142A25233E1C",
  quake = "082A492A087F00",
  flux = "3649494936221C",
  arc = "060C183E0C1830",
  gale = "004122771C0800",
  aim = "082A1C771C2A08",
  city = "0018181B5B7B7F",
  dna = "413E1408143E41",
  heart = "00367F7F3E1C08",
  dial = "1C22414949221C",
  back = "0010207E201000",
  claw = "25254A4A141400",
  wind = "02017E007C0204",
  bolt = "060C183E0C1830",
  rush = "00241209122400",
  reset = "5C62417001221C",
  lock = "1C22223E363E3E",
  check = "00010244281000",
  tower = "082A49081C1C3E",
  unit = "001C3E7F2A3E00",
}
function P.icon(d, x, y, key, c, size)
  local bits = glyphs[key]
  size = size or 1
  for j = 0, 6 do
    local row = tonumber(bits:sub(2 * j + 1, 2 * j + 2), 16)
    for i = 0, 6 do
      if row & (64 >> i) ~= 0 then d:rect(x + i * size, y + j * size, size, size, c) end
    end
  end
end
function P.panel(d, x, y, w, h, c)
  d:rect(x, y, w, h, P.ink, 0.94)
  d:rect(x, y, w, 1, P.line)
  d:rect(x, y + h - 1, w, 1, P.line)
  d:rect(x, y, math.min(w // 3, 27), 2, c)
  if h < 45 then return end
  for i = 1, 3 do
    d:line(x + w - 6 * i - 1, y + 5, x + w - 6 * i + 2, y + 2, c, 0.65)
  end
end
function P.grid(d)
  d:rect(0, 0, 400, 225, P.ink, 0.935)
  for x = 0, 400, 20 do
    d:rect(x, 0, 1, 225, P.line, 0.19)
  end
  for y = 0, 225, 20 do
    d:rect(0, y, 400, 1, P.line, 0.19)
  end
  d:glow(110, 98, 124, P.teal, 0.075)
end
function P.bar(d, x, y, w, n, max, c)
  d:rect(x, y, w, 3, P.line)
  if n > 0 then d:rect(x, y, math.min(w, math.ceil(w * n / max)), 3, c) end
end
function P.button(v, b, focus, accent)
  local d, t = v.dst, v.text
  local x, y, w, h = b.x * 5, b.y * 5, b.w * 5, b.h * 5
  local c = focus and accent or b.active and P.teal or P.line
  local fill = focus and not b.locked and c or b.active and C.mix(P.slate, P.teal, 0.17) or P.slate
  local ink = b.locked and C.gray or focus and P.ink or b.active and P.teal or C.white
  d:rect(x + 2, y + 2, w, h, P.ink, 0.7)
  d:rect(x, y, w - 4, h, fill)
  d:rect(x + w - 4, y + 4, 4, h - 4, fill)
  d:rect(x, y, 2, h, c)
  d:rect(x, y, w - 4, 1, c)
  d:line(x + w - 4, y, x + w - 1, y + 3, c)
  if b.icon then P.icon(d, x + 6, y + h // 2 - 3, b.icon, focus and ink or accent) end
  local start = b.icon and 4 or b.action == "route" and 3 or 1
  if b.action == "route" then
    P.icon(d, x + 5, y + 9, b.value, b.locked and P.line or focus and P.ink or accent)
  end
  local dy = b.action == "pick" and 1 or (b.h - 1) // 2
  t:print(b.x + start, b.y + dy, phos.text.fit(b.text, b.w - start - 1), ink)
  if b.active and b.action ~= "difficulty" then P.icon(d, x + w - 10, y + 3, "check", ink) end
  if focus and b.w >= 26 and b.action ~= "talent" then P.icon(d, x + w - 15, y + h // 2 - 3, "rush", ink) end
end
return P
