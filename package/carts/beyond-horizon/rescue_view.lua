local Rescue = require("rescue")
local function T(zh,en) return phos.lang.pick({zh=zh,en=en}) end

local function draw(s)
  local S,C = phos.screen,phos.color
  local bg,plate = C.rgb(7,13,18), C.rgb(18,34,40)
  local ink,dim = C.rgb(209,222,206),C.rgb(127,159,154)
  local amber,teal = C.rgb(240,181,96), C.rgb(101,209,183)
  local name,action,report,pulse = Rescue.view(s)
  local function put(x,y,text,c,b) S.print(x,y,text,c or ink,b or bg) end
  local function center(x,y,text,c,b) put(x-phos.text.width(text)//2,y,text,c,b) end
  local function band(x,y,w,h,c) S.fill(x,y,w,h," ",c,c) end
  local key = phos.input.key_name
  S.clear(ink,bg)
  put(3,1,T("长望站   /   回港窗口","LONGVIEW   /   RETURN WINDOW"),teal)
  put(44,1,string.format("T-%02d:00    O2 %02d    PWR %02d",18-s.turn,math.max(0,s.oxygen),s.power),
    s.oxygen<=4 and C.red or amber)
  band(3,3,73,1,plate)
  for i=1,18 do
    local c = i<=s.turn and dim or i%5==0 and amber or teal
    put(4+(i-1)*4,3,i%5==0 and " /! " or i<=s.turn and " .. " or " -- ",c,plate)
  end
  -- 站内线路。当前位置反白，空心端子表示尚未完成。
  for i=1,6 do
    local x,y=10+16*((i-1)%3),10+9*((i-1)//3)
    if i<=3 then
      for j=3,6 do put(x,y+j,"|",dim) end
    end
    if i%3~=0 then put(x+7,y,"---",dim) end
    local active=i==s.room
    local b=active and amber or plate
    band(x-6,y-2,13,5,b)
    center(x,y,name(i),active and bg or ink,b)
    local done=({s.grid,s.log,s.radio,s.med,s.pods,false})[i]
    center(x,y+1,done and "[+]" or active and "-@-" or "[ ]",active and bg or dim,b)
  end
  put(53,7,T("撤离清单","EVAC MANIFEST"),amber)
  local function check(y,yes,label)
    put(53,y,(yes and "[+] " or "[ ] ")..label,yes and teal or ink)
  end
  check(10,s.grid,T("接通反应堆","Power grid"))
  check(12,s.radio,T("天线呼叫  -2","Call pilot -2"))
  check(14,s.pods,T("转运十二人 -3","12 children -3"))
  check(16,s.log,T("中控录音  -1","Audio log -1"))
  check(18,s.ending~="" and s.ending~="lost",T("船坞撤离  -2","Undock -2"))
  put(53,21,T("救人与录音可选","Pods & log optional"),dim)
  put(3,24,key("a").."  "..action,amber)
  if s.room==4 and not s.med then put(26,24,key("x")..T("  拆电池 +2（放弃补氧）","  Cells +2 instead"),amber) end
  put(53,24,key("c")..T("  屏蔽 ","  SHIELD ")..(s.shield and "ON" or "OFF"),teal)
  band(3,26,73,1,plate)
  put(3,28,s.ending=="" and T("值班记录","DUTY LOG") or T("回港记录","AFTERWORD"),teal)
  local x,y=3,30
  for _,cp in utf8.codes(report) do
    local ch=utf8.char(cp)
    local w=phos.text.width(ch)
    if x+w>76 then x,y=3,y+2 end
    put(x,y,ch)
    x=x+w
  end
  if pulse and s.ending=="" then put(3,35,pulse,amber) end
  put(3,38,T("每步 / 作业耗 1 氧。每五步辐射 -2 氧，开屏蔽改耗 1 电。",
    "Move/job: 1 air. Every fifth turn: -2 air, or -1 power if shielded."),dim)
  put(3,40,T("医务舱可补氧，反应堆可手摇发电。氧气或时间归零即失联。",
    "Get air at infirmary. Crank at reactor. Zero air or time ends the run."),dim)
  put(3,43,s.ending~="" and key("a")..T("  返回标题","  Title") or
    T("方向键 移动   ","Arrows Move    ")..key("b")..T(" 保存返回   "," Save & exit    ")..
    key("h")..T(" 重开"," Restart"),teal)
  if not s.panel then return end
  band(6,6,68,19,bg)
  band(7,7,66,17,plate)
  if s.panel=="tune" then
    center(40,9,T("天线阵   /   让五个指示灯全部亮起","ANTENNA   /   LIGHT ALL FIVE LAMPS"),amber,plate)
    for i=1,5 do
      local on=s.mask & (1 << (i-1)) ~= 0
      local cx=16+8*i
      band(cx-2,13,5,3,on and teal or bg)
      center(cx,14,on and "+" or "-",on and bg or dim,on and teal or bg)
      if i==s.cursor then center(cx,17,"^^^",amber,plate) end
    end
    center(40,19,T("开关将同时反转自身与相邻灯。调试不耗氧。",
      "Each switch flips itself and its neighbors. No air cost."),ink,plate)
    center(40,21,"< >   "..key("a")..T(" 切换   "," Flip   ")..key("b")..T(" 返回"," Back"),teal,plate)
  else
    center(40,12,s.panel=="launch" and T("确认离港？未转运的人将留在站内。","Launch? Anyone left behind will die.")
      or T("放弃本轮救援并重开？","Discard this rescue and restart?"),amber,plate)
    center(40,17,key("a")..T(" 确认   "," Confirm   ")..key("b")..T(" 取消"," Cancel"),ink,plate)
  end
end

return draw
