local Map = require("map")
local Enemies = require("enemies")
local Towers = require("towers")
local Waves = require("waves")

local Snapshot = {}

-- 版本 2。顶层字段具名；浮点一律存"毫单位整数"（q3 写出 / u3 读回），否则 JSON 的 17 位有效数字会把"每个值 4096 字节"的额度吃光（api-reference phos.save）。
-- 实体/波次用位置数组 + 末尾默认值截断：常见的"无护盾 / 无燃烧 / 无锁定"只占一行短数字。
-- 地图 2565 格放不进数组（纯数字就 >5KB）：map.runs 是 (游程, 值) 对的扁平整数数组，按
-- count*8+value 打包（值 0..5 → count = floor(code/8)、value = code%8）。
--
local SNAP_VERSION = 2

-- 定点：×1000 取整 / 逆变换
local function q3(x) return math.floor((x or 0) * 1000 + 0.5) end
local function u3(m) return (m or 0) / 1000 end

-- 存档的整数读回是 JSON 双精度：传给 phos.* / sol 接口且要求 integer 的字段，
-- 必须先显式转回整数（严格类型检查会拒收 4.0 这类"整值浮点"，如 screen.blend / sys.seed）。
local function i(v, default)
  v = v or default or 0
  return math.tointeger(v) or math.floor(v)
end

local E_INDEX, T_INDEX, P_INDEX = {}, {}, {}
for i, k in ipairs(Enemies.ORDER) do
  E_INDEX[k] = i
end
for i, k in ipairs(Towers.ORDER) do
  T_INDEX[k] = i
end
for i, k in ipairs(Towers.PRIORITIES) do
  P_INDEX[k] = i
end

-- 格值（0..5）→ 游程数组，元素 = 游程*8 + 值
local function encode_runs(cells, n)
  local runs, i = {}, 0
  while i < n do
    local v = cells[i] or 0
    local j = i + 1
    while j < n and cells[j] == v do
      j = j + 1
    end
    runs[#runs + 1] = (j - i) * 8 + v
    i = j
  end
  return runs
end

-- 游程数组 → 格数组（要求游程恰好填满 w*h）
local function decode_runs(runs, n)
  local cells, idx = {}, 0
  for _, code in ipairs(runs or {}) do
    if type(code) ~= "number" or code % 1 ~= 0 or code < 8 or code % 8 > 5 then return nil end
    local count = math.floor(code / 8)
    local v = code % 8
    for _ = 1, count do
      if idx >= n then return nil end
      cells[idx] = v
      idx = idx + 1
    end
  end
  return idx == n and cells or nil
end

-- 行 = 定长数组去掉末尾默认值（缺 = 默认）：默认值表只列非 0 的列
local function row(values, defaults)
  local n = #values
  while n > 0 and values[n] == (defaults[n] or 0) do
    n = n - 1
  end
  local out = {}
  for i = 1, n do
    out[i] = values[i]
  end
  return out
end

-- 塔行：类型下标,x,y,级,cd,击杀,优先级下标,投入,hp,max_hp,受击计时,锁定数,[敌人下标,热量]…
local TOWER_DEFAULTS = { [4] = 1, [7] = 1 }
-- 敌人行：类型下标,x,y,hp,max_hp,速度,赏金,护盾,护盾cd,减速剩余,减速系数,燃烧dps,燃烧剩余,
--         波号,mode,reason,重定向计时,标记,目标塔下标
local ENEMY_DEFAULTS = { [11] = 1000 } -- 减速系数 1.0 = 没被减速

-- 当前状态 → v2 表（phos.save.write 直接收表）
function Snapshot.capture(self)
  local tidx, eidx = {}, {}
  for i, t in ipairs(self.towers) do
    tidx[t] = i
  end
  for i, e in ipairs(self.enemies) do
    eidx[e] = i
  end

  local towers = {}
  for _, t in ipairs(self.towers) do
    local values = {
      T_INDEX[t.type] or 0,
      q3(t.x),
      q3(t.y),
      t.level,
      q3(t.cd),
      t.kills or 0,
      P_INDEX[t.priority] or 1,
      t.spent or 0,
      q3(t.hp),
      q3(t.max_hp),
      q3(t.hit_t),
    }
    local locked = t.locked or {}
    values[#values + 1] = #locked
    for _, L in ipairs(locked) do
      values[#values + 1] = eidx[L.e] or 0
      values[#values + 1] = q3(L.heat)
    end
    towers[#towers + 1] = row(values, TOWER_DEFAULTS)
  end

  local enemies = {}
  for _, e in ipairs(self.enemies) do
    local values = {
      E_INDEX[e.type] or 0,
      q3(e.x),
      q3(e.y),
      q3(e.hp),
      q3(e.max_hp),
      q3(e.speed),
      e.bounty or 0,
      q3(e.shield),
      q3(e.shield_cd),
      q3(e.slow_t),
      q3(e.slow_factor == nil and 1 or e.slow_factor),
      q3(e.burn_dps),
      q3(e.burn_t),
      e.wave or 0,
      (e.mode == "tower") and 1 or 0,
      (e.reason == "block" and 1) or (e.reason == "reactor" and 2) or 0,
      q3(e.retarget_t),
      (e.dead and 1 or 0) + (e.leaked and 2 or 0),
      tidx[e.target] or 0,
    }
    enemies[#enemies + 1] = row(values, ENEMY_DEFAULTS)
  end

  local schedules = {}
  for _, s in ipairs(self.schedules) do
    local factors = s.factors or {}
    local values = { s.wave, q3(factors.hp), q3(factors.speed), q3(factors.reward), #s.groups }
    for _, gr in ipairs(s.groups) do
      values[#values + 1] = E_INDEX[gr.type] or 0
      values[#values + 1] = gr.count
      values[#values + 1] = q3(gr.interval)
      values[#values + 1] = gr.gate or 0
      values[#values + 1] = gr.spawned
      values[#values + 1] = q3(gr.timer)
    end
    schedules[#schedules + 1] = values
  end

  local strikes = {}
  for _, s in ipairs(self.strikes) do
    strikes[#strikes + 1] = { q3(s.x), q3(s.y), q3(s.t) }
  end

  local gates = {}
  for _, ga in ipairs(self.map.gates) do
    gates[#gates + 1] = { x = ga.x, y = ga.y }
  end

  return {
    v = SNAP_VERSION,
    -- 对局头（数字/布尔/字符串按原类型存，读回同类型）
    diff = self.diff,
    map_style = self.map_style,
    endless = self.endless and true or false,
    core_max = self.core_max,
    core_hp = self.core_hp,
    credits = self.credits,
    peak_credits = self.peak_credits,
    phase = self.phase,
    wave = self.wave,
    wave_total = self.wave_total,
    build_timer = q3(self.build_timer),
    next_in = q3(self.next_in),
    airstrike_cd = q3(self.airstrike_cd),
    boost = q3(self.boost),
    bx = self.bx,
    by = self.by,
    heal_count = self.heal_count,
    towers_lost = self.towers_lost,
    build_index = self.build_index,
    cx = self.cx,
    cy = self.cy,
    banner = q3(self.banner),
    rng_seed = self.rng_seed or 0,
    -- 地图（核心/刷怪口是对象与数组；格是打包游程）
    map = {
      core = { x = self.map.core.x, y = self.map.core.y },
      version = self.map.version,
      gates = gates,
      runs = encode_runs(self.map.cells, self.MW * self.MH),
    },
    schedules = schedules,
    towers = towers,
    enemies = enemies,
    strikes = strikes,
  }
end

-- 游戏层传入实例原型，恢复时不经过地图生成器。
function Snapshot.restore(data, Game)
  if type(data) ~= "table" or type(data.map) ~= "table" then return nil end
  if data.v ~= SNAP_VERSION then return nil end
  if type(data.map.runs) ~= "table" then return nil end

  local self = setmetatable({}, Game)
  self.diff = data.diff or "NORMAL"
  self.map_style = data.map_style or "RANDOM"
  self.endless = (data.endless == true or data.endless == 1 or data.endless == "1")
  self.core_max = i(data.core_max)
  self.core_hp = i(data.core_hp)
  self.credits = i(data.credits)
  self.peak_credits = i(data.peak_credits)
  self.phase = data.phase or "build"
  self.wave = i(data.wave)
  self.wave_total = i(data.wave_total, Waves.TOTAL)
  self.build_timer = u3(data.build_timer)
  self.next_in = u3(data.next_in)
  self.airstrike_cd = u3(data.airstrike_cd)
  self.boost, self.bx, self.by = u3(data.boost), i(data.bx), i(data.by)
  self.heal_count = i(data.heal_count)
  self.towers_lost = i(data.towers_lost)
  self.build_index = i(data.build_index, 1)
  self.cx = i(data.cx, 1)
  self.cy = i(data.cy, 1)
  self.banner = u3(data.banner)
  local rng_seed = i(data.rng_seed)
  self.rng_seed = rng_seed

  local _, _, w, h = phos.screen.playfield() -- MW/MH 现取（同硬件恒定）
  self.MW, self.MH = w, h

  local map_data = data.map
  local core = map_data.core or {}
  local gates = {}
  for _, ga in ipairs(map_data.gates or {}) do
    gates[#gates + 1] = { x = i(ga.x), y = i(ga.y) }
  end
  local cells = decode_runs(map_data.runs, w * h)
  if not cells then return nil end
  self.map = Map.from_snapshot(
    w,
    h,
    self.map_style,
    { x = i(core.x), y = i(core.y) },
    gates,
    cells,
    i(map_data.version)
  )

  self.schedules = {}
  for _, r in ipairs(data.schedules or {}) do
    local s =
      { wave = i(r[1]), groups = {}, factors = { hp = u3(r[2]), speed = u3(r[3]), reward = u3(r[4]) } }
    local ng = i(r[5])
    if ng < 0 or ng * 6 + 5 > #r then return nil end
    local k = 6
    for _ = 1, ng do
      local gate = i(r[k + 3])
      if gate < 0 or gate > #gates then return nil end
      s.groups[#s.groups + 1] = {
        type = Enemies.ORDER[i(r[k])] or "grunt",
        count = i(r[k + 1]),
        interval = u3(r[k + 2]),
        gate = gate ~= 0 and gate or nil,
        spawned = i(r[k + 4]),
        timer = u3(r[k + 5]),
      }
      k = k + 6
    end
    self.schedules[#self.schedules + 1] = s
  end

  self.towers = {}
  local locked_refs = {}
  for _, r in ipairs(data.towers or {}) do
    self.towers[#self.towers + 1] = {
      type = Towers.ORDER[i(r[1])] or "GUN",
      x = i(u3(r[2])),
      y = i(u3(r[3])), -- 格坐标：整数（phos.screen / ui 只收整数）
      level = i(r[4], 1),
      cd = u3(r[5]),
      kills = i(r[6]),
      priority = Towers.PRIORITIES[i(r[7], 1)] or "FIRST",
      spent = i(r[8]),
      hp = u3(r[9]),
      max_hp = u3(r[10]),
      hit_t = u3(r[11]),
    }
    local refs = {}
    local count = i(r[12])
    if count < 0 or count > #r // 2 then return nil end
    for k = 1, count do
      refs[#refs + 1] = { idx = i(r[12 + 2 * k - 1]), heat = u3(r[12 + 2 * k]) }
    end
    locked_refs[#self.towers] = refs
  end

  self.enemies = {}
  for _, r in ipairs(data.enemies or {}) do
    local kind = Enemies.ORDER[i(r[1])] or "grunt"
    -- 先按基础值造，再逐字段覆盖成存档值（Enemies.new 不碰随机，安全）
    local e = Enemies.new(kind, u3(r[2]), u3(r[3]), { hp = 1, speed = 1, reward = 1 })
    e.hp = u3(r[4])
    e.max_hp = u3(r[5])
    e.speed = u3(r[6])
    e.bounty = i(r[7])
    -- 缺省 = 0（被截掉的默认值），不是"没存"：别让 Enemies.new 给护盾型的预置值顶掉
    e.shield = u3(r[8])
    e.shield_cd = u3(r[9])
    e.slow_t = u3(r[10])
    e.slow_factor = r[11] and u3(r[11]) or 1
    e.burn_dps = u3(r[12])
    e.burn_t = u3(r[13])
    e.wave = i(r[14])
    e.mode = (i(r[15]) == 1) and "tower" or "core"
    local rc = i(r[16])
    e.reason = (rc == 1) and "block" or (rc == 2 and "reactor" or nil)
    e.retarget_t = u3(r[17])
    local flags = i(r[18])
    e.dead = (flags % 2 == 1)
    e.leaked = (flags >= 2)
    e.target = self.towers[i(r[19])] or nil
    self.enemies[#self.enemies + 1] = e
  end

  -- 地狱塔锁定：敌人建好后再把下标解析回对象（非法下标直接丢弃）
  for it, t in ipairs(self.towers) do
    local locked = {}
    for _, ref in ipairs(locked_refs[it] or {}) do
      local e = self.enemies[ref.idx]
      if e then locked[#locked + 1] = { e = e, heat = ref.heat } end
    end
    t.locked = locked
  end

  self.strikes = {}
  for _, r in ipairs(data.strikes or {}) do
    self.strikes[#self.strikes + 1] = { x = i(u3(r[1])), y = i(u3(r[2])), t = u3(r[3]) }
  end

  self.fx = {}
  self.ev = {}
  self:compute_power()
  phos.sys.seed(rng_seed) -- 续局后随机可复现（非精确续流，见上）
  return self
end

return Snapshot
