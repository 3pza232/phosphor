-- API 15。先画静态星空和卫星，逐帧只变换卫星并更新仪表。
local G, C, I, pick = phos.gfx, phos.color, phos.input, phos.lang.pick
local sky, ship, screen
local angle, running, light = -0.35, true, true
local tau = 2 * math.pi

local function orbit(a)
  local u, v = 127 * math.cos(a), 69 * math.sin(a)
  return 288 + u + v * .28, 128 + v - u * .28
end

local function background()
  sky:clear(C.black)
  sky:glow(280, 124, 170, C.blue, .19)
  for i = 1, 340 do
    local x, y = (i * 163) % 479, (i * i * 17 + i * 41) % 269
    sky:plot(x, y, C.white, .12 + (i % 5) * .1)
    if i % 37 == 0 then
      sky:line(x-2, y, x+2, y, C.gray)
      sky:line(x, y-2, x, y+2, C.gray)
      sky:plot(x, y, C.white)
    end
  end
  for i = 0, 179 do
    local x, y = orbit(i * tau / 180)
    sky:disc(math.floor(x), math.floor(y), i % 15 == 0 and 1 or 0, C.cyan, .55)
  end
  -- 行星表面的条纹随纬度弯曲，右下方进入阴影。
  local bands = {C.purple, C.magenta, C.red, C.orange, C.yellow, C.white}
  sky:glow(268, 116, 86, C.orange, .45)
  for y = -53, 53 do
    for x = -53, 53 do
      local z2 = 53*53 - x*x - y*y
      if z2 >= 0 then
        local z = math.sqrt(z2)
        local row = math.floor(y + .23*x + .32*z + 1.8*math.sin(x*.09 + y*.23))
        local shade = math.floor(3 + (.52*z - .72*x - .54*y) / 19)
        if row % 14 < 4 or row % 29 == 0 then shade = shade - 1 end
        if z < 11 then shade = x+y < 0 and 6 or 2 end
        sky:plot(288+x, 128+y, bands[math.max(1, math.min(6, shade))])
      end
    end
  end
end

function init()
  phos.layer.create("orbit")
  screen, sky, ship = G.canvas(480,270), G.canvas(480,270), G.canvas(41,17)
  background()
  ship:rect(0,7,41,3,C.gray)
  for _, x in ipairs({0,28}) do
    ship:rect(x,3,13,11,C.cyan)
    for i = 0, 2 do
      ship:rect(x+1+i*4,4,3,4,C.blue)
      ship:rect(x+1+i*4,9,3,4,C.dark_gray)
    end
  end
  ship:line(20,0,20,16,C.white)
  ship:rect(16,3,9,11,C.orange)
  ship:rect(16,3,7,9,C.yellow)
  ship:rect(17,5,7,6,C.white)
  ship:disc(20,8,2,C.black)
  ship:plot(19,7,C.cyan)
  phos.observe({
    angle = function() return angle end,
    mode = function() return running and "orbit" or "paused" end,
    light = function() return light end,
  })
end

function update(dt)
  if I.pressed("a") then running = not running end
  if I.pressed("b") then light = not light end
  local turn = (I.down("right") and 1 or 0) - (I.down("left") and 1 or 0)
  angle = (angle + dt * (turn * 1.9 + (running and .52 or 0))) % tau
end

function draw()
  screen:blit(sky,0,0)
  local x,y = orbit(angle)
  local tint = light and C.rgb(255,255,255) or C.rgb(107,153,211)
  screen:blit(ship,x,y,{pivot_x=20.5,pivot_y=8.5,angle=angle-.27,
    scale=1.4+.36*math.sin(angle),multiply=tint,opacity=light and 1 or .8})

  local small = {size=14}
  screen:text(20,18,"ORBIT   /   15",C.cyan,small)
  screen:text(20,42,pick{zh="环星观测站",en="Orbital Lab"},C.white,
    {size=26, outline={color=C.black}, shadow={dx=2,dy=3,color=C.blue}})
  screen:rect(21,97,22,2,C.orange)
  screen:text(20,109,pick{zh="轨道相位",en="PHASE"},C.gray,small)
  screen:text(20,130,string.format("%03d",math.floor(math.deg(angle))),C.yellow,{size=38})
  screen:text(87,131,"DEG",C.orange,small)
  local status = running and pick{zh="运行中",en="LIVE"} or pick{zh="已暂停",en="PAUSED"}
  local style = {size=14, align="right", valign="middle"}
  local m = G.measure_text(status,style)
  screen:rect(451-m.width,15,m.width+16,24,C.dark_gray)
  screen:text(459,27,status,C.cyan,style)
  screen:line(20,231,459,231,C.dark_gray)
  screen:text(20,242,I.key_name("left").." / "..I.key_name("right")..
    pick{zh="  转动",en="  TURN"},C.gray,small)
  screen:text(255,242,I.key_name("a")..pick{zh="  暂停 / 继续",en="  PAUSE / RESUME"},
    C.white,{size=14,align="center"})
  screen:text(459,242,I.key_name("b")..pick{zh="  光照",en="  LIGHT"},
    C.cyan,{size=14,align="right"})
  screen:present("orbit")
end
