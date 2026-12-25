-- 浮游：切分低音与两拍一答的水滴声。
local patterns = {}
local function phrase(id,low,answer,melody,beat)
  patterns[id] = {
    bass={wave="triangle",volume=.48,release=.09,
      steps=low.." = - "..low.." - - "..answer.." = - - "..low.." = - "..answer.." - -"},
    lead={wave="sine",volume=.45,attack=.008,release=.11,steps=melody},
    perc={volume=.24,steps=beat},
  }
end
local ripple = "K - - H - - H - - - K - H - - -"
local crest = "K - H - S - - H - K - H S - H -"
phrase("A","D3","A3","- - A4 = - D5 - - - - E5 = - - C5 -",ripple)
phrase("B","C3","G3","G4 = - - - - D5 - - E5 - G5 = - - -",ripple)
phrase("C","G2","B2","- - B4 - D5 = = - - A4 = - G4 = - -",crest)
phrase("D","F2","C3","C5 = = - A4 - - G4 - - - - - - - -",ripple)
phrase("E","A2","E3","- E5 - - C5 - - A4 = - - - B4 = - -",crest)
phrase("F","G2","D3","D5 - - B4 - - G4 - - - A4 = = = - -",crest)
phrase("G","E3","G3","- - - G4 - - - B4 - - - D5 - - E5 -",ripple)
phrase("H","A2","E3","C5 = - - B4 = - - A4 = = = - - - -",ripple)
return {bpm=104,loop=true,patterns=patterns,
  order={"A","B","C","D","A","B","G","H","E","F","C","D","E","F","G","H"}}
