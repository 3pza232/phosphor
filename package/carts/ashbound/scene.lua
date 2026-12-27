-- 一格为八个像素。场景只占中部，顶部仪表与底部操作由字符层绘制。
local floor, sin, cos = math.floor, math.sin, math.cos

local function shrine(d, x, base, ink, fire)
  d:rect(x-14,base-66,28,66,ink)
  for i=0,2 do
    local y = base-68+i*21
    local w = 23+i*6
    for u=-w,w do
      local v = math.abs(u/w)
      local drop = floor(17*v-9*v^5)
      d:rect(x+u,y+drop,1,12-drop,ink)
    end
    for u=-1,1 do
      d:rect(x+u*8-2,y+14,4,4,fire)
    end
  end
  d:rect(x-1,base-83,2,18,ink)
  d:glow(x,base-77,11,fire,.8)
end

return function(d, t, stage, sun)
  local C = phos.color
  local zone = (stage-1)//3 + 1
  local hue = ({C.warning,C.accent,C.blue,C.danger})[zone]
  local function tint(k) return C.mix(C.background,hue,k) end
  local width = sun and 336 or 640
  local sx = (sun or 57)*8
  local fire, ink = C.mix(hue,C.warning,.6), tint(.03)
  d:clear()
  for i=0,51 do
    d:rect(0,48+i*4,width,4,tint(.035+.006*i))
  end
  d:glow(sx,114,117,hue,.41)
  d:disc(sx,114,44,tint(.87))
  if zone==3 then d:disc(sx-10,107,40,tint(.17)) end
  for i=1,29 do
    local x = floor((i*119+t*(3+i%5))%(width+100))-99
    d:rect(x,60+(i*51)%102,40+i%4*16,1+i%3,tint(.14),.57)
  end
  for z=1,3 do
    local c = tint(({.33,.21,.10})[z])
    for x=0,width-1,2 do
      local y = floor(173+z*20-(62-z*8)*math.abs(sin(x*.014+stage+z))^3
                    +10*sin(x*.065+z)+4*cos(x*.21)+sin(x*.9)*2)
      d:rect(x,y,2,256-y,c)
    end
  end
  if zone==1 or zone==4 then
    shrine(d,63,220,ink,fire)
    if not sun then shrine(d,554,231,ink,fire) end
  elseif zone==2 then
    for j=1,3 do
      local x,y = 60*j,134+17*j
      d:rect(x-3,y,6,254-y,ink)
      for i=0,3 do
        local angle = t*.4+i*math.pi/2
        local u,v=floor(34*cos(angle)),floor(34*sin(angle))
        for k=-2,2 do d:line(x+k,y,x+u+k,y+v,ink) end
      end
    end
  else
    for j=0,6 do
      d:rect(30+20*j,133+j*10,10,124-j*10,ink)
      d:rect(24+20*j,131+j*10,22,6,ink)
    end
  end
  for i=1,60 do
    local x=floor((i*71+t*9+4*cos(t+i))%width)
    local y=floor(62+(i*37-t*(5+i%5))%190)
    d:rect(x,y,2,2,fire,.6)
    if i%4==0 then d:glow(x,y,6,fire,.53) end
  end
  d:rect(0,233,width,4,ink)
  for x=14,width,61 do
    d:rect(x-2,222,5,35,ink)
    d:rect(x-3,209,7,12,fire)
    d:glow(x,214,24,fire,.65+.1*sin(t*5+x))
  end
  d:rect(0,256,width,16,ink)
  for x=0,width,36 do
    d:rect(x,256,34,2,tint(.55))
    d:rect(x+3,262,21,1,tint(.14))
  end
end
