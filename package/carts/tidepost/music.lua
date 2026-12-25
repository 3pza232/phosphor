return {
  bpm=78, wave="triangle", loop=true, order={"A","B"},
  patterns={
    A={
      swell={wave="sine",volume=.15,attack=.35,release=.8,steps="D3 = = = = = = = A#2 = = = = = = ="},
      bell={volume=.09,release=.52,steps="- - A4 = - E5 - - - D5 = - - F4 - -"},
    },
    B={
      swell={wave="sine",volume=.15,attack=.35,release=.8,steps="F3 = = = = = = = C3 = = = = = = ="},
      bell={volume=.09,release=.52,steps="- C5 - - G4 = - - E4 - - G4 - - D4 ="},
    },
  },
}
