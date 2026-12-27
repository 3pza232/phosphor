local ARENA = { x = 0, y = 1, w = 59, h = 39 }
local MOVE_INTERVAL = 0.09

local Game = {}
Game.__index = Game

function Game.new()
  local self = setmetatable({}, Game)
  self:reset()
  -- 每次移动的间隔（秒）。**不放进 reset**：这样 `~` 面板调好的速度在死亡重开后仍在
  self.move_interval = MOVE_INTERVAL
  return self
end

function Game:reset()
  local cx, cy = ARENA.w // 2, ARENA.h // 2
  self.body = { { cx, cy }, { cx - 1, cy }, { cx - 2, cy } }
  self.dx, self.dy = 1, 0
  self.turns = {}
  self.won, self.chain, self.window = false, 1, 0
  self.acc, self.score, self.alive = 0, 0, true
  self:place_food()
end

function Game:length()
  return #self.body
end

-- 两次连续拐弯按入队方向校验，防止同一移动间隔内第二次输入吞掉第一次。
function Game:turn(dx, dy)
  local last = self.turns[#self.turns]
  local x, y = self.dx, self.dy
  if last then x, y = last[1], last[2] end
  if #self.turns < 2 and dx*x + dy*y == 0 then
    self.turns[#self.turns + 1] = {dx, dy}
  end
end

-- 在所有空格中等概率选择一个，即使只剩最后一格也能有界完成。
function Game:place_food()
  local free = ARENA.w * ARENA.h - #self.body
  if free == 0 then
    self.won, self.alive = true, false
    return
  end
  local occupied = {}
  for _, seg in ipairs(self.body) do occupied[seg[2]*ARENA.w + seg[1]] = true end
  local target = phos.sys.random(1, free)
  for i = 0, ARENA.w * ARENA.h - 1 do
    if not occupied[i] then
      target = target - 1
      if target == 0 then
        self.food = {i % ARENA.w, i // ARENA.w}
        return
      end
    end
  end
end

function Game:step()
  local turn = table.remove(self.turns, 1)
  if turn then self.dx, self.dy = turn[1], turn[2] end
  local x, y = self.body[1][1] + self.dx, self.body[1][2] + self.dy
  local eat = x == self.food[1] and y == self.food[2]
  if x < 0 or y < 0 or x >= ARENA.w or y >= ARENA.h then return "died" end
  -- 未进食时尾巴会同时腾出。
  for i = 1, #self.body - (eat and 0 or 1) do
    if self.body[i][1] == x and self.body[i][2] == y then return "died" end
  end
  table.insert(self.body, 1, {x, y})
  if not eat then
    table.remove(self.body)
    self.window = math.max(0, self.window - 1)
    if self.window == 0 then self.chain = 1 end
    return
  end
  self.chain = self.window > 0 and math.min(5, self.chain + 1) or 1
  self.score = self.score + 10 * self.chain
  self:place_food()
  if self.won then return "won" end
  -- 最短路径外额外留出数步容错，连锁越长余量越小。
  self.window = math.abs(self.food[1]-x) + math.abs(self.food[2]-y) + 12 - self.chain*2
  return "eaten"
end

function Game:update(dt)
  local events = {}
  self.acc = self.acc + dt
  while self.alive and self.acc >= self.move_interval do
    self.acc = self.acc - self.move_interval
    local event = self:step()
    if event then events[event] = true end
    if event == "died" then self.alive = false end
  end
  return events
end

Game.ARENA = ARENA
return Game
