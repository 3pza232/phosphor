local letters=require("letters")
local G=require("game")
local function T(zh,en) return phos.lang.pick({zh=zh,en=en}) end
local sprites={
  boat={".....w.....","....aw.....","...aaw.w...","..aaaw.ww..",".aaaaw.www.",".....w.....","wwwwwwwwwww",".aaaaaaaaa.","..aaaaaaa.."},
  M={"yyyyyyyyyyy","yy.......yy","y.yy...yy.y","y...yyy...y","y..y...y..y","yyy.....yyy","yyyyyyyyyyy"},
  H={".....y.....","....yyy....","...wwwww...","....y.y....","...wwwww...","....waw....","....aaa....","...wwwww...","...aaaaa...","..wwwwwww.."},
  reef={"...m.......","..mmm......",".mmmmm..w..","mmwwmmmwww.","mmwwwwwwwww",".mmmmmmmmm."},
  o={"....a....","...aaa...","....a....","..aaaaa..",".a.....a.","..aaaaa.."},
}

return function(r)
  local S,C=phos.screen,phos.color
  local g,s=r.g,r.s
  local bg,ink,dim,sea,y=C.background,C.text,C.muted,C.accent,C.warning
  local colors={a=sea,y=y,w=ink,m=dim}
  local function put(x,row,text,c,b) S.print(x,row,text,c or ink,b or bg) end
  local function sprite(x,row,shape)
    for j,line in ipairs(shape) do
      for i=1,#line do
        local c=colors[line:sub(i,i)]
        if c then S.plot(x*2+i+1,row*2+j+(12-#shape)//2,c) end
      end
    end
  end
  S.clear(ink,bg)
  put(2,1,T("潮汐邮差  /  TIDE POST","TIDE POST   /   COASTAL MAIL"),sea)
  put(37,1,string.format("%02d/%02d   ",r.index,G.count)..T(g.chart[1],g.chart[2]),y)
  local water=C.mix(bg,sea,.10)
  local foam=C.mix(bg,sea,.35)
  local swell=math.floor(r.time*2)
  local route=r.hint and r.hint~="back" and G.step(g,s,r.hint)
  for p=1,35 do
    local x,row=2+((p-1)%7)*8,4+((p-1)//7)*7
    local b=p==s.p and C.mix(bg,sea,.27) or water
    S.fill(x,row,7,6," ",b,b)
    for j=1,3 do
      put(x+(p*17+j*9+swell)%6,row+j*2-1,"~",foam,b)
    end
    local mark=g.map:sub(p,p)
    if p==s.p then
      sprite(x,row,sprites.boat)
      put(x,row,mark=="H" and "H" or mark=="o" and "o" or "+",ink,b)
    elseif mark=="#" then sprite(x,row,sprites.reef)
    elseif mark=="M" and s.mail & g.bits[p]==0 then sprite(x,row,sprites.M)
    elseif mark=="H" or mark=="o" then sprite(x,row,sprites[mark]) end
    if route and (p==route.p or p==route.mid) then
      put(x+6,row,p==route.p and "*" or "+",bg,y)
    end
  end
  local function line(row,text,c)
    put(60,row,phos.text.fit(text,20),c)
  end
  local function cap(k) return "["..phos.input.key_name(k).."] " end
  line(4,T("航海日志","SHIP'S LOG"),sea)
  line(6,T("信件    ","MAIL    ")..s.n.." / "..g.total,y)
  line(8,T("航次    ","TURNS   ")..s.turn)
  line(10,T("最短    ","PAR     ")..r.par,dim)
  line(12,T("纪录    ","BEST    ")..(r.best or "--"),dim)
  line(15,T("本轮潮向","CURRENT"),sea)
  local tide=g.tide:rep(6)
  local phase=s.turn%#g.tide+1
  local names={["-"]=T("平潮","SLACK"),[">"]=T("向东","EAST"),["<"]=T("向西","WEST"),
               ["^"]=T("向北","NORTH"),v=T("向南","SOUTH")}
  local now=tide:sub(phase,phase)
  line(17,"[ "..now.." ]  "..names[now],y)
  line(19,T("随后 ","NEXT "))
  for j=1,4 do put(64+3*j,19,tide:sub(phase+j,phase+j),sea) end
  line(22,T("驾驶台","BRIDGE"),sea)
  line(24,T("方向键  航行","ARROWS  Sail"))
  line(26,cap("a")..(r.won and T("下一站","Next") or T("等潮","Wait")))
  line(28,cap("b")..T("撤一步","Undo"))
  line(30,cap("h")..T("领航提示","Hint"))
  line(32,cap("c")..T("重新出航","Reset"))
  line(34,cap("z")..cap("x")..T("换图","Chart"))
  local status=s.n==g.total and T("信已收齐，停靠灯塔！","Dock at the lighthouse!") or
    T("沿途收集信封，最后停靠灯塔。","Collect envelopes, then dock at the lighthouse.")
  if r.won then
    status=(s.turn==r.par and T("完美航线","PERFECT") or T("投递成功","DELIVERED")).."   /   "..cap("a")..T("下一站","Next")
  elseif r.hint then
    status=T("领航建议  ","PILOT  ")..(r.hint=="back" and T("撤一步","Undo") or cap(r.hint))
  end
  put(2,40,status,y)
  if r.won then
    local note=letters[r.index]
    put(2,42,phos.text.fit(T(note[1],note[2]),76),sea)
    return
  end
  put(2,42,T("先走一格，再随潮漂一格。礁石挡潮，圆形浮标可系船。","Sail once, then drift. Reefs block drift. Ring buoys moor your boat."),dim)
end
