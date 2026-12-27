-- 回港窗口。每次移动或完成作业才推进一格，阅读和接线不计时。
local R = {}
local Flight = require("flight")
local KEY = "rescue_v1"
local function T(zh, en) return phos.lang.pick({zh=zh, en=en}) end
local names = {
  {"反应堆","REACTOR"}, {"中控室","CONTROL"}, {"天线阵","ANTENNA"},
  {"医务舱","INFIRMARY"}, {"休眠舱","CRYO"}, {"船坞","DOCK"},
}
local function name(i) return T(names[i][1], names[i][2]) end
local function fresh()
  return {room=2, turn=0, oxygen=12, power=1, mask=0, cursor=3,
    report="intro", ending="", shield=false}
end

local reports = {
  intro={"林岚，听得见吗？我是纪川。十八分钟后我得离站。先去左边合闸，再到右边的天线阵联系我。",
    "Lin, Ji here. I leave in eighteen minutes. Go left for power, then call me from the antenna on the right."},
  power={"冷冻泵还在转。你查了撤离表，十二个孩子的名字后面都打了勾。",
    "Grid back. Twelve children are listed as evacuated. Why are their cryopumps still running?"},
  radio={"纪川：我那趟运走的是观测样本。站长说孩子已经走了。去休眠舱查查，我把货舱腾出来。",
    "Ji: I flew samples out. The chief said the kids were gone. Check cryo. I'll clear my hold."},
  pods={"十二个孩子都在舱里，心率正常。你按下转运键，整排休眠舱沿轨道滑进船坞。",
    "Twelve pulses. One little face fogs the glass. The transfer rail takes all twelve pods to the dock."},
  log={"录音里，站长让人把孩子的腕带绑在样本箱上。那批箱子是你签收的。",
    "Chief on tape: Samples first. Strap their ID bands to the crates. Your signature is on the receipt."},
  air={"你接上备用氧气瓶。瓶身贴着一张鲸鱼贴纸，正好挡住了压力表。",
    "You fit a spare tank. A whale sticker covers the gauge."},
  cell={"你取出了两块电池。呼吸器不能再用来补氧了。",
    "Two cells salvaged. The air left in your suit is all you have now."},
  charge={"你摇了一分钟手柄，电量表涨了一格。",
    "One minute of cranking adds one unit of power."},
  lift={"磁轨穿梭机冲过失压区，省下两分钟。驱动电容消耗一格电。",
    "The shuttle skips two minutes of walking through vacuum. Its capacitor drains one power."},
  move={"舱门在身后合拢。每五分钟一次的辐射潮会多耗两格氧，开屏蔽可改耗一格电。",
    "Hatch sealed. Every fifth minute a flare costs two extra air. Shield trades one power for that air."},
  storm={"辐射潮烧穿了过滤器，额外损失两格氧。","A flare scorches your filter. Two extra air lost."},
  blocked={"屏蔽层挡住辐射潮，消耗一格电。","Shield caught the flare. One power spent."},
  wait={"没有可用的作业，或条件不足。检查右侧任务。","No job available here. Check the objectives."},
  alone={"到港时，接孩子的车已经停在码头。纪川下了船，去跟司机解释。",
    "A bus waits for the children at the dock. Ji goes to talk to the driver."},
  proof={"调查组收下了录音。撤离表上，十二个孩子的状态从“已登船”改成了“失踪”。",
    "Investigators take the tape. All twelve children are now listed as missing."},
  family={"孩子们都到了医院。港口的事故报告只提到冷冻泵故障。你没有录音能证明是谁下的令。",
    "The children reach the hospital. The port blames a faulty pump. You have no recording to prove otherwise."},
  truth={"十二个孩子都平安到港。听证会上，你放完录音，解释了自己当时为什么没开箱检查。",
    "All twelve reach port. At the hearing you play the tape and explain why you signed without checking the crates."},
  lost={"纪川又呼叫了两次。直到飞船离站，频道里也没有人回答。",
    "Ji calls twice more before departure. Nobody answers."},
}
local function say(id) local r=reports[id]; return T(r[1], r[2]) end
local function tone(hz, endhz)
  phos.audio.beep(hz, .17, {wave="triangle", volume=.18, sweep=endhz, release=.13})
end

function R.load()
  local s = phos.save.read(KEY)
  if type(s) ~= "table" or type(s.room) ~= "number" or not names[s.room]
      or not reports[s.report] or type(s.ending) ~= "string" then return end
  for _,k in ipairs({"turn","oxygen","power","mask","cursor"}) do
    if type(s[k]) ~= "number" or s[k]%1 ~= 0 then return end
  end
  if s.cursor < 1 or s.cursor > 5 or s.mask < 0 or s.mask > 31 or s.power < 0 then return end
  return s
end

function R.save(s)
  if not phos.save.write(KEY, s) then
    phos.ui.toast(T("自动保存失败","Autosave failed"))
  end
end

function R.begin()
  local s = R.load()
  if not s or s.ending ~= "" then s=fresh(); R.save(s) end
  phos.audio.music(require("music"))
  return s
end

local function spend(s, report)
  Flight.spend(s, report)
  tone(s.pulse and 240 or 440, s.pulse and 70 or 310)
  R.save(s)
end

local function job(s)
  if s.room == 1 then
    if s.grid then return "charge", T("手摇发电 +1","Crank +1") end
    return "power", T("闭合电闸 +6","Grid +6")
  elseif s.room == 2 and s.radio and not s.log then
    return "log", T("复制录音 -1电","Copy log -1")
  elseif s.room == 3 and not s.radio and s.grid then
    return "radio", T("校准天线 -2电","Tune -2")
  elseif s.room == 4 and not s.med then
    return "air", T("补氧 +8","Oxygen +8")
  elseif s.room == 5 and s.radio and not s.pods then
    return "pods", T("转运孩子 -3电","Pods -3")
  elseif s.room == 6 and s.radio then
    return "dock", T("撤离 -2电","Launch -2")
  end
  return nil, T("暂无作业","No job")
end

local function execute(s, id)
  if not id or not Flight.preview(s, id) then tone(130,70); s.report="wait"; return end
  if id == "radio" then s.panel="tune"; return end
  if id == "dock" then s.panel="launch"; return end
  if id == "power" then s.grid=true
  elseif id == "air" or id == "cell" then s.med=true
  elseif id ~= "charge" then s[id]=true end
  spend(s,id)
end

function R.update(s)
  local key = phos.input.pressed
  if s.ending ~= "" then return key("a") or key("b") end
  if key("b") then
    if s.panel then s.panel=nil; return end
    R.save(s)
    return true
  end
  if s.panel then
    if s.panel=="tune" then
      if key("left") then s.cursor=(s.cursor+3)%5+1 end
      if key("right") then s.cursor=s.cursor%5+1 end
      if key("a") then
        local solved = Flight.flip(s)
        tone(230+s.cursor*75,460)
        if solved then
          s.radio, s.panel=true,nil
          spend(s,"radio")
        end
      end
    elseif key("a") then
      local launch = s.panel=="launch"
      s.panel=nil
      if launch then
        Flight.launch(s)
        tone(330,660)
        R.save(s)
      else
        local next_run=fresh()
        for k in pairs(s) do s[k]=nil end
        for k,v in pairs(next_run) do s[k]=v end
        R.save(s)
      end
    end
    return
  end
  if key("h") then s.panel="restart"; return end
  if key("c") then s.shield=not s.shield; tone(275,s.shield and 520 or 144); return end
  if key("a") then execute(s,job(s)); return end
  if key("x") and s.room==4 and not s.med then execute(s,"cell"); return end
  local lift = Flight.lift(s)
  if key("z") and lift then
    if not Flight.preview(s, "lift") then tone(130,70); s.report="wait"; return end
    s.room = lift
    spend(s, "lift")
    return
  end
  for _,dir in ipairs({"left","right","up","down"}) do
    local dest = key(dir) and Flight.destination(s.room, dir)
    if dest then s.room=dest; spend(s,"move"); return end
  end
end

function R.view(s)
  local id, action=job(s)
  return name, action, say(s.report), s.pulse and say(s.pulse), id
end

return R
