-- 回港窗口。每次移动或完成作业才推进一格，阅读和接线不计时。
local R = {}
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
  intro={"林岚，我是引航员纪川。长望站还有十八分钟就会坠入黑洞。去左边接电，再到右边呼叫我。",
    "Lin, pilot Ji here. Eighteen minutes until Longview falls. Go left for power, then right to call me."},
  power={"电网恢复。撤离名单上有十二个孩子，冷冻泵却还在耗电。你记得亲手把他们送上了船。",
    "Grid back. Twelve children are listed as evacuated. Why are their cryopumps still running?"},
  radio={"纪川：我那趟运走的是观测样本。站长说孩子已经走了。去休眠舱查查，我把货舱腾出来。",
    "Ji: I flew samples out. The chief said the kids were gone. Check cryo. I'll clear my hold."},
  pods={"十二次心跳。最小的那个醒了一秒，隔着玻璃哈了口气。转运轨道已把整排舱送到船坞。",
    "Twelve pulses. One little face fogs the glass. The transfer rail takes all twelve pods to the dock."},
  log={"录音里站长说：样本优先。把孩子的腕带绑在货箱上。签收人那一栏，是你的名字。",
    "Chief on tape: Samples first. Strap their ID bands to the crates. Your signature is on the receipt."},
  air={"你拆下急救呼吸器。瓶身贴着小鲸鱼，背面写着：借了要还。氧气增加八分钟。",
    "You fit a spare tank. A whale sticker reads: Bring it back. Eight more minutes of air."},
  cell={"呼吸器拆成了两块电池。剩下的氧气就是你回家的全部时间。",
    "Two cells salvaged. The air left in your suit is all you have now."},
  charge={"手摇发电一分钟。耳机里传来纪川的呼吸声，他还在等。",
    "One minute on the crank. You can still hear Ji breathing on the line."},
  move={"舱门在身后合拢。每五分钟一次的辐射潮会多耗两格氧，开屏蔽可改耗一格电。",
    "Hatch sealed. Every fifth minute a flare costs two extra air. Shield trades one power for that air."},
  storm={"辐射潮烧穿了过滤器，额外损失两格氧。","A flare scorches your filter. Two extra air lost."},
  blocked={"屏蔽层挡住辐射潮，消耗一格电。","Shield caught the flare. One power spent."},
  wait={"没有可用的作业，或条件不足。检查右侧任务。","No job available here. Check the objectives."},
  alone={"纪川没有说话。进港登记时，你报了十三个人的名字，最后才把数字改成一。",
    "Ji says nothing. At customs you give thirteen names before correcting the count to one."},
  proof={"录音传遍了港口。站长被带走时，你还在等十二份永远不会送达的下船记录。",
    "The recording gets the chief arrested. You wait for twelve arrival slips that never come."},
  family={"十二只小手在舷窗上画鲸鱼。港口认定这是一次设备事故。站长在岸上为你鼓掌。",
    "Twelve hands draw whales on the glass. Port calls it equipment failure. The chief applauds you."},
  truth={"听证会上，你交出录音，也承认自己没有开箱检查。十二个孩子坐在第一排。有人把氧气瓶还给了你。",
    "You play the tape and admit signing unchecked crates. Twelve children sit in the front row. A small hand returns the whale tank."},
  lost={"最后一声呼叫绕黑洞走了很远。纪川收到它时，港口早已拆掉了那条转运轨道。",
    "Your last call takes the long way around the black hole. By the time Ji hears it the rail is gone."},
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

local deadline = 18
R.interval = 5
local energy = {power=6, charge=1, cell=2, log=-1, radio=-2, pods=-3, dock=-2}

function R.clock(s)
  local left = math.max(0, deadline - s.turn)
  local next_wave = R.interval - s.turn % R.interval
  return left, next_wave <= left and next_wave or nil
end

-- 作业先结算，再扣呼吸和辐射。预览与实际推进共用同一次序。
function R.preview(s, id)
  local power = s.power + (energy[id] or 0)
  if power < 0 then return nil, -power end
  if id == "dock" then return s.oxygen, power end
  local air = s.oxygen + (id == "air" and 8 or 0) - 1
  if (s.turn + 1) % R.interval == 0 then
    if s.shield and power > 0 then return air, power - 1, "blocked" end
    return air - 2, power, "storm"
  end
  return air, power
end

local function spend(s, report)
  s.oxygen, s.power, s.pulse = R.preview(s, report)
  s.report, s.turn = report, s.turn + 1
  if s.turn >= deadline or s.oxygen <= 0 then s.ending = "lost" end
  if s.ending ~= "" then s.report = s.ending end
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
  if not id or not R.preview(s, id) then tone(130,70); s.report="wait"; return end
  if id == "radio" then s.panel="tune"; return end
  if id == "dock" then s.panel="launch"; return end
  if id == "power" then s.grid=true
  elseif id == "air" or id == "cell" then s.med=true
  elseif id ~= "charge" then s[id]=true end
  spend(s,id)
end

-- 三个相邻触点一起翻转，边缘不回绕。五灯全亮即锁定。
local masks = {3,7,14,28,24}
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
        s.mask=s.mask ~ masks[s.cursor]
        tone(230+s.cursor*75,460)
        if s.mask==31 then
          s.radio, s.panel=true,nil
          spend(s,"radio")
        end
      end
    elseif key("a") then
      local launch = s.panel=="launch"
      s.panel=nil
      if launch then
        s.oxygen, s.power = R.preview(s, "dock")
        s.ending=s.pods and (s.log and "truth" or "family") or (s.log and "proof" or "alone")
        s.report=s.ending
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
  local dest = s.room
  if key("left") and s.room%3~=1 then dest=dest-1
  elseif key("right") and s.room%3~=0 then dest=dest+1
  elseif key("up") and s.room>3 then dest=dest-3
  elseif key("down") and s.room<=3 then dest=dest+3 end
  if dest~=s.room then s.room=dest; spend(s,"move") end
end

function R.view(s)
  local id, action=job(s)
  return name, action, say(s.report), s.pulse and say(s.pulse), id
end

return R
