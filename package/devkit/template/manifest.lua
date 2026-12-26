-- 对外身份由生成器填写。删除 sidebar 可关闭侧栏。
return {
  id = "__ID__",
  name = "__NAME__",
  author = "__AUTHOR__",
  version = "0.1.0",
  entry = "main.lua",
  phos_api = 9,
  desc = {
    zh = "左右移动接收器，在信号消失前按确认键。",
    en = "Move the receiver and catch each signal before it fades.",
  },
  sidebar = { w = 18 },
  save = false,
  icon = { "...#...", "..###..", "...#...", ".......", "#.....#", ".##.##.", "...#...", "..###.." },
}
