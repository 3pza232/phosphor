-- 规则只依赖动作、经过时间和注入的随机源。第一枚信号等待玩家主动接收。
local Game = { lanes = 7, goal = 5, lives = 3, interval = 3 }

function Game.new()
  local mid = (Game.lanes + 1) // 2
  return {
    mode = "ready",
    pos = mid,
    target = mid + 1,
    score = 0,
    lives = Game.lives,
    time = Game.interval,
  }
end

function Game.step(g, dt, move, receive, random)
  if g.mode == "won" or g.mode == "lost" then
    return
  end
  g.pos = math.max(1, math.min(Game.lanes, g.pos + move))
  if g.mode == "ready" and not receive then
    return
  end

  g.mode = "play"
  g.time = math.max(0, g.time - dt)
  if not receive and g.time > 0 then
    return
  end
  local hit = receive and g.pos == g.target and g.time > 0
  if hit then
    g.score = g.score + 1
  else
    g.lives = g.lives - 1
  end

  if g.score == Game.goal then
    g.mode = "won"
  elseif g.lives == 0 then
    g.mode = "lost"
  else
    -- 从其他轨道等概率选一个，避免连续按确认键原地得分。
    g.target = (g.pos - 1 + random(1, Game.lanes - 1)) % Game.lanes + 1
    g.time = Game.interval
  end
  return hit and "hit" or "miss"
end

return Game
