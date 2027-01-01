-- 只读对局快照，浮窗不修改玩法或读输入。
local Hud = require("hud")
local M = {}

-- 在区域里画一个框（边框 + 嵌在上边的标题）：边线斜角用 + 补齐。
-- 一律用**区域局部坐标**，越界由区域自己夹住；边框只写字形、不动背景，
-- 于是它压在本区域刚铺好的底板上——与"先整块铺底、再画边框"的先后同义
local function box(r, title, tone)
	local w, h = r.w, r.h
	for i = 1, w do
		r:put(i - 1, 0, "-", tone)
		r:put(i - 1, h - 1, "-", tone)
	end
	for j = 1, h do
		r:put(0, j - 1, "|", tone)
		r:put(w - 1, j - 1, "|", tone)
	end
	r:put(0, 0, "+", tone)
	r:put(w - 1, 0, "+", tone)
	r:put(0, h - 1, "+", tone)
	r:put(w - 1, h - 1, "+", tone)
	-- 标题压在边框上：**不写底色**（保留框线那格的底），与窗体保持一致——
	-- 窗体铺了底板就沿用底板，窗体透明就跟着透明，不再单印一块异色方块
	if title then
		r:print(2, 0, " " .. title .. " ", tone)
	end
end

-- M 地图总览：整幅地形剖面 + 双方位置 + 空中弹药 + 风向。
-- 侧栏放不下这些（8v8 时光血量就占十几行），所以挪进浮窗；
-- 它**不暂停**：弹药还在飞的时候也能看一眼全局，不用牺牲一个回合
function M.map(C, t, view)
	local VIEW_CW, VIEW_CH = view.w, view.h
	local terrain, worms, turn = view.terrain, view.worms, view.turn
	local projectiles, supply = view.projectiles, view.supply
	local mw = math.min(VIEW_CW - 8, 58)
	local mh = math.min(VIEW_CH - 14, 18)
	local x = math.floor((VIEW_CW - mw) / 2)
	local y = 4 -- 往下方放一些：上边留给状态行与瞄准读数
	-- 浮窗自己占一块区域、压在 overlay 层：坐标变成区域局部的，
	-- 越界由区域夹住；整块铺底用 clear（恒写底色 = 不透）
	local r = phos.ui.region(x, y, mw, mh + 3, { layer = "overlay" })
	r:clear(C.white, phos.color.background)
	box(r, t.map_title, C.white)

	-- 地形剖面：每列向下取一次表面高度，往下画实心；水面单独一色
	local sx, sy = terrain.W / (mw - 2), terrain.H / mh
	local tops = {}
	for i = 0, mw - 3 do
		local wx = math.floor((i + 0.5) * sx) + 1
		tops[i] = 0
		for yy = 1, terrain.WATER_Y - 1 do
			if terrain:solid(wx, yy) then
				tops[i] = yy
				break
			end
		end
	end
	for j = 0, mh - 1 do
		local wy = math.floor((j + 0.5) * sy) + 1
		for i = 0, mw - 3 do
			local solid = (tops[i] > 0 and wy >= tops[i])
			if solid then
				r:put(1 + i, 1 + j, "#", phos.color.green)
			elseif wy >= terrain.WATER_Y then
				r:put(1 + i, 1 + j, "~", phos.color.blue)
			end
		end
	end

	-- 虫子：正在操作的那只画成 O（其余 @），一眼知道该看谁
	for _, w in ipairs(worms.list) do
		if w.alive then
			local i = math.max(0, math.min(mw - 3, math.floor(w.x / sx)))
			local j = math.max(0, math.min(mh - 1, math.floor(w.y / sy)))
			local col = view.team_color(C, w.team, true)
			r:put(1 + i, 1 + j, (w == view.current) and "O" or "@", col, phos.color.background)
		end
	end

	-- 空中弹药也要看得见：地图若只画"人站在哪"，就说不清"炮弹正往哪飞"——
	-- 而 M 之所以不暂停，正是为了在弹药飞行途中也能看一眼全局
	for _, p in ipairs(projectiles) do
		local i = math.max(0, math.min(mw - 3, math.floor(p.x / sx)))
		local j = math.max(0, math.min(mh - 1, math.floor(p.y / sy)))
		r:put(1 + i, 1 + j, "*", C.white, phos.color.background)
	end

	-- 空投箱：地图上标成 P。它是走位决策的一部分——"箱在哪、在不在我这边"
	-- 光看世界是看不出来的（箱子可能在屏幕外）
	if supply and supply.crate then
		local c = supply.crate
		local i = math.max(0, math.min(mw - 3, math.floor(c.x / sx)))
		local j = math.max(0, math.min(mh - 1, math.floor(c.y / sy)))
		r:put(1 + i, 1 + j, "P", C.green, phos.color.background)
	end

	r:print(2, mh + 1,
	        string.format(t.map_info, turn.round, Hud.wind_text(turn.wind),
	                      t.side[turn.team] or t.side[1], #projectiles),
	        C.white)
end

-- 键位浮板：按 K 弹出来，居中在本卡带的可玩区里（不压到侧栏）
function M.help(C, t)
	local px, py, pw, ph_ = phos.screen.playfield()
	local w, h = math.min(52, pw - 2), 22
	local x = px + math.floor((pw - w) / 2)
	local y = py + math.floor((ph_ - h) / 2)
	-- 浮窗要**整块不透明**，连边框那一圈也要：只填内框的话，边框上压着地形/天空，
	-- 浮窗就成了"半透明"的（与 M 地图浮窗不一致，也读不清）。所以先 clear 整块铺底，
	-- 再往上画边框与文字——与 M.map 同一套做法（同样落在 overlay 层）
	local r = phos.ui.region(x, y, w, h, { layer = "overlay" })
	r:clear(C.white, phos.color.background)
	box(r, t.help_title, C.white)
	r:print(2, 1, t.help_head, C.yellow)
	-- 键名列按**显示宽度**补齐："空格"（4 列）与 "SPACE"（5 列）都对齐到同一列
	local KEY_W = 10
	for i, line in ipairs(t.help) do
		r:print(2, 2 + i, phos.text.pad(line[1]=="C" and phos.input.key_name("c") or line[1], KEY_W), C.white)
		r:print(3 + KEY_W, 2 + i, phos.text.fit(line[2], w - KEY_W - 5), C.gray)
	end
end

M.box = box
return M
