-- Four voices: rounded bass, plucked inner part, whistle and light brush.
-- Each digit indexes one of the voicings below. One character = 1/16.
local M = {}
local audio = phos.audio
local chords = {
  C = { "C3", "G3", "C4", "E4", "G4", "D5", "C5" },
  F = { "F2", "C3", "A3", "C4", "E4", "G4", "A4" },
  G = { "G2", "D3", "B3", "D4", "G4", "A4", "B4" },
  a = { "A2", "E3", "C4", "E4", "A4", "B4", "C5" },
  d = { "D3", "A3", "C4", "F4", "A4", "E5", "D5" },
  e = { "E3", "B3", "D4", "G4", "B4", "F#5", "E5" },
  m = { "E3", "B3", "D4", "G4", "B4", "A4", "E5" },
  B = { "Bb2", "F3", "D4", "F4", "A4", "C5", "Bb4" },
  D = { "D3", "A3", "D4", "F#4", "A4", "E5", "D5" },
  b = { "B2", "F#3", "D4", "F#4", "B4", "A4", "D5" },
  E = { "E3", "B3", "D4", "G#4", "B4", "A4", "E5" },
  A = { "A2", "E3", "C#4", "E4", "G4", "B4", "A4" },
  f = { "F#2", "C#3", "A3", "C#4", "E4", "F#4", "A4" },
  g = { "G2", "D3", "Bb3", "D4", "F4", "A4", "G4" },
}
-- bass, inner voice, percussion. Second half of a song changes gait.
local grooves = {
  { "1==---2-1=----2-", "--3-4=----3--4--", "K---H-------H---" },
  { "1===----2==-----", "----3=4=----5=--", "----H-------H---" },
  { "1=--2--1=---2---", "---4--3---4=--5-", "K--H----K--H--H-" },
  { "1==-------2=----", "-3=---4---5---4-", "----------------" },
  { "1=-1--2-1=--2-2-", "--4-3--5--4-3---", "K---H--HK-S---H-" },
  { "1=----2=--1--2--", "---3----4---3--4", "K-----H---H-----" },
  { "1===----2---1---", "--4==-3=--4=----", "K---H---S---H---" },
}
local tunes = {
  -- tempo, grooves, two 8-bar progressions, two 4-bar figures
  [0] = {
    100,
    1,
    6,
    "CFdGaFmG",
    "FGmaFdGC",
    "4=-5--7==---6-5- 7===--5---4=---- --4-5==7----6=-- 5====-------3-4-",
    "----5=6-7===--5- 4==---3-4===---- 3=-4--5---7=--6- 5====-----------",
  },
  {
    90,
    6,
    2,
    "CaFdFmGC",
    "dGmaFdGG",
    "--5-4==---3-4--- 5==---7=----5=-- 6===--5-4=----3- 4===------------",
    "7---6-5=----4--- ----3=--4=--5=-- -4--5=----7=--6- 5=====----------",
  },
  {
    104,
    3,
    1,
    "GbeDGeAD",
    "bDeAfeDG",
    "5--4--3=--4--5-- 6==---5---3=---- ---4--5-7=--6-5- 4===------3-----",
    "--3--5--4==---3- 4---5--7=------- 5=-4--3=--4---5- ---6--5====-----",
  },
  {
    79,
    4,
    2,
    "dBgAdgBd",
    "BFCagBdA",
    "4===----5==---7- 6====---5=------ ------4-5===--6- 7===----5=------",
    "----3===4==----- --5=--4---3===-- 4=====------5=== 4===------------",
  },
  {
    112,
    1,
    3,
    "DfGeGbAD",
    "efGbGeAD",
    "3--4--5=--7---6- 5=----4-3=--4--- 5---4--5--6=--7- 5===--4=--------",
    "----7--6--5=--4- 3==---4---5---7- 6=--5=--4--3--4- 5====-----------",
  },
  {
    86,
    2,
    6,
    "aFCGdFaE",
    "dGmaBFdE",
    "----7=--6-5===-- --5=--4-3===---- 3=----5-4=----3- 5===------------",
    "--4-5===----7=-- 5===------4=---- ----3=4=----5=-- --4===----------",
  },
  {
    98,
    7,
    3,
    "eDbGeGAD",
    "bGefGDeA",
    "5===--4-5--7---- --6-5=--4===---- 3=--4--5----4-3- 5===------4-----",
    "----3-4-5=--6--- 7==---6-5=------ --5-4===--3-4=-- 5=====----------",
  },
  {
    121,
    5,
    7,
    "adaEFdBE",
    "dgaEFBaE",
    "5--5--7-6=--5--- 4--3--4-5=------ 3---4--5--4-3--- 4==---3-4==-----",
    "--3-4-5=--7---6- 5--4--5---4---3- 4=--5=--7--6--5- 4===----3---4---",
  },
  {
    108,
    1,
    2,
    "CFGC",
    "adGC",
    "--4-5-7=--6-7--- 7=====----6-7--- 5=--6--7==--5--- 7=======--------",
    "----5===--7=---- 5===----4=------ 4=--5=--6=--7=-- 7=======--------",
  },
  {
    73,
    4,
    4,
    "aFda",
    "Fdma",
    "----5===4=------ 5===----4===---- --5===--4=--3=-- 3=======--------",
    "----4=----5===-- 4=====------3=-- 4===----3===---- 4=======--------",
  },
}

local function append(track, grid, chord)
  for token in grid:gmatch(".") do
    track[#track + 1] = chord[tonumber(token)] or token
  end
end

local function section(song, variant)
  local bass, pluck, lead, brush = {}, {}, {}, {}
  local groove = grooves[song[variant < 3 and 2 or 3]]
  local progression = song[variant == 3 and 5 or 4]
  local melody = {}
  for bar in song[variant % 2 == 1 and 6 or 7]:gmatch("%S+") do
    melody[#melody + 1] = bar
  end
  for i = 1, #progression do
    local chord = chords[progression:sub(i, i)]
    local rest = variant == 2 and i <= 4 or variant == 4 and i > 4
    append(bass, groove[1], chord)
    append(pluck, groove[2], chord)
    append(lead, rest and "----------------" or melody[(i - 1) % 4 + 1], chord)
    append(brush, variant == 4 and "----------------" or groove[3], chord)
  end
  return {
    lead = { wave = "sine", volume = 0.19, attack = 0.012, release = 0.14, steps = table.concat(lead, " ") },
    pluck = {
      wave = "triangle",
      volume = 0.082,
      attack = 0.006,
      release = 0.11,
      steps = table.concat(pluck, " "),
    },
    bass = {
      wave = "triangle",
      volume = 0.145,
      attack = 0.009,
      release = 0.12,
      steps = table.concat(bass, " "),
    },
    perc = { volume = 0.075, steps = table.concat(brush, " ") },
  }
end

local current
local cooldown = {}
function M.update(scene, musicOn)
  for key, left in pairs(cooldown) do
    if left <= 1 then
      cooldown[key] = nil
    else
      cooldown[key] = left - 1
    end
  end
  local nextScene = musicOn and scene or -1
  if nextScene == current then return end
  current = nextScene
  local song = tunes[current]
  if not song then
    audio.stop_music()
    return
  end
  local score =
    { bpm = song[1], wave = "triangle", loop = true, patterns = {}, order = { "A", "B", "C", "D" } }
  for i, name in ipairs(score.order) do
    score.patterns[name] = section(song, i)
  end
  audio.music(score)
end

-- Retrigger interval (updates), priority, then layers: start Hz, end Hz, ms, gain, wave.
local effects = {
  move = { 4, 4, { 409, 490, 48, 0.102 } },
  ok = { 5, 10, { 392, 392, 88, 0.11 }, { 587, 587, 142, 0.09 } },
  back = { 5, 10, { 392, 261, 110, 0.12 } },
  error = { 9, 10, { 185, 132, 128, 0.14, "triangle" } },
  launch = { 5, 12, { 126, 374, 148, 0.15, "triangle" }, { 188, 188, 67, 0.049, "noise" } },
  wall = { 5, 3, { 295, 151, 53, 0.115 } },
  hit = { 4, 10, { 233, 90, 85, 0.21, "triangle" }, { 560, 324, 33, 0.11 } },
  kill = { 5, 15, { 300, 780, 108, 0.115 }, { 196, 146, 132, 0.12, "triangle" } },
  heal = { 8, 14, { 523, 523, 198, 0.105 }, { 784, 784, 292, 0.078 } },
  warp = { 9, 10, { 647, 153, 235, 0.11 }, { 166, 732, 199, 0.08 } },
  hurt = { 9, 20, { 174, 63, 251, 0.196, "triangle" }, { 222, 95, 124, 0.061, "noise" } },
  upgrade = { 9, 16, { 330, 330, 217, 0.10 }, { 494, 494, 335, 0.085 }, { 740, 740, 468, 0.07 } },
  win = { 20, 22, { 262, 262, 360, 0.12 }, { 392, 392, 484, 0.1 }, { 659, 659, 612, 0.083 } },
  lose = { 20, 22, { 220, 110, 463, 0.147 }, { 330, 165, 476, 0.105 } },
  bumper = { 5, 10, { 368, 611, 116, 0.115, "triangle" }, { 732, 911, 72, 0.06 } },
}
function M.fx(name)
  local sound = effects[name]
  if not sound or cooldown[name] then return end
  cooldown[name] = sound[1]
  for i = 3, #sound do
    local layer = sound[i]
    local dur = layer[3] / 1000
    audio.beep(layer[1], dur, {
      wave = layer[5] or "sine",
      sweep = layer[2],
      volume = layer[4],
      priority = sound[2],
      attack = 0.004,
      release = dur * 0.86,
    })
  end
end
return M
