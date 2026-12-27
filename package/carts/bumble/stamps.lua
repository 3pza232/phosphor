-- A stamp is earned in one clear, independent of the three difficulty records.
local L = require("gardens")
local S = {}
local labels = {
  "先碰两次边框再撞虫一次",
  "全程轻杆",
  "单杆连击至少四次",
  "全程不掉体力",
  "同一杆先碰花再撞虫",
  "同一杆先破木再撞虫",
  "同一杆先传送再撞虫",
  "同一杆先吃蜜再撞虫",
  "不用技能且达到目标杆数",
  "用技能并在该杆连击三次",
}
local tasks = {
  1,
  2,
  9,
  4,
  8,
  5,
  2,
  1,
  5,
  3,
  4,
  1,
  2,
  9,
  4,
  5,
  8,
  1,
  3,
  10,
  6,
  4,
  8,
  9,
  6,
  2,
  1,
  6,
  3,
  10,
  3,
  5,
  6,
  1,
  9,
  6,
  4,
  3,
  2,
  10,
  7,
  1,
  7,
  9,
  2,
  4,
  7,
  6,
  3,
  10,
  5,
  4,
  6,
  9,
  1,
  7,
  2,
  3,
  10,
  4,
}
function S.label(n) return labels[tasks[n]] end
function S.progress(b, s)
  if b.route then return end
  local id = tasks[b.n]
  if id == 2 or id == 4 or id == 9 then
    if id == 2 and b.power ~= 1 or id == 4 and s.hurt or id == 9 and (s.skill > 0 or b.turn > L[b.n].par) then
      b.missed = true
    end
    b.stamp = not b.missed
  elseif
    id == 1 and s.bank
    or id == 3 and s.hit >= 4
    or id == 5 and s.flora
    or id == 6 and s.timber
    or id == 7 and s.portal
    or id == 8 and s.nectar
    or id == 10 and s.skill > 0 and s.hit >= 3
  then
    b.stamp = true
  end
end
return S
