local G = require("game")

-- 同一潮相、船位和信件集合有完全相同的后续航路。
return function(g, start)
  if G.won(g, start) then return 0 end
  local function id(s) return (s.mail * 35 + s.p) * #g.tide + s.turn % #g.tide end
  local queue, seen = { start }, { [id(start)] = true }
  local head = 1
  while head <= #queue do
    local s = queue[head]
    head = head + 1
    for _, key in ipairs(G.keys) do
      local t = G.step(g, s, key)
      if t and not seen[id(t)] then
        seen[id(t)] = true
        t.first = s.first or key
        if G.won(g, t) then return t.turn - start.turn, t.first end
        queue[#queue + 1] = t
      end
    end
  end
end
