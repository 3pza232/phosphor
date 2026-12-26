-- 用卡带 id 决定印刷图案，翻页、排序和切换语言不会改变封面。
local C, floor = phos.color, math.floor
local function landscape(d, seed, ink, paper, spot)
    local function random(n)
        seed=(seed*48271)%2147483647
        return seed%n
    end
    local mid = C.mix(paper,spot,.62)
    for i=0,93 do
        local a=i/93
        d:rect(48,82+i,250,1,C.mix(ink,mid,.27+.73*a))
    end
    local sx = 196+random(58)
    d:glow(sx,131,60,spot,.32)
    d:disc(sx,131,31,paper)
    for j=0,5 do d:rect(sx-32,132+j*5,65,1+j//3,mid) end
    for i=1,45 do d:plot(49+random(248),83+random(32),paper,.5) end
    for j=1,3 do
        local u,base=48,142+11*j
        local c=C.mix(ink,mid,(3-j)*.24)
        while u<298 do
            local h=3+random(23)
            local w=math.min(5+random(15),298-u)
            d:rect(u,base-h,w,176-base+h,c)
            if w>6 then
                d:rect(u+1,base-h-3,w//2,4,c)
                if random(3)==0 then d:rect(u+3,base-h-12,1,12,c) end
                for i=1,6 do
                    d:rect(u+random(w-1),base-h+random(h),1,1,spot,.72)
                end
            end
            u=u+w
        end
    end
    -- 桥梁桁架、吊索和高压线。
    for _,x in ipairs({76,166}) do
        for i=0,5 do
            d:line(x-4,105+i*10,x+4,115+i*10,ink)
            d:line(x+4,105+i*10,x-4,115+i*10,ink)
        end
        d:rect(x-5,101,2,67,ink)
        d:rect(x+4,101,2,67,ink)
        d:rect(x-9,106,19,2,ink)
        d:rect(x-2,99,4,7,ink)
        d:plot(x,98,paper)
    end
    for x=48,297 do
        local t=((x-76)%90)/90
        local y=107+floor(46*t*(1-t))
        d:plot(x,y,ink)
        d:plot(x,y+3,ink)
    end
    d:rect(48,160,250,4,ink)
    for i=0,13 do d:rect(51+i*18,163,3,13,ink) end
end

local function icon(d,cart,x,y,limit,c)
    local rows=cart.icon_rows
    local w=0
    for _,row in ipairs(rows) do w=math.max(w,#row) end
    if w==0 then return end
    local s=math.max(1,limit//math.max(w,#rows))
    if math.max(w,#rows)>limit then return end
    for j,row in ipairs(rows) do
        for i=1,#row do
            local ch=row:sub(i,i)
            if ch~="." and ch~=" " then
                local a=cart.icon_colors[ch]
                local tint = a and C.rgb(a.r,a.g,a.b) or c
                d:rect(x-w*s//2+(i-1)*s,y-#rows*s//2+(j-1)*s,s,s,tint)
            end
        end
    end
end

local function paint(d,cart,bg,fg,spot)
    local seed=1
    for i=1,#cart.id do seed=(seed*131+cart.id:byte(i))%2147483647 end
    local ink,paper=bg,fg
    if bg.g>fg.g then ink,paper=fg,bg end
    local accent=C.mix(spot,C.rgb(239,157,74),.25)
    local mat=C.mix(ink,paper,.19)
    d:rect(33,63,282,170,ink,.8)
    d:rect(29,57,284,169,ink)
    d:rect(30,58,282,166,mat)
    d:rect(30,58,282,2,paper,.38)
    d:rect(30,60,2,164,paper,.17)
    d:rect(310,60,2,164,ink,.57)
    for i=0,3 do
        d:rect(38,64+i*3,266,1,ink,.72)
        d:rect(38,65+i*3,266,1,paper,.22)
    end
    d:rect(44,78,258,122,ink)
    d:rect(46,80,254,118,paper)
    landscape(d,seed,ink,paper,accent)
    d:rect(48,176,250,20,accent)
    for i=0,18 do d:rect(232+3*i,179,1+(seed//(i+1))%2,14,ink) end
    d:rect(62,183,50,2,ink,.66)
    d:rect(62,188,34,2,ink,.5)
    d:rect(117,183,6,7,ink,.6)
    d:rect(94,99,56,58,ink)
    d:rect(96,101,52,54,paper,.18)
    d:rect(97,102,50,52,ink)
    icon(d,cart,122,128,42,paper)
    d:rect(90,208,160,18,ink)
    for j=0,21 do
        d:rect(95+j*7,211,4,14,accent)
        d:rect(95+j*7,213,4,2,paper,.6)
    end
    for _,x in ipairs({40,300}) do
        d:disc(x,213,5,ink)
        d:disc(x,212,3,mat)
        d:line(x-1,213,x+1,211,paper,.6)
    end
end

return {paint=paint, icon=icon}
