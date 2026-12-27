local function sfx(id)
  local kind, value = tostring(id):match("^(%a+):(.+)$")
  if kind == "beep" then
    local hz = tonumber(value) or 440
    phos.audio.beep(hz, 0.05, { wave = "square", volume = 0.18 })
  elseif kind == "perc" then
    phos.audio.perc(value)
  else
    phos.audio.beep(660, 0.04, { wave = "square", volume = 0.15 })
  end
end

-- 极缓、极简的深空环境音：低音持续音 + 稀疏的单音，无打击乐。
local function pad(track, steps, volume)
  return { wave = track, volume = volume, release = 2.4, attack = 0.8, steps = steps }
end
local ambient = {
  cold = {
    bpm = 40,
    loop = true,
    wave = "sine",
    patterns = {
      A = {
        lead = pad(
          "sine",
          "D4 = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.34
        ),
        bass = pad(
          "triangle",
          "D2 = = = = = = = = = = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.46
        ),
      },
      B = {
        lead = pad(
          "sine",
          "- - - - - - - - A3 = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.32
        ),
        bass = pad(
          "triangle",
          "A1 = = = = = = = = = = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.44
        ),
      },
      C = {
        lead = pad(
          "sine",
          "- - - - - - - - - - - - - - - - F4 = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.30
        ),
        bass = pad(
          "triangle",
          "D2 = = = = = = = = = = = = = = = = A1 = = = = = = = = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.44
        ),
      },
    },
    order = { "A", "B", "A", "C" },
  },
  deep = {
    bpm = 38,
    loop = true,
    wave = "sine",
    patterns = {
      A = {
        lead = pad(
          "sine",
          "A3 = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.30
        ),
        bass = pad(
          "triangle",
          "A1 = = = = = = = = = = = = = = = = = = = = = = = = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.42
        ),
      },
      B = {
        lead = pad(
          "sine",
          "- - - - - - - - - - - - - - - - E4 = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.28
        ),
        bass = pad(
          "triangle",
          "E1 = = = = = = = = = = = = = = = = A1 = = = = = = = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.42
        ),
      },
    },
    order = { "A", "B", "A" },
  },
  signal = {
    bpm = 42,
    loop = true,
    wave = "sine",
    patterns = {
      A = {
        lead = pad(
          "sine",
          "A4 = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.24
        ),
        bass = pad(
          "triangle",
          "D2 = = = = = = = = = = = = = = = = A1 = = = = = = = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.40
        ),
      },
      B = {
        lead = pad(
          "sine",
          "- - - - - - - - - - - - - - - - F4 = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.26
        ),
        bass = pad(
          "triangle",
          "D2 = = = = = = = = = = = = = = = = D2 = = = = = = = = = = = = = - - - - - - - - - - - - - - - - - - - - - - - - - - -",
          0.40
        ),
      },
    },
    order = { "A", "B", "A", "B" },
  },
}
local function music(id) phos.audio.music(ambient[id] or ambient.cold) end

return { sfx = sfx, music = music }
