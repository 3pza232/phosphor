phos_api = 11
name = {zh="藏带室",en="VAULT"}
cols = 1

local cover, d, text, key
local function color(t) return phos.color.rgb(t.r,t.g,t.b) end

function init()
    cover=require("cover")
    phos.layer.create("catalog")
    d=phos.gfx.canvas(640,360)
    text=phos.ui.region(0,0,80,45,{layer="catalog"})
end

local function wrap(desc,limit)
    local T=phos.text
    if T.width(desc)<=limit then return desc,"" end
    local head=T.truncate(desc,limit)
    local line=head:match("^(.*) %S*$")
    if line and #line>#head*.55 then head=line end
    return head,T.truncate(desc:sub(#head+1):gsub("^ +",""),limit)
end

function draw(ctx)
    local C,T=phos.color,phos.text
    local en, pal = ctx.lang=="en",ctx.colors
    local bg,fg,spot=color(pal.bg),color(pal.fg),color(pal.accent)
    local dim,line=color(pal.dim),color(pal.frame)
    local cart = ctx.carts[ctx.cursor]
    phos.screen.clear(bg)
    local function label(x,y,s,c,scale) text:print(x,y,s,c or fg,nil,scale) end
    -- 封面里有确定性噪声与建筑群，只在换卡或换肤时重绘。
    local nextKey=cart.id..C.key()..string.char(spot.r,spot.g,spot.b,bg.r,bg.g,bg.b)
    if nextKey~=key then
        key=nextKey
        d:clear(bg)
        for x=15,623,8 do
            for y=47,231,8 do d:plot(x,y,line,.32) end
        end
        cover.paint(d,cart,bg,fg,spot)
    end
    -- 系统抬头和带仓索引
    d:rect(0,0,640,42,bg)
    for i=0,2 do
        for j=0,15 do d:rect(17+7*i+(15-j)//3,12+j,5,1,spot) end
    end
    label(6,2,en and "VAULT" or "藏带室",fg,2)
    label(23,3,"P-01   /   ARCHIVE",dim)
    label(65,3,string.format("%02d  /  %02d",ctx.cursor,ctx.count),spot)
    d:rect(16,37,608,1,line)
    d:rect(16,37,55,2,spot)
    d:rect(0,236,336,79,bg)
    label(3,31,T.truncate(cart.name,18),fg,2)
    local a,b=wrap(cart.desc or "",37)
    label(3,35,a,dim)
    label(3,37,b,dim)

    d:rect(336,42,304,272,bg)
    d:rect(336,50,1,254,line,.66)
    local top=math.max(1,math.min(ctx.cursor-3,ctx.count-6))
    for i=top,math.min(top+6,ctx.count) do
        local item=ctx.carts[i]
        local active=ctx.cursor==i
        local row=8+5*(i-top)
        local y=row*8-11
        local ink=active and bg or fg
        if active then
            d:rect(350,y,261,30,spot)
            d:rect(353,y+2,2,26,bg,.65)
        else
            d:rect(352,y+30,257,1,line,.4)
        end
        label(46,row,string.format("%02d",i),active and bg or dim)
        d:rect(392,y+3,24,24,C.rgb(19,24,25))
        cover.icon(d,item,404,y+15,20,fg)
        label(54,row,T.truncate(item.name,19),ink)
        if item.broken then label(74,row,"!",ink) end
    end
    d:rect(621,53,2,266,line,.6)
    local h=math.min(266,1862//ctx.count)
    d:rect(620,53+(top-1)*266//ctx.count,4,math.max(2,h),spot)
    d:rect(0,319,640,41,bg)
    d:rect(16,320,608,1,line)
    local function binding(x,k,s)
        d:rect(x*8-4,330,T.width(k)*8+8,19,spot)
        label(x,42,k,bg)
        label(x+T.width(k)+2,42,s)
    end
    binding(3,phos.input.key_name("start"),en and "INSERT" or "插卡")
    binding(20,"F",en and "SEARCH" or "搜索")
    binding(34,"M","MODS")
    binding(47,"F2",en and "SETTINGS" or "设置")
    binding(65,"Esc",en and "OFF" or "关机")
    d:present("catalog")
end
