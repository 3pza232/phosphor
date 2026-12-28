-- 工作台中编辑 level.map。@ 发射，* 接收，/ 和 \ 是可旋转的反射镜。
local G,C,I,pick = phos.gfx,phos.color,phos.input,phos.lang.pick
local scene, base, world, sheet, beacon, sparks
local mirrors, walls = {}, {}
local source, target, pulse
local mode, selected, turns, elapsed, clock = "aim", 1, 0, 0, 0
local function round(x) return math.floor(x+.5) end

local function block(x,y,w,h,a)
  return world:add{x=x,y=y,w=w,h=h,mass=0,angle=a or 0}
end

local function level()
  local rows = assert(phos.assets.rows("level.map"))
  assert(#rows==9, "expected 20 x 9 map")
  world = phos.collision.world{cell=20}
  base:clear(C.black)
  base:glow(350,124,148,C.blue,.22)
  for j,row in ipairs(rows) do
    assert(#row==20, "expected 20 x 9 map")
    for i=1,#row do
      local x,y = 30+i*20,34+j*20
      local ch = row:sub(i,i)
      base:rect(x-9,y-9,19,19,C.dark_gray,.54)
      base:plot(x-10,y-10,C.blue,.6)
      if ch=="@" then
        assert(not source, "duplicate source")
        source = {x=x,y=y}
      elseif ch=="*" then
        assert(not target, "duplicate target")
        target = {x=x,y=y,id=block(x,y,17,17)}
      elseif ch=="/" or ch=="\\" then
        local a = ch=="/" and -math.pi/4 or math.pi/4
        mirrors[#mirrors+1] = {x=x,y=y,id=block(x,y,23,2,a),angle=a,initial=a}
      elseif ch=="#" then
        walls[block(x,y,20,20)] = true
        base:rect(x-9,y-9,19,19,C.blue,.53)
        for n=-8,4,4 do base:line(x+n,y+6,x+n+4,y-6,C.gray,.38) end
      end
    end
  end
  assert(source and target and #mirrors>0, "map needs @, * and mirrors")
  for i=0,3 do
    base:rect(40+i*100,42,99,1,C.blue,.7)
    base:rect(40+i*100,225,99,1,C.blue,.7)
  end
end

function init()
  phos.layer.create("lab")
  scene, base = G.canvas(480,270), G.canvas(480,270)
  level()
  local art = G.canvas(63,21)
  for k=0,2 do
    local x = 10+k*21
    art:disc(x,10,9,k==2 and C.yellow or C.blue)
    art:disc(x,10,8,C.black)
    art:disc(x,10,3+k*2,k==2 and C.white or C.yellow)
    art:disc(x,10,1+k,k==2 and C.yellow or C.orange)
  end
  sheet=G.atlas(art,21,21)
  art:release()
  beacon=G.animator({
    idle=G.animation({{frame=1,time=.52},{frame=2,time=.28}}),
    lit=G.animation({{frame=3,time=.18,event="flare"}},false)
  },"idle")
  sparks=G.particles(340,862)
  phos.observe({
    mode=function() return mode end, selected=function() return selected end,
    turns=function() return turns end, particles=function() return sparks.count end,
    beacon=function() return beacon.state end,
  })
end

local function finish(result)
  mode=result
  world:remove(pulse)
  pulse=nil
  sparks:stop()
  if result=="win" then beacon:play("lit",.18,"out_quad") end
end

local function toggle(m)
  m.angle=-m.angle
  world:rotate(m.id,m.angle)
end

function update(dt)
  clock=clock+dt
  local flying=mode=="flight"
  if mode=="aim" then
    if I.pressed("left") then selected=(selected-2)%#mirrors+1 end
    if I.pressed("right") then selected=selected%#mirrors+1 end
    if I.pressed("a") then toggle(mirrors[selected]) end
    if I.pressed("b") then
      mode,turns,elapsed="flight",0,0
      pulse=world:add{x=source.x,y=source.y,w=2,h=2,vx=260,bounce=1}
      sparks:emitter(source.x,source.y,320,C.cyan,
        {speed=4,life=.36,trail=.07,end_color=C.blue,curve="in_quad",blend="add"})
    end
  elseif mode=="flight" then
    elapsed=elapsed+dt
    local hits=world:step(dt)
    local p=world:body(pulse)
    sparks:update(dt,p.x,p.y)
    for _,hit in ipairs(hits) do
      -- 静态物体先于光点创建，故接触的 a 总是场景物体。
      if hit.a==target.id then finish("win"); break end
      if walls[hit.a] then finish("miss"); break end
      turns=turns+1
      sparks:emit(round(p.x),round(p.y),16,C.white,
        {speed=55,life=.23,trail=.04,end_color=C.cyan,blend="add"})
    end
    if pulse and (elapsed>4 or p.x<40 or p.x>440 or p.y<44 or p.y>224) then finish("miss") end
  elseif I.pressed("b") then
    if mode=="win" then
      for _,m in ipairs(mirrors) do if m.initial~=m.angle then toggle(m) end end
      selected=1
    end
    mode,turns="aim",0
    beacon:play("idle",.2,"smooth")
    sparks:clear()
  end
  if not flying then sparks:update(dt) end
  for _,event in ipairs(beacon:update(dt)) do
    if event=="flare" then
      sparks:emit(target.x,target.y,100,C.yellow,
        {life=.8,speed=78,gravity=48,end_color=C.orange,trail=.07,blend="add"})
    end
  end
end

function draw()
  scene:blit(base,0,0)
  scene:text(39,10,pick{zh="折光航道",en="BANKSHOT"},C.white,{size=21})
  scene:text(440,14,string.format("M %02d / %02d     HIT %02d",selected,#mirrors,turns),
    C.gray,{size=13,align="right"})
  local x,y=source.x,source.y
  scene:glow(x,y,25,C.cyan,.44)
  scene:disc(x,y,8,C.cyan)
  scene:disc(x,y,6,C.black)
  for i=-3,3 do scene:line(x-1,y+i,x+3-math.abs(i),y+i,C.cyan) end
  if mode=="aim" then
    for i=1,8 do scene:plot(x+9+i*5,y,C.cyan,1-i*.1) end
  end
  for i,m in ipairs(mirrors) do
    local active = i==selected and mode=="aim"
    local color = active and C.cyan or C.gray
    local dy=m.angle>0 and 8 or -8
    if active then
      scene:glow(m.x,m.y,29,C.cyan,.3+.13*math.sin(clock*5))
      for _,u in ipairs({-1,1}) do for _,v in ipairs({-1,1}) do
        scene:line(m.x+u*13,m.y+v*13,m.x+u*8,m.y+v*13,color)
        scene:line(m.x+u*13,m.y+v*13,m.x+u*13,m.y+v*8,color)
      end end
    end
    for d=-1,1 do scene:line(m.x-8,m.y-dy+d,m.x+8,m.y+dy+d,color) end
    scene:line(m.x-8,m.y-dy,m.x+8,m.y+dy,C.white)
  end
  scene:glow(target.x,target.y,32,C.orange,.48)
  beacon:draw(sheet,scene,target.x-10,target.y-10)
  sparks:draw(scene)
  if pulse then
    local p=world:body(pulse)
    scene:glow(round(p.x),round(p.y),17,C.cyan,.9)
    scene:disc(round(p.x),round(p.y),2,C.white)
  end
  local key=I.key_name
  local help=key("left").." / "..key("right")..pick{zh=" 选镜     ",en=" Select     "}..
    key("a")..pick{zh=" 旋转     ",en=" Turn     "}..key("b")..pick{zh=" 发射",en=" Launch"}
  if mode=="flight" then help=pick{zh="光束飞行中",en="Pulse in flight"}
  elseif mode=="miss" then help=pick{zh="未命中    ",en="Missed    "}..key("b")..pick{zh=" 调整",en=" Adjust"}
  elseif mode=="win" then help=pick{zh="航道接通    ",en="Connected    "}..key("b")..pick{zh=" 重玩",en=" Replay"} end
  scene:text(240,236,help,mode=="miss" and C.red or mode=="win" and C.yellow or C.cyan,
    {size=15,align="center"})
  scene:present("lab")
end
