local A, S = phos.audio, {}
function S.play(e, id)
  local function tone(wave, from, to, dur, volume)
    A.beep(from, dur, { wave = wave, sweep = to, volume = volume, release = dur * 0.7, attack = 0.012 })
  end
  if e.wake or e.lost then
    tone("saw", e.wake and 59 or 110, e.wake and 123 or 32, 1.2, 0.17)
    tone("noise", 90, 35, 0.9, 0.12)
  end
  if e.step then tone("sine", 78, 30, 0.17, 0.22) end
  if e.rush or e.claw then tone("noise", 340, 46, 0.28, 0.12) end
  if e.hit then tone("triangle", 150, 38, 0.25, 0.26) end
  if e.blast or e.beam or e.finish then A.duck(0.54, 0.32) end
  if e.crash or e.blast then
    tone("noise", 134, 27, 0.44, 0.14)
    tone("sine", 96, 28, 0.38, 0.21)
  end
  if e.beam then
    local hz = ({
      quake = 70,
      rhino = 126,
      arc = 1340,
      flux = 440,
      gale = 210,
      flare = 88,
      frost = 1680,
      spine = 870,
      blade = 315,
      prism = 740,
    })[id]
    tone(id == "gale" and "noise" or "triangle", hz, hz * 0.26, 0.55, 0.19)
    tone(id == "arc" and "square" or "sine", hz * 0.4, hz * 1.8, 0.28, 0.085)
  end
  if e.fire then tone("noise", 620, 96, 0.12, 0.07) end
  if e.menu then tone("sine", 420, 650, 0.075, 0.08) end
  if e.deny then tone("triangle", 160, 94, 0.18, 0.13) end
  if e.upgrade then tone("triangle", 392, 784, 0.27, 0.15) end
  if e.siren then tone("saw", 150, 440, 0.75, 0.085) end
  if e.intercept then tone("sine", 460, 1300, 0.3, 0.18) end
  if e.alert then tone("triangle", 510, 830, 0.33, 0.18) end
  if e.hurt then tone("square", 133, 42, 0.3, 0.13) end
  if e.open then tone("triangle", 180, 730, 0.72, 0.15) end
  if e.finish then
    tone("sine", 147, 147, 1.3, 0.18)
    tone("triangle", 220, 220, 1.1, 0.1)
    tone("sine", 370, 370, 1.5, 0.12)
  end
end

-- 第一个声部维持低音脉冲。战斗时加入切分鼓点，后半段换成上行旋律。
function S.music(stage, siege)
  local fast = stage ~= nil
  local function bar(root, fifth, top, fill)
    local bass = fast
        and table.concat(
          { root, "- -", root, fifth, "- -", root, "-", root, "- -", fifth, "-", root, "-" },
          " "
        )
      or root .. " = = = = = - - " .. fifth .. " = = = - - - -"
    return {
      bass = { wave = "triangle", volume = 0.18, steps = bass },
      pad = { wave = "sine", volume = 0.095, release = 0.43, steps = top },
      perc = {
        volume = fast and 0.18 or 0.07,
        steps = not fast and "K - - - - - - - - - - - H - - -"
          or fill and "K - H K S - - H K K H - S H S -"
          or "K - H - S - K - - H K - S - H -",
      },
    }
  end
  local order = { "a", "b", "a", "c", "d", "b", "d", "c" }
  if siege or (stage and stage % 3 == 0) then
    order = { "e", "f", "e", "c", "d", "e", "f", "c" }
  elseif stage and stage % 3 == 2 then
    order = { "d", "b", "f", "d", "b", "a", "f", "c" }
  end
  A.music({
    bpm = fast and 111 + stage * 4 or 74,
    wave = "triangle",
    loop = true,
    order = order,
    patterns = {
      e = bar("D2", "A2", "D3 - - A3 D4 - - - F4 - E4 - D4 = C4 -", true),
      f = bar("Eb2", "Bb2", "- Bb3 - - Eb4 = - Bb3 - - G4 - F4 Eb4 - -"),
      a = bar("D2", "A2", "- - A3 = = - D4 - - - - E4 F4 = = -"),
      b = bar("Bb1", "F2", "C4 = = - - D4 - - F3 = - - A3 - - -"),
      c = bar("A1", "E2", "- E4 - - D4 = C4 - - - A3 - C4 = - -", true),
      d = bar("G2", "D3", "G3 - D4 - - A4 = - - F4 = - E4 - D4 -"),
    },
  })
end
return S
