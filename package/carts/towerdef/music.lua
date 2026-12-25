-- 负荷极限 · 每段 16 步。尾段留白后回到主句。
local function bar(low, inner, high, drums)
  return {
    bass = {wave="triangle", volume=.56, attack=.022, release=.16, steps=low},
    pad = {wave="sine", volume=.29, attack=.07, release=.24, steps=inner},
    lead = {wave="triangle", volume=.36, attack=.018, release=.17, steps=high},
    perc = {volume=.23, steps=drums},
  }
end

return {
  bpm = 116, loop = true,
  order = {"A","B","C","D","A","F","G","H","E","F","C","B","E","D","G","H"},
  patterns = {
    A = bar("E2 = = - - - E2 - E2 = - - - - E2 -",
            "- - - - G3 = = = = = - - G3 = - -",
            "- - B3 = = = - - - - - E4 = = - -",
            "K - H - - - H - K - - H S - H -"),
    B = bar("E2 = = - - - E2 - E2 = - - - - E2 -",
            "- - - - B3 = = = = = - - B3 = - -",
            "G4 = - B4 = = = - - - G4 = - - - -",
            "K - H - - - H - K - - H S - H -"),
    C = bar("C2 = = - - - C2 - C2 = - - - - C2 -",
            "- - - - E3 = = = = = - - E3 = - -",
            "- - - - - - A4 = = = = = E4 = = =",
            "K - H - - - H - K - - H S - H -"),
    D = bar("D2 = = - - - D2 - D2 = - - - - D2 -",
            "- - - - A3 = = = = = - - A3 = - -",
            "- - D4 = = = - - - - - F4 = = - -",
            "- - - - - - - - - - - - - - - -"),
    E = bar("A2 = = - - - A2 - A2 = - - - - A2 -",
            "- - - - C3 = = = = = - - C3 = - -",
            "C4 = - G4 = = = - - - C4 = - - - -",
            "K - H - - - H - K - - H S - H -"),
    F = bar("C2 = = - - - C2 - C2 = - - - - C2 -",
            "- - - - G3 = = = = = - - G3 = - -",
            "- - - - - - E4 = = = = = D4 = = =",
            "K - H - - - H - K - - H S - H -"),
    G = bar("B2 = = - - - B2 - B2 = - - - - B2 -",
            "- - - - D3 = = = = = - - D3 = - -",
            "- - B3 = = = - - - - - F4 = = - -",
            "K - H - - - H - K - - H S - H -"),
    H = bar("E2 = = - - - E2 - E2 = - - - - E2 -",
            "- - - - E3 = = = = = - - E3 = - -",
            "B3 = = = = = - - - - - - - - - -",
            "- - - - - - - - - - - - - - - -"),
  },
}
