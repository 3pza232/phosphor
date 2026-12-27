-- game.lua —— 球球大作战的规则：生长、吞噬、AI 决策、大地图与持续出球；
-- 玩家与电脑都按"**家（owner）**"组织：一家可有多颗细胞（可分裂 / 吐食 / 合并）。
-- 不读键盘、不画东西、不发声音；单位一律"格"与"秒"。

local Game = {}
Game.__index = Game

Game.WORLD_W, Game.WORLD_H = 360, 220

local FOOD_R = 0.5
local FOOD_COUNT = 220
local MAX_AI = 26
local AI_SPAWN_EVERY = 1.1
local START_AI = 14
local EAT_RATIO = 1.15
local START_R = 1.8

-- 分裂 / 吐食 / 合并（手感旋钮，挂到 ~ 调试台）
Game.SPLIT_MIN = 3.4          -- 半径达到它才能分裂
Game.MAX_CELLS = 16           -- 单"家"细胞数上限
Game.MERGE_DELAY = 10         -- 分裂后多久才可合并（秒）
local SPLIT_BOOST = 30        -- 弹射初速（放慢）
local BOOST_TIME = 1.2        -- 滑更久 → 分身飞得**更远**（之后慢慢重新聚拢）
local EJECT_MASS = 1.2        -- 吐出食物质量 = 3×普通食物（隔空喂球够扎实）
local EJECT_COST = 1.2        -- 每次吐食损失（与吐出食物相等，吃回正好抵消）
local EJECT_MIN = 2.4         -- 半径小于它不许吐
local EJECT_INTERVAL = 0.13
local FOOD_GAIN = 0.4         -- 吃掉一份普通食物涨的质量
local FOOD_SPEED = 46
local FOOD_DECAY = 3.0

-- 电脑 AI 的策略参数
local AI_SPLIT_CD = 6.0       -- 分裂冷却（秒）
local AI_SPLIT_REACH = 26     -- 猎物进到这个距离才值得"向前扑"
local AI_SPLIT_PREY = 0.5     -- 猎物半径 < 自己×它 才扑（每半个仍吃得下）
local AI_EJECT_CD = 2.5       -- 弃重逃命的冷却
local AI_EJECT_THREAT = 7     -- 威胁近到这个距离才弃重

-- 刺球：大餐，但要够大才能吃、且吃下强制分裂；数量少、绝不生成在球底下
local SPIKE_COUNT = 8
local SPIKE_MIN = 4.1         -- 半径达到它才吃得下
local SPIKE_R = 3.4           -- 刺球自身：只比"吃得下它的球"小一点（不再是小小一颗）
local SPIKE_GAIN = 2.5        -- 吃一颗涨的质量（远多于普通食物）
local SPIKE_CLEAR = 24        -- 生成时离所有球至少这么远
Game.SPIKE_R = SPIKE_R        -- 暴露给渲染（画成相应大小的大星）

local function hypot(x, y) return math.sqrt(x * x + y * y) end
local function speed_of(r) return 26.0 / (1 + 0.30 * r) end

-- 只夹球心到世界矩形内：身体可探出边界一部分（否则大球够不到边角小球）
local function clamp_center(b, w, h)
  if b.x < 0 then b.x = 0 elseif b.x > w then b.x = w end
  if b.y < 0 then b.y = 0 elseif b.y > h then b.y = h end
end

Game.ROUND = 120
Game.BLOOM_PERIOD = 15
Game.QUOTA = 6

-- 潮汐区逐轮刷新。补充普通食物时保持场上总量下限。
function Game:bloom()
  for i=#self.food,1,-1 do
    if self.food[i].gold then table.remove(self.food,i) end
  end
  local x,y = self:centroid()
  local angle = self.rand()*math.pi*2
  local distance = self.time==0 and 18 or 46
  local cx = math.max(16,math.min(Game.WORLD_W-16,x+distance*math.cos(angle)))
  local cy = math.max(16,math.min(Game.WORLD_H-16,y+distance*math.sin(angle)))
  self.tide = {x=cx, y=cy, left=Game.BLOOM_PERIOD, gold=0}
  for n=1,12 do
    local a = n*2.4
    local r = 3*math.sqrt(n)
    self.food[#self.food+1]={x=cx+math.cos(a)*r,y=cy+math.sin(a)*r,
      vx=0,vy=0,m=.85,gold=true}
  end
end

function Game:ability(dash)
  if self.energy < 50 or (dash and self.dash>0) or (not dash and self.pull>0) then return false end
  if dash then
    local d=hypot(self.dirx,self.diry)
    if d<.01 then return false end
    self.dash, self.dx, self.dy = .4, self.dirx/d, self.diry/d
  else
    self.pull = 2
  end
  self.energy=self.energy-50
  return true
end

function Game.new(rand, endless)
  local self = setmetatable({}, Game)
  self.rand = rand or function() return 0.5 end
  self.time = 0
  self.endless = endless or false
  self.energy, self.dash, self.pull = 100, 0, 0
  self.alive = true
  self.won = false
  self.eaten = 0
  self.best_m = START_R * START_R
  self.blobs = {}
  self.food = {}
  self.spikes = {}
  self.bursts = {}          -- 吃刺球/吐食的"闪烁"特效（给 draw 用）
  self.ai_timer = AI_SPAWN_EVERY
  self.ai_seq = 0
  self.eject_t = 0
  self.dirx, self.diry = 0, 0

  self.blobs[1] = self:new_cell(Game.WORLD_W / 2, Game.WORLD_H / 2, START_R, "player", "p")
  for _ = 1, START_AI do self:spawn_ai() end
  for _ = 1, FOOD_COUNT do self:drop_food() end
  for _ = 1, SPIKE_COUNT do self:spawn_spike() end
  self:bloom()
  return self
end

function Game:new_cell(x, y, r, role, owner)
  return { x = x, y = y, vx = 0, vy = 0, r = r, role = role, owner = owner,
           boost_t = 0, bvx = 0, bvy = 0, merge_t = 0, think = 0,
           atk_cd = 0, ej_cd = 0, tx = x, ty = y }   -- tx/ty 给默认值：分裂出的 AI 细胞也要用
end

function Game:owner_cells(owner)
  local out = {}
  for _, b in ipairs(self.blobs) do if b.owner == owner then out[#out + 1] = b end end
  return out
end

function Game:player_cells() return self:owner_cells("p") end

-- 某家的总质量 / 质心（相机与读数用）
function Game:owner_mass(owner)
  local m = 0
  for _, b in ipairs(self.blobs) do if b.owner == owner then m = m + b.r * b.r end end
  return m
end

function Game:mass() return self:owner_mass("p") end

function Game:centroid()
  local m, cx, cy = 0, 0, 0
  for _, b in ipairs(self.blobs) do
    if b.owner == "p" then m = m + b.r * b.r; cx = cx + b.x * b.r * b.r; cy = cy + b.y * b.r * b.r end
  end
  if m <= 0 then return Game.WORLD_W / 2, Game.WORLD_H / 2 end
  return cx / m, cy / m
end

-- 排行榜：按**家**聚合（玩家所有细胞合成一行），按总质量降序
function Game:leaderboard()
  local by_owner, order = {}, {}
  for _, b in ipairs(self.blobs) do
    local e = by_owner[b.owner]
    if not e then
      e = { owner = b.owner, role = b.role, hue = b.hue, m = 0 }
      by_owner[b.owner] = e; order[#order + 1] = e
    end
    e.m = e.m + b.r * b.r
  end
  table.sort(order, function(x,y) return x.m > y.m or (x.m == y.m and x.owner < y.owner) end)
  return order
end

function Game:drop_food()
  self.food[#self.food + 1] = { x = self.rand(2, Game.WORLD_W - 2),
                                y = self.rand(2, Game.WORLD_H - 2),
                                vx = 0, vy = 0, m = FOOD_GAIN }
end

-- 刺球生成：**绝不落在任何球（含身体范围）底下**——否则"走着走着被迫分裂"没有策略可言
function Game:spawn_spike()
  local bx, by
  for _ = 1, 40 do
    bx, by = self.rand(SPIKE_CLEAR, Game.WORLD_W - SPIKE_CLEAR), self.rand(SPIKE_CLEAR, Game.WORLD_H - SPIKE_CLEAR)
    local ok = true
    for _, b in ipairs(self.blobs) do
      if hypot(bx - b.x, by - b.y) < b.r + SPIKE_CLEAR then ok = false break end
    end
    if ok then
      self.spikes[#self.spikes + 1] = { x = bx, y = by }
      return true
    end
  end
  return false
end

function Game:spawn_ai()
  local px, py = self:centroid()
  local bx, by
  for _ = 1, 20 do
    bx, by = self.rand(6, Game.WORLD_W - 6), self.rand(6, Game.WORLD_H - 6)
    if hypot(bx - px, by - py) > 45 then break end
  end
  self.ai_seq = self.ai_seq + 1
  local c = self:new_cell(bx, by, 0.8 + self.rand() * 0.9, "ai", "a" .. self.ai_seq)
  c.hue = self.ai_seq
  c.tx, c.ty = self.rand(2, Game.WORLD_W - 2), self.rand(2, Game.WORLD_H - 2)
  self.blobs[#self.blobs + 1] = c
end

function Game:steer(dx, dy)
  self.dirx, self.diry = dx, dy
end

-- 把**一颗**细胞一分为二：原球留在原地（不受反方向力），新球朝 (ux,uy) 弹射出去
function Game:split_cell(c, ux, uy)
  c.r = c.r / math.sqrt(2)                  -- 质量对半 → 半径 /√2
  c.merge_t = Game.MERGE_DELAY
  local n = self:new_cell(c.x, c.y, c.r, c.role, c.owner)
  n.hue = c.hue
  n.bvx, n.bvy = ux * SPLIT_BOOST, uy * SPLIT_BOOST
  n.boost_t = BOOST_TIME
  n.merge_t = Game.MERGE_DELAY
  self.blobs[#self.blobs + 1] = n
  return n
end

-- 把 owner 的每颗够大的细胞都一分为二（玩家按 X / 电脑按策略）；min_r 缺省用 SPLIT_MIN
function Game:split_owner(owner, ux, uy, min_r)
  if not self.alive then return 0 end
  local cells = self:owner_cells(owner)
  local room = Game.MAX_CELLS - #cells
  if room <= 0 then return 0 end
  local made = 0
  for _, c in ipairs(cells) do
    if made >= room then break end
    if c.r >= (min_r or Game.SPLIT_MIN) then
      self:split_cell(c, ux, uy)
      made = made + 1
    end
  end
  return made
end

function Game:split()                       -- 玩家 X：朝行进方向
  local dl = hypot(self.dirx, self.diry)
  if dl < 0.01 then return end
  return self:split_owner("p", self.dirx / dl, self.diry / dl) > 0
end

-- 通用：owner 从每颗够大的细胞朝 (ux,uy) 吐一颗食物
function Game:eject_owner(owner, ux, uy)
  local fired = false
  for _, c in ipairs(self:owner_cells(owner)) do
    if c.r >= EJECT_MIN then
      fired = true
      c.r = math.sqrt(math.max(0.01, c.r * c.r - EJECT_COST))
      self.food[#self.food + 1] = {
        x = c.x + ux * (c.r + 1.1), y = c.y + uy * (c.r + 1.1),
        vx = ux * FOOD_SPEED, vy = uy * FOOD_SPEED,
        m = EJECT_MASS, ej = true,          -- 3×普通食物、实心小球样式
      }
    end
  end
  return fired
end

function Game:eject()
  local dl = hypot(self.dirx, self.diry)
  if dl < 0.01 or self.eject_t > 0 then return false end
  if not self:eject_owner("p", self.dirx / dl, self.diry / dl) then return false end
  self.eject_t = EJECT_INTERVAL
  return true
end

-- ── 敌人 AI：局势驱动 ─────────────────────────────────────────
-- 见文件头思路：威胁→逃（贴太紧就弃重提速）；猎物→追（小于一半且在扑程内→向前分裂）；
-- 否则觅食/游荡。每颗细胞各自 think；分裂/吐食各有冷却
function Game:think_ai(b, dt)
  if b.atk_cd > 0 then b.atk_cd = b.atk_cd - dt end
  if b.ej_cd > 0 then b.ej_cd = b.ej_cd - dt end
  b.think = b.think - dt
  if b.think > 0 then return end
  b.think = 0.3

  local flee_x, flee_y, threat, near_threat = 0, 0, 0, 0
  local best_d, prey = math.huge, nil
  for _, o in ipairs(self.blobs) do
    if o.owner ~= b.owner then
      local dx, dy, d = o.x - b.x, o.y - b.y, hypot(o.x - b.x, o.y - b.y)
      if o.r > b.r * EAT_RATIO and d < b.r + o.r + 12 then
        threat = threat + 1 / (d + 0.5)
        flee_x, flee_y = flee_x - dx / (d + 0.1), flee_y - dy / (d + 0.1)
        if d < near_threat or near_threat == 0 then near_threat = d end
      elseif b.r > o.r * EAT_RATIO and d < 22 and d < best_d then
        best_d, prey = d, o
      end
    end
  end

  if threat > 0 then
    -- 逃命方向必须归一化（加权和长度随距离变小，直接当目标点会停在原地）
    local fl = hypot(flee_x, flee_y)
    if fl > 0.001 then
      b.tx, b.ty = b.x + flee_x / fl * 24, b.y + flee_y / fl * 24
    else
      b.tx, b.ty = b.x + 24, b.y
    end
    -- 被贴得很近又还背着不少肉 → 吐食减重提速（小=快）。代价是喂了追兵——最后一招
    if near_threat > 0 and near_threat < AI_EJECT_THREAT and b.ej_cd <= 0 and b.r >= EJECT_MIN then
      local dl = hypot(flee_x, flee_y)
      if dl > 0.001 then
        self:eject_owner(b.owner, -flee_x / dl, -flee_y / dl)  -- 冷却由 ej_cd 控制
      end
      b.ej_cd = AI_EJECT_CD
    end
  elseif prey then
    b.tx, b.ty = prey.x, prey.y
    -- 猎物 < 自己一半、且在扑程内 → 向前分裂扑杀（每半个仍吃得下它）
    if b.atk_cd <= 0 and prey.r < b.r * AI_SPLIT_PREY and best_d < AI_SPLIT_REACH
       and b.r >= Game.SPLIT_MIN then
      local dx, dy = prey.x - b.x, prey.y - b.y
      local dl = hypot(dx, dy)
      if dl > 0.01 then self:split_owner(b.owner, dx / dl, dy / dl) end
      b.atk_cd = AI_SPLIT_CD
    end
  else
    -- 机会主义觅食。大球绕开刺球，追击或逃跑时才愿意冒险穿越。
    local best, target = 20
    for _,f in ipairs(self.food) do
      local d=hypot(f.x-b.x, f.y-b.y)
      local cost=d/(f.gold and 1.7 or 1)
      if cost<best then best,target=cost,f end
    end
    if target then b.tx,b.ty=target.x,target.y
    elseif hypot(b.tx-b.x,b.ty-b.y)<3 then
      b.tx,b.ty=self.rand(2,Game.WORLD_W-2),self.rand(2,Game.WORLD_H-2)
    end
    if b.r>=SPIKE_MIN then
      for _,s in ipairs(self.spikes) do
        if hypot(s.x-b.x,s.y-b.y)<b.r+SPIKE_R+3 then
          b.tx,b.ty=2*b.x-s.x,2*b.y-s.y
          break
        end
      end
    end
  end
end

local function move_cell(b, dx, dy, dt, w, h)
  local sp = speed_of(b.r)
  b.vx, b.vy = dx * sp, dy * sp
  b.x = b.x + b.vx * dt
  b.y = b.y + b.vy * dt
  clamp_center(b, w, h)
end

-- 同一家的两颗细胞：到点前"迅速聚拢成贴但不叠"，到点后取消碰撞、相吸合并
local function resolve_pair(a, b, dt)
  local dx, dy = b.x - a.x, b.y - a.y
  local d = hypot(dx, dy)
  if d < 0.0001 then d = 0.0001 end
  local ux, uy = dx / d, dy / d
  local sum = a.r + b.r
  if a.merge_t <= 0 and b.merge_t <= 0 then
    if d < sum * 0.5 then                                  -- 叠够深 → 合并
      local ma, mb = a.r * a.r, b.r * b.r
      a.x = (a.x * ma + b.x * mb) / (ma + mb)
      a.y = (a.y * ma + b.y * mb) / (ma + mb)
      a.r = math.sqrt(ma + mb)
      return true
    end
    local pull = math.min(6 * dt, d * 0.5)                 -- 取消碰撞、相吸
    a.x = a.x + ux * pull; a.y = a.y + uy * pull
    b.x = b.x - ux * pull; b.y = b.y - uy * pull
  elseif d > sum then
    local pull = math.min(6 * dt, (d - sum) * 0.5)         -- 聚拢到贴住为止（慢慢来）
    a.x = a.x + ux * pull; a.y = a.y + uy * pull
    b.x = b.x - ux * pull; b.y = b.y - uy * pull
  else
    local push = (sum - d) * 0.5                           -- 贴住/重叠 → 推开（贴而不叠）
    a.x = a.x - ux * push; a.y = a.y - uy * push
    b.x = b.x + ux * push; b.y = b.y + uy * push
  end
  return false
end

function Game:update(dt)
  if not self.alive then return {} end
  self.time = self.time + dt
  local events = {}
  local W, H = Game.WORLD_W, Game.WORLD_H

  self.eject_t = math.max(0,self.eject_t-dt)
  self.energy = math.min(100,self.energy+dt*4)
  self.tide.left = self.tide.left-dt
  if self.tide.left<=0 then self:bloom(); events.bloom=true end

  -- 出球 / 补刺球
  self.ai_timer = self.ai_timer - dt
  if self.ai_timer <= 0 and (self.endless or self.time < Game.ROUND-30) then
    self.ai_timer = AI_SPAWN_EVERY
    local ais = 0
    for _, b in ipairs(self.blobs) do if b.role == "ai" then ais = ais + 1 end end
    if ais < MAX_AI then self:spawn_ai() end
  end
  if #self.spikes < SPIKE_COUNT then self:spawn_spike() end

  -- 玩家：所有细胞共用行进方向；弹射衰减；合并计时倒数
  local dl = hypot(self.dirx, self.diry)
  local ux, uy = 0, 0
  if dl > 0 then ux, uy = self.dirx / dl, self.diry / dl end
  for _, b in ipairs(self.blobs) do
    if b.role == "player" then
      if self.dash>0 then
        move_cell(b,self.dx*2.6,self.dy*2.6,dt,W,H)
      elseif dl > 0 then move_cell(b, ux, uy, dt, W, H) else b.vx, b.vy = 0, 0 end
    elseif b.role == "ai" then
      self:think_ai(b, dt)
      local tx, ty = b.tx - b.x, b.ty - b.y
      local d = hypot(tx, ty)
      if d > 0.4 then move_cell(b, tx / d, ty / d, dt, W, H) else b.vx, b.vy = 0, 0 end
    end
    if b.boost_t > 0 then
      b.boost_t = math.max(0, b.boost_t - dt)
      local f = b.boost_t / BOOST_TIME
      b.x = b.x + b.bvx * f * dt
      b.y = b.y + b.bvy * f * dt
      clamp_center(b, W, H)
    end
    if b.merge_t > 0 then b.merge_t = math.max(0, b.merge_t - dt) end
  end

  self.dash=math.max(0,self.dash-dt)
  if self.pull>0 then
    self.pull=math.max(0,self.pull-dt)
    local cells=self:player_cells()
    for _,f in ipairs(self.food) do
      local best,target=14
      for _,c in ipairs(cells) do
        local d=hypot(c.x-f.x,c.y-f.y)
        if d<best then best,target=d,c end
      end
      if target then
        local k=math.min(1,dt*4)
        f.x,f.y=f.x+(target.x-f.x)*k,f.y+(target.y-f.y)*k
      end
    end
  end

  -- 食物与刺球：吐出的会飞、会减速（动态）
  for _, f in ipairs(self.food) do
    if f.vx ~= 0 or f.vy ~= 0 then
      f.x = f.x + f.vx * dt; f.y = f.y + f.vy * dt
      local k = math.exp(-FOOD_DECAY * dt)
      f.vx, f.vy = f.vx * k, f.vy * k
      if math.abs(f.vx) < 0.5 then f.vx = 0 end
      if math.abs(f.vy) < 0.5 then f.vy = 0 end
      -- 食物也被"拦"在世界线内：夹的是**食物自身**的范围（不是球心），别贴在边界线上
      if f.x < FOOD_R then f.x = FOOD_R elseif f.x > W - FOOD_R then f.x = W - FOOD_R end
      if f.y < FOOD_R then f.y = FOOD_R elseif f.y > H - FOOD_R then f.y = H - FOOD_R end
    end
  end

  -- 吃食物
  for i = #self.food, 1, -1 do
    local f = self.food[i]
    for _, b in ipairs(self.blobs) do
      if hypot(f.x - b.x, f.y - b.y) < b.r + FOOD_R then
        b.r = math.sqrt(b.r * b.r + (f.m or FOOD_GAIN))
        table.remove(self.food, i)
        if b.role == "player" then
          self.eaten = self.eaten + 1
          if not f.ej then self.energy=math.min(100,self.energy+(f.gold and 5 or 2)) end
          if f.gold then
            self.tide.gold = self.tide.gold + 1
            if self.tide.gold == Game.QUOTA then
              self.energy = math.min(100, self.energy + 50)
              for _, cell in ipairs(self:player_cells()) do cell.merge_t = 0 end
              events.recharged = true
            end
          end
          events.eat = true
        end
        break
      end
    end
  end
  while #self.food < FOOD_COUNT do self:drop_food() end

  -- 吃刺球：需要够大才吃得下；吃下**强制分裂**并涨很多
  for i = #self.spikes, 1, -1 do
    local s = self.spikes[i]
    for _, b in ipairs(self.blobs) do
      if b.r >= SPIKE_MIN and hypot(s.x - b.x, s.y - b.y) < b.r + SPIKE_R then
        b.r = math.sqrt(b.r * b.r + SPIKE_GAIN)
        table.remove(self.spikes, i)
        -- 强制分裂：朝当前朝向（无方向则朝右）扑开
        local dx, dy = b.vx, b.vy
        local dl = hypot(dx, dy)
        if dl < 0.01 then dx, dy, dl = 1, 0, 1 end
        if #self:owner_cells(b.owner)<Game.MAX_CELLS then self:split_cell(b, dx/dl, dy/dl) end
        self.bursts[#self.bursts + 1] = { x = s.x, y = s.y, t = 0.4 }
        if b.role == "player" then events.spike = true end
        break
      end
    end
  end
  for j = #self.bursts, 1, -1 do
    self.bursts[j].t = self.bursts[j].t - dt
    if self.bursts[j].t <= 0 then table.remove(self.bursts, j) end
  end

  -- 两两结算：同家 = 聚拢/碰撞/合并；异家 = 吞噬
  local removed = {}
  for i = 1, #self.blobs do
    for j = i + 1, #self.blobs do
      if not removed[i] and not removed[j] then
        local a, b = self.blobs[i], self.blobs[j]
        if a.owner == b.owner then
          if resolve_pair(a, b, dt) then removed[j] = true end
        else
          local big, small, si = a, b, j
          if a.r < b.r then big, small, si = b, a, i end
          if big.r > small.r * EAT_RATIO and
             hypot(big.x - small.x, big.y - small.y) < big.r * 0.95 then
            big.r = math.sqrt(big.r * big.r + small.r * small.r)
            removed[si] = true
            if small.role == "player" then
              events.lost = true                       -- 掉了一个分身
            elseif big.role == "player" then
              events.kill = true
              self.eaten = self.eaten + 1
            end
          end
        end
      end
    end
  end
  if next(removed) then
    local kept = {}
    for i, b in ipairs(self.blobs) do if not removed[i] then kept[#kept + 1] = b end end
    self.blobs = kept
  end

  if #self:player_cells() == 0 then
    self.alive = false
    events.player_died = true
  end

  local m = self:mass()
  if m > self.best_m then self.best_m = m end

  local ais = 0
  for _, b in ipairs(self.blobs) do if b.role == "ai" then ais = ais + 1 end end
  if self.alive and not self.endless and (ais==0 or self.time >= Game.ROUND) then
    self.finished = true
    self.alive = false
    self.won = self:leaderboard()[1].owner == "p"
    events.won = self.won
  end

  return events
end

function Game:ranked()
  local list = {}
  for _, b in ipairs(self.blobs) do list[#list + 1] = b end
  table.sort(list, function(x, y) return x.r > y.r end)
  return list
end

function Game:status()
  local cx, cy = self:centroid()
  return {
    energy=self.energy, dash=self.dash, pull=self.pull, tide=self.tide, endless=self.endless,
    alive = self.alive, won = self.won, time = self.time, eaten = self.eaten,
    size = math.sqrt(self:mass()), cells = #self:player_cells(),
    px = cx, py = cy, world_w = Game.WORLD_W, world_h = Game.WORLD_H,
    blobs = #self.blobs, food = #self.food, spikes = #self.spikes,
    -- 分数 = **体格大小的数值**（峰值体型的 ×20 刻度，与顶部"体格"读数同单位）
    score = math.floor(math.sqrt(self.best_m) * 20),
  }
end

return Game
