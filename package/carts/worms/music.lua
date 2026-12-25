-- 逆风哨 · 每段 16 步。尾段留白后回到主句。
local function bar(low, inner, high, drums)
  return {
    bass = {wave="triangle", volume=.56, attack=.022, release=.16, steps=low},
    pad = {wave="sine", volume=.29, attack=.07, release=.24, steps=inner},
    lead = {wave="triangle", volume=.36, attack=.018, release=.17, steps=high},
    perc = {volume=.23, steps=drums},
  }
end

return {
  bpm = 92, loop = true,
  order = {"A","B","C","D","A","F","G","H","E","F","C","B","E","D","G","H"},
  patterns = {
    A = bar("G2 = = - - - G2 - G2 = - - - - G2 -",
            "- - - - D3 = = = = = - - D3 = - -",
            "- - B4 = = = - - - - - A4 = = - -",
            "K - - - H - - - - - K - H - - -"),
    B = bar("D3 = = - - - D3 - D3 = - - - - D3 -",
            "- - - - A3 = = = = = - - A3 = - -",
            "D4 = - F#4 = = = - - - D4 = - - - -",
            "K - - - H - - - - - K - H - - -"),
    C = bar("E3 = = - - - E3 - E3 = - - - - E3 -",
            "- - - - B3 = = = = = - - B3 = - -",
            "- - - - - - G4 = = = = = B4 = = =",
            "K - - - H - - - - - K - H - - -"),
    D = bar("C3 = = - - - C3 - C3 = - - - - C3 -",
            "- - - - E3 = = = = = - - E3 = - -",
            "- - E4 = = = - - - - - D4 = = - -",
            "- - - - - - - - - - - - - - - -"),
    E = bar("A2 = = - - - A2 - A2 = - - - - A2 -",
            "- - - - E3 = = = = = - - E3 = - -",
            "C4 = - E4 = = = - - - C4 = - - - -",
            "K - - - H - - - - - K - H - - -"),
    F = bar("B2 = = - - - B2 - B2 = - - - - B2 -",
            "- - - - F#3 = = = = = - - F#3 = - -",
            "- - - - - - G4 = = = = = F#4 = = =",
            "K - - - H - - - - - K - H - - -"),
    G = bar("C3 = = - - - C3 - C3 = - - - - C3 -",
            "- - - - G3 = = = = = - - G3 = - -",
            "- - A4 = = = - - - - - E4 = = - -",
            "K - - - H - - - - - K - H - - -"),
    H = bar("D3 = = - - - D3 - D3 = - - - - D3 -",
            "- - - - A3 = = = = = - - A3 = - -",
            "D4 = = = = = - - - - - - - - - -",
            "- - - - - - - - - - - - - - - -"),
  },
}
