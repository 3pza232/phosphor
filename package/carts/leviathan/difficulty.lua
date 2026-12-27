local D = { names = { { "轻松", "Easy" }, { "标准", "Normal" }, { "困难", "Hard" } } }
-- 同一份部署参数同时驱动选关预览、实际生成与目标计数。
function D.plan(stage, d)
  local n = stage - 1
  local count = 6 + n * 3 + (d - 1) * (3 + n)
  local waves = d == 1 and 0 or d == 2 and 1 or 2
  local squad = 5 + stage
  local strength = ({ 0.68, 1, 1.15 + n * 0.075 })[d]
  return {
    count = count,
    waves = waves,
    squad = squad,
    total = count + waves * squad,
    quota = math.ceil(count * ({ 0.43, 0.55, 0.68 })[d]),
    armor = (1 + n * 0.085) * strength,
    attack = (1 + n * 0.035) * strength,
    volley = ({ 1.3, 1, 0.89 })[d] - 0.025 * n,
    interval = ({ 5, 4, 3.3 })[d] - 0.26 * n,
    tower = ({ 0.74, 1, 1.08 + 0.06 * n })[d],
  }
end
return D
