-- A pixel interface on its own layer. Cache scenery and redraw only the live waveform.
local C, rgb = phos.color, phos.color.rgb
local ui, art, root, gain, filter, band, readout, meter, caption, frequency
local connected, dialog = false, false
local mint, lilac = rgb(110,235,209), rgb(192,175,255)
local frost, dim = rgb(240,243,255), rgb(157,171,201)
local ink, panel, edge = rgb(13,18,35), rgb(24,32,55), rgb(54,65,94)
local function L(zh,en) return phos.lang.pick{zh=zh,en=en} end

local function landscape()
  local dst=phos.gfx.canvas(326,155)
  for y=0,154 do
    dst:rect(0,y,326,1,C.mix(rgb(39,35,89),rgb(229,139,158),y/148))
  end
  for i=1,86 do
    dst:plot(i*73%326,i*i*47%95,frost,0.28+(i%6)*0.11)
  end
  local sun=rgb(255,221,174)
  dst:glow(217,68,73,rgb(255,155,128),0.42)
  dst:disc(217,68,34,sun)
  for y=72,102,4 do dst:rect(183,y,68,1,rgb(223,129,154),0.65) end
  for i=0,2 do
    local color=({rgb(102,73,135),rgb(61,55,106),rgb(30,34,68)})[i+1]
    for x=0,325 do
      local y=math.floor(99+i*18+math.sin(x/32+i*3)*14+math.sin(x/9+i)*5+math.sin(x/3)*2)
      dst:rect(x,y,1,155-y,color)
    end
  end
  local near=rgb(17,25,48)
  for x=0,325 do
    local y=math.floor(139+math.sin(x/44+3)*12)
    dst:rect(x,y,1,155-y,near)
    if x%4==0 then
      local height=x*13%17+4
      for j=0,height do
        local size=math.floor(j/5)
        dst:rect(x-size,y-height+j,size*2+1,1,near)
      end
    end
  end
  for i=-1,1,2 do
    dst:line(83,56,83+i*10,134,near)
    dst:line(83,80,83+i*46,136,near)
    for y=73,122,11 do dst:line(83+i*6,y,83-i*6,y+11,near) end
  end
  dst:rect(82,46,3,85,near)
  dst:rect(71,62,25,3,near)
  dst:rect(75,71,17,2,near)
  dst:glow(83,45,12,sun,0.7)
  dst:disc(83,45,2,frost)
  return dst
end

local function wave(dst,x,y,w,h,state)
  for j=1,3 do dst:rect(x,y+j*10,w,1,edge,0.4) end
  for i=0,w-1,4 do
    local t=i*0.06+state.time*2
    local a=math.sin(t)*math.cos(t*0.47)+math.sin(t*3.2)*(filter.value and 0.18 or 0.38)
    local half=math.floor(math.min(19,1+math.abs(a)*gain.value/5))
    dst:rect(x+i,y+20-half,2,2*half,C.mix(mint,lilac,i/w))
  end
end

local function text(str,h,size,fg)
  return {kind="text",text=str,h=h,size=size,fg=fg or frost}
end

function init()
  phos.layer.create("console",{z=4})
  art=landscape()
  ui=phos.ui.canvas(640,360,{ink=frost,muted=dim,surface=panel,accent=mint,focus=mint,
    raised=rgb(36,46,73),radius=8,styles={card={border=edge,shadow={y=4}},tag={bg=ink}}})
  gain={id="gain",kind="slider",h=26,min=0,max=100,step=5,value=65,bg=panel}
  filter={id="filter",kind="switch",text=L("降噪滤波","Noise filter"),value=true,h=34,bg=panel}
  band={id="band",kind="choice",h=34,items={"VHF   /   01","UHF   /   02","HF   /   03"},value=1}
  readout=text("",18,13,mint)
  readout.textAlign="right"
  meter={kind="progress",value=0.65,h=4}
  frequency={kind="text",textAlign="right",fg=lilac,size=13}
  caption={kind="badge",class="tag",w=100,text="STANDBY",fg=lilac,size=12}
  root={kind="column",padding=20,gap=12,bg=ink,gradient=rgb(20,29,48),radius=0,children={
    {kind="row",h=30,gap=10,children={
      {w=26,paint=function(dst,x,y)
        for i=0,3 do dst:rect(x+i*6,y+17-i*4,4,6+i*4,mint) end
      end},
      text(L("极光中继站    /    AURORA","AURORA   /   RELAY"),30,19),
      caption,
    }},
    {kind="row",gap=14,children={
      {kind="column",w=350,padding=12,gap=5,bg=panel,class="card",children={
        {kind="stack",h=145,image=art,fit="stretch",children={
          {kind="badge",x=10,y=10,w=86,h=22,text="N  67.4°",fg=frost,bg=ink,size=12},
        }},
        {kind="row",h=22,children={text(L("信号频谱","Signal spectrum"),22,14),
          frequency}},
        {paint=wave,h=40}, meter,
      }},
      {kind="column",class="card",bg=panel,padding=16,gap=8,children={
        text(L("接收设置","Receiver"),22,17),band,
        {kind="row",h=18,children={text(L("增益","Gain"),18,13,dim),readout}},
        gain,filter,{grow=1},
        {kind="button",id="link",focus=frost,primary=true,h=38,text=L("建立连接","Connect")},
      }},
    }},
    text(L("方向键  选择 / 调节      A  确认      B  返回","Arrows   Navigate / adjust       A   Confirm       B   Back"),16,12,dim),
  }}
  ui:set(root)
  phos.observe{focus=function() return ui:focus() end,gain=function() return gain.value end,
    filter=function() return filter.value end, band=function() return band.value end,
    dialog=function() return dialog end,connected=function() return connected end}
end

local function popup(open)
  dialog=open
  if open then
    ui:set{children={root,{modal=true,bg=ink,opacity=0.72,radius=0,children={
      {kind="column",w=294,h=142,anchorX=0.5,anchorY=0.5,padding=18,gap=10,bg=panel,class="card",children={
        text(L("连接中继站？","Connect to relay?"),26,18),
        text(band.items[band.value].."     ·     "..gain.value.."%",20,13,lilac),
        {kind="row",gap=10,children={
          {kind="button",id="ok",focus=frost,text=L("确认","Confirm"),primary=true},
          {kind="button",id="back",text=L("取消","Cancel")},
        }},
      }},
    }}}}
  else
    ui:set(root):focus("link")
  end
end

function update(dt)
  for _,e in ipairs(ui:update(dt)) do
    if e.id=="link" then popup(true)
    elseif e.id=="ok" then connected=true; popup(false)
    elseif e.id=="back" or (dialog and e.kind=="cancel") then popup(false)
    elseif e.kind=="change" then connected=false end
  end
  caption.text=connected and "ONLINE" or "STANDBY"
  caption.fg=connected and mint or lilac
  frequency.text=({"144.80 MHz","433.05 MHz","14.10 MHz"})[band.value]
  meter.value=gain.value/100
  readout.text=gain.value.."%"
end
function draw()
  phos.screen.clear()
  ui:draw("console")
end
