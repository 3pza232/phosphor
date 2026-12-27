local Flight = require("flight")
local instruments = require("instruments")
local Rescue = require("rescue")
local function T(zh,en) return phos.lang.pick({zh=zh,en=en}) end

local icons = {
  clock = {60, 66, 145, 145, 157, 129, 66, 60},
  air   = {24, 60, 66, 90, 90, 66, 66, 60},
  power = {14, 28, 56, 126, 28, 56, 48, 32},
  wave  = {66, 231, 231, 24, 24, 0, 24, 60},
}

local function draw(s, time)
  local S,C = phos.screen,phos.color
  local bg,plate = C.background,C.surface
  local ink,dim = C.text,C.muted
  local amber,teal = C.warning,C.accent
  local name,action,report,pulse,id = Rescue.view(s)
  local function put(x,y,text,c,b) S.print(x,y,text,c or ink,b or bg) end
  local function center(x,y,text,c,b) put(x-phos.text.width(text)//2,y,text,c,b) end
  local function band(x,y,w,h,c) S.fill(x,y,w,h," ",c,c) end
  local key = phos.input.key_name
  S.clear(ink,bg)
  local left, wave = Flight.clock(s)
  local air, _, hit = Flight.preview(s, "move")
  local danger = C.danger
  local function gauge(x, icon, label, value, count, color, ticks)
    band(x,1,18,5,plate)
    for row,bits in ipairs(icons[icon]) do
      for col=0,7 do
        if bits & (128 >> col) ~= 0 then S.plot(2*x+1+col,2+row,color) end
      end
    end
    put(x+6,2,label,ink,plate)
    put(x+6,4,value,color,plate)
    -- 一格代表一个单位，超出刻度仍保留精确读数。
    local scale = ticks or 18
    for j=1,scale do
      local lit = j <= count
      local start = (j-1)*18//scale
      local width = math.max(1,j*18//scale-start-1)
      put(x+start,6,string.rep(lit and "=" or ".",width),lit and color or dim)
    end
  end
  gauge(2,"clock",T("回港时限","TIME LEFT"),string.format("%02d:00",left),left,
        left <= 3 and danger or teal)
  gauge(21,"air",T("剩余氧气","OXYGEN"),string.format("%02d  O2",math.max(0,s.oxygen)),
        s.oxygen,air <= 0 and danger or s.oxygen <= 4 and amber or teal)
  gauge(40,"power",T("可用电力","POWER"),string.format("%02d  PWR",s.power),
        s.power,s.power == 0 and danger or amber)
  local warning = wave == 1 and hit == "storm"
  gauge(59,"wave",T("辐射潮","SOLAR FLARE"),
        not wave and T("已结束","CLEAR") or wave == 1 and T("下一步！","NEXT MOVE!")
        or string.format(T("%d 步后","IN %d STEPS"),wave),wave or 0,
        warning and danger or wave == 1 and amber or teal,Flight.interval)
  -- 站内线路。当前位置反白，空心端子表示尚未完成。
  for i=1,6 do
    local x,y=10+16*((i-1)%3),10+9*((i-1)//3)
    local active=i==s.room
    local b=active and amber or plate
    band(x-6,y-2,13,5,b)
    center(x,y,name(i),active and bg or ink,b)
    local done=({s.grid,s.log,s.radio,s.med,s.pods,false})[i]
    center(x,y+1,done and "[+]" or active and "-@-" or "[ ]",active and bg or dim,b)
  end
  put(53,8,T("撤离清单 / 耗电","EVAC  /  PWR"),amber)
  local function check(y,yes,label)
    put(53,y,(yes and "[+] " or "[ ] ")..label,yes and teal or ink)
  end
  check(10,s.grid,T("接通反应堆","Power grid"))
  check(12,s.radio,T("天线呼叫  -2","Call pilot -2"))
  check(14,s.pods,T("转运十二人 -3","12 children -3"))
  check(16,s.log,T("中控录音  -1","Audio log -1"))
  check(18,s.ending~="" and s.ending~="lost",T("船坞撤离  -2","Undock -2"))
  put(53,21,T("救人与录音可选","Pods & log optional"),dim)
  local function cap(k) return "["..key(k).."] " end
  local function forecast(x, title, job)
    local oxygen, watts, pulse = Flight.preview(s,job)
    if not oxygen then
      put(x,26,title..string.format(T(" 缺 %d 电"," NEED %d PWR"),watts),danger,plate)
      return
    end
    local lost = job ~= "dock" and (left <= 1 or oxygen <= 0)
    local delta = ""
    if oxygen ~= s.oxygen then delta = string.format(T(" 氧%+d"," O2%+d"),oxygen-s.oxygen) end
    if watts ~= s.power then delta = delta..string.format(T(" 电%+d"," PWR%+d"),watts-s.power) end
    local alert = lost and T(" 失联"," LOST") or pulse=="storm" and T(" 辐射"," HIT") or ""
    put(x,26,phos.text.fit(title,23-phos.text.width(delta..alert))..delta..alert,alert~="" and danger or ink,plate)
  end
  if s.ending=="" then
    put(3,24,id and cap("a")..action or action,id and amber or dim)
    if s.room==4 and not s.med then put(27,24,cap("x")..T("拆电池 +2","Cells +2"),amber) end
    local shield = not s.shield and T("关闭","OFF") or s.power==0 and T("无电","NO PWR") or T("开启","ON")
    put(53,24,cap("c")..T("屏蔽 ","SHIELD ")..shield,warning and danger or teal)
    band(3,26,74,1,plate)
    forecast(4,T("移动","MOVE"),"move")
    if id then forecast(28,key("a")..T(" 合计"," NET"),id) end
    if s.room==4 and not s.med then forecast(53,key("x")..T(" 合计"," NET"),"cell")
    elseif wave==1 then
      put(53,26,warning and T("辐射额外耗氧 2","FLARE: -2 O2") or T("屏蔽需留 1 电","RESERVE 1 PWR"),
          warning and danger or amber,plate)
    end
  end
  put(3,28,T("长望站 / ","LONGVIEW / ")..(s.ending=="" and T("值班记录","DUTY LOG") or T("回港记录","AFTERWORD")),teal)
  local x,y=3,30
  for _,cp in utf8.codes(report) do
    local ch=utf8.char(cp)
    local w=phos.text.width(ch)
    if x+w>76 then x,y=3,y+2 end
    put(x,y,ch)
    x=x+w
  end
  if pulse and s.ending=="" then put(3,35,pulse,amber) end
  if s.ending=="" and Flight.lift(s) then
    local target = name(Flight.lift(s))
    put(3,36,cap("z")..T("磁轨直达 ","Shuttle to ")..target,teal)
    local oxygen, power = Flight.preview(s, "lift")
    local cost = oxygen and string.format(T("氧%+d  电%+d","O2%+d  PWR%+d"),oxygen-s.oxygen,power-s.power)
      or T("缺电","NO POWER")
    put(44,36,cost,oxygen and oxygen>0 and left>1 and amber or danger)
  end
  put(3,38,T("移动或作业耗 1 氧。每五步辐射扣 2 氧，作业后留 1 电可开盾抵挡。",
    "Move/job: -1 O2. Every 5th turn: -2 O2. Shield needs 1 PWR after job."),dim)
  put(3,40,T("医务舱可补氧，反应堆可手摇发电。氧气或时间归零即失联。",
    "Get air at infirmary. Crank at reactor. Zero air or time ends the run."),dim)
  put(3,43,s.ending~="" and key("a")..T("  返回标题","  Title") or
    T("方向键 移动   ","Arrows Move    ")..key("b")..T(" 保存返回   "," Save & exit    ")..
    key("h")..T(" 重开"," Restart"),teal)
  instruments.draw(s,time,warning)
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
    center(40,19,T("开关反转自身与相邻灯。接通时才扣氧和电。",
      "Flip adjacent lamps too. Costs apply on completion."),ink,plate)
    center(40,21,"< >   "..key("a")..T(" 切换   "," Flip   ")..key("b")..T(" 返回"," Back"),teal,plate)
  else
    center(40,12,s.panel=="launch" and T("确认离港？未转运的人将留在站内。","Launch? Anyone left behind will die.")
      or T("放弃本轮救援并重开？","Discard this rescue and restart?"),amber,plate)
    center(40,17,key("a")..T(" 确认   "," Confirm   ")..key("b")..T(" 取消"," Cancel"),ink,plate)
  end
end

return draw
