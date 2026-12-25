-- 从仓库根执行 lua tests/carts/life_step.lua，对照逐邻居计数验证环面边界。
local Board = dofile("package/carts/life/board.lua")
math.randomseed(42)
for _, size in ipairs({{1, 1}, {2, 5}, {7, 3}, {56, 38}}) do
  local w, h = size[1], size[2]
  local board = Board.new(w, h)
  for i = 1, w * h do board.cells[i] = math.random() < 0.4 end
  for generation = 1, 30 do
    local expected, population = {}, 0
    for y = 0, h - 1 do
      for x = 0, w - 1 do
        local n = 0
        for dy = -1, 1 do
          for dx = -1, 1 do
            if (dx ~= 0 or dy ~= 0) and board:get(x + dx, y + dy) then n = n + 1 end
          end
        end
        local alive = n == 3 or (n == 2 and board:get(x, y))
        expected[y * w + x + 1] = alive
        if alive then population = population + 1 end
      end
    end
    assert(board:step() == population and board.generation == generation)
    for i, alive in ipairs(expected) do assert(board.cells[i] == alive) end
  end
end
print("life: 120 generations matched")
