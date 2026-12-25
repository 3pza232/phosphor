return {
  bpm = 106,
  wave = "triangle",
  loop = true,
  order = { "A", "B", "A", "C" },
  patterns = {
    A = {
      bass = { volume = 0.14, steps = "E2 = - E2 - B2 D3 - E2 = - - G2 = B2 -" },
      reed = {
        wave = "sine",
        volume = 0.13,
        release = 0.35,
        steps = "- - B4 = G4 - - D5 = = E5 - - B4 = -",
      },
    },
    B = {
      bass = { volume = 0.14, steps = "C3 - - C3 E3 - G2 - A2 = E3 - - G2 A2 -" },
      reed = {
        wave = "sine",
        volume = 0.13,
        release = 0.35,
        steps = "E5 = - B4 - A4 = = - C5 B4 - G4 = - -",
      },
    },
    C = {
      bass = { volume = 0.14, steps = "D3 = A2 - D3 - - F#2 B2 = - B2 - - A2 -" },
      reed = {
        wave = "sine",
        volume = 0.13,
        release = 0.35,
        steps = "- A4 D5 = = - F#5 - E5 - B4 = - - F#4 =",
      },
    },
  },
}
