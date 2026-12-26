-- 这块面板的开孔由宿主最后填入。玻璃的高光全部落在开孔外。
aperture = {x=39, y=35, w=640, h=360}

local stamp = require("stamp")
local C, floor, sin, cos = phos.color, math.floor, math.sin, math.cos
local rgb, mix = C.rgb, C.mix
local W, H = 718, 459
local dst, time
local void, soot, zinc, ivory = rgb(9,11,12), rgb(28,30,29), rgb(145,142,122), rgb(222,210,174)
local paint = rgb(cabinet.r,cabinet.g,cabinet.b)
local edge, base, deep = mix(paint,ivory,.48), mix(paint,void,.35), mix(paint,void,.66)
local rust, signal = rgb(141,72,39), mix(rgb(228,126,50), C.orange, .45)
local led = mix(C.cyan, rgb(120,242,186), .62)

local function box(x,y,w,h,c,a) dst:rect(x,y,w,h,c,a) end
local function line(x,y,x2,y2,c,a) dst:line(x,y,x2,y2,c,a) end
local function ring(x,y,r,c) dst:disc(x,y,r,c) end
local function bevel(x,y,w,h,body,hi,lo)
    box(x,y,w,h,body)
    box(x,y,w,1,hi)
    box(x,y,1,h,hi)
    box(x,y+h-1,w,1,lo)
    box(x+w-1,y,1,h,lo)
end

local function screw(x,y,flip)
    ring(x,y+1,5,edge)
    ring(x,y,5,deep)
    ring(x,y,4,void)
    ring(x,y,3,zinc)
    ring(x,y+1,3,base)
    ring(x,y,2,paint)
    line(x-2,y+flip,x+2,y-flip,void)
    line(x-1,y-2,x+1,y-2,ivory,.6)
end

local function ribs(x,y,n,step,len,horizontal)
    for i=0,n-1 do
        local u, v = x+(horizontal and 0 or i*step), y+(horizontal and i*step or 0)
        local w,h = horizontal and len or 3, horizontal and 3 or len
        bevel(u,v,w+2,h+2,void,deep,edge)
        box(u+1,v+1,w,1,soot)
    end
end

local function stripes(x,y,n,h)
    box(x,y,n*9+h,h,soot)
    for i=0,n-1 do
        for j=0,h-1 do box(x+9*i+h-j,y+j,5,1,signal,.82) end
    end
end

local function knob(x,y,theta)
    for j=0,14 do
        local a=2.29+j*.34
        local len = j%7==0 and 20 or 18
        line(x+floor(16*cos(a)),y+floor(16*sin(a)),x+floor(len*cos(a)),y+floor(len*sin(a)),zinc)
    end
    ring(x,y+3,16,deep)
    ring(x,y+2,15,void)
    ring(x,y,14,zinc)
    ring(x,y+1,14,soot)
    for j=0,31 do
        local a=j*math.pi/16
        line(x+floor(10*cos(a)),y+floor(10*sin(a)),x+floor(13*cos(a)),y+floor(13*sin(a)),base)
    end
    ring(x,y-2,11,edge)
    ring(x,y-1,11,paint)
    ring(x,y,10,base)
    ring(x,y-1,9,deep)
    line(x,y-1,x+floor(11*cos(theta)),y-1+floor(11*sin(theta)),signal)
    line(x+1,y-1,x+1+floor(11*cos(theta)),y-1+floor(11*sin(theta)),ivory)
end

local function shell()
    dst:clear(base)
    bevel(1,1,W-2,H-2,paint,edge,void)
    bevel(3,3,W-6,H-7,paint,zinc,deep)
    box(4,H-7,W-8,4,base)
    for _,x in ipairs({4,W-30}) do
        bevel(x,4,26,H-11,base,edge,soot)
        bevel(x+2,5,22,H-14,paint,zinc,deep)
        for _,y in ipairs({41,362}) do
            bevel(x+1,y,24,33,base,soot,edge)
            box(x+2,y+2,22,28,paint)
            stripes(x+3,y+12,1,8)
        end
        for _,y in ipairs({16,88,340,436}) do screw(x+13,y,x==4 and 2 or -2) end
        ribs(x+4,111,12,6,16,true)
        ribs(x+4,257,12,6,16,true)
        bevel(x+5,199,16,41,base,soot,edge)
        box(x+9,204,8,30,soot)
        for i=0,5 do box(x+10,205+5*i,6,3,i<2 and rust or paint) end
    end
    bevel(31,4,656,21,base,edge,soot)
    bevel(36,6,148,17,deep,void,edge)
    for i=0,2 do
        for j=0,8 do box(42+i*5+(8-j)//3,10+j,3,1,signal) end
    end
    stamp(dst,65,11,"PHOSPHOR",ivory,1,3)
    stamp(dst,145,11,"P-01",signal)
    ribs(213,8,22,6,10)
    ribs(372,8,22,6,10)
    screw(198,14,2)
    screw(518,14,-2)
    bevel(534,6,145,17,deep,void,edge)
    stamp(dst,543,11,"CRT-80",zinc)
    stamp(dst,602,11,"SYS",zinc)
    for x=630,662,16 do ring(x,14,5,base) ring(x,14,4,void) end
end

local function lighting()
    -- 上沿受光，底板和两侧折面逐级压暗，中央留给玻璃。
    for i=0,22 do
        local t=i/22
        box(3,3+i,W-6,1,ivory,.18*(1-t)^2)
        box(4,H-4-i,W-8,1,void,.51*(1-t)^2)
        box(4+i,5,1,H-12,ivory,.12*(1-t)^2)
        box(W-5-i,5,1,H-12,void,.42*(1-t)^2)
    end
    for i=0,5 do
        box(28-i,29,1,371,void,.53-i*.09)
        box(689+i,29,1,371,void,.45-i*.07)
        box(29,406+i,660,1,void,.5-i*.08)
    end
end

local function glass()
    -- 四层铸件斜面。外部的弧形胶条随横纵位置改变厚度。
    bevel(29,25,660,381,deep,base,edge)
    bevel(30,26,658,379,soot,void,zinc)
    bevel(31,27,656,377,void,deep,paint)
    if not cabinet.glass then
        bevel(35,31,648,368,void,base,deep)
        return
    end
    for x=33,684 do
        local curve=floor(5*((x-359)/326)^2)
        local tint=mix(rgb(29,41,39),rgb(54,72,66),.5+.5*sin(x*.016))
        box(x,28+curve,1,7-curve,tint)
        box(x,395,1,7-curve,rgb(21,30,29))
        box(x,28+curve,1,1,zinc,.5)
        box(x,29+curve,1,1,ivory,.14)
        box(x,401-curve,1,1,zinc,.4)
        box(x,34,1,1,void,.42)
    end
    for y=28,401 do
        local curve=floor(5*((y-215)/186)^2)
        local hi=.16+.28*math.exp(-((y-99)/58)^2)
        for i=0,curve do
            box(32+i,y,1,1,void)
            box(685-i,y,1,1,void)
        end
        box(33+curve,y,1,1,ivory,hi)
        box(684-curve,y,1,1,ivory,.15)
        box(34+curve,y,math.max(0,5-curve),1,led,.08)
        box(679,y,math.max(0,5-curve),1,led,.05)
    end
    box(100,30,79,1,ivory,.22)
    box(180,30,25,1,ivory,.13)
    box(489,399,68,1,zinc,.14)
end

local function controls()
    bevel(31,406,656,46,paint,edge,deep)
    bevel(34,408,112,42,base,soot,zinc)
    bevel(39,412,34,34,deep,void,edge)
    bevel(43,415,26,28,soot,base,void)
    bevel(44,415,24,24,rust,signal,void)
    box(45,416,22,9,signal,.6)
    box(55,419,2,6,ivory)
    box(52,432,8,1,ivory)
    stamp(dst,82,418,"POWER",ivory)
    stamp(dst,82,432,"DC 12V",zinc)
    screw(133,429,1)
    ribs(154,415,10,6,24)
    bevel(221,410,269,37,base,soot,zinc)
    stripes(231,415,4,6)
    stripes(437,415,4,6)
    stamp(dst,311,415,"CARTRIDGE",ivory,1,5)
    bevel(230,425,251,16,soot,void,edge)
    box(234,428,243,8,void)
    box(235,429,240,1,base)
    for i=0,45 do box(243+i*5,434,3,2,rust,.53) end
    ribs(499,415,10,6,24)
    bevel(564,408,119,42,base,soot,zinc)
    stamp(dst,575,425,"V",zinc)
    stamp(dst,664,425,"B",zinc)
    knob(601,429,5.33)
    knob(644,429,4.18)
end

local function wear()
    local random=phos.sys.random
    for i=1,4600 do
        local x,y=random(3,W-4),random(3,H-5)
        if x<30 or x>=688 or y<25 or y>=406 then
            local light = i%3==0
            local len = i%13==0 and random(2,6) or 1
            box(x,y,len,1,light and ivory or void,random(6,24)/100)
            if i%39==0 then box(x,y+1,len-1,1,rust,.55) end
        end
    end
end

function init()
    time=0
    phos.layer.create("case")
    dst=phos.gfx.canvas(W,H)
    shell()
    controls()
    wear()
    lighting()
    glass()
end

function update(dt) time=time+dt end

function draw()
    for i=0,2 do
        local x=630+16*i
        local c=i==0 and led or signal
        local strength=i==0 and .9 or i==1 and .32+.24*sin(time*3) or .06
        ring(x,14,4,void)
        ring(x,14,3,mix(deep,c,strength))
        box(x-1,12,2,1,ivory,strength)
    end
    dst:present("case")
end
