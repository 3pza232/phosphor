-- API 18 · Retained pixel UI. Each instance owns its input, focus and scratch surfaces.
-- Nodes are ordinary Lua tables. Only update consumes input, draw is safe to repeat.
local commands,publish,inspect = ...
function phos.ui.canvas(width, height, theme)
  local G, I, C = phos.gfx, phos.input, phos.color
  local floor, min, max = math.floor, math.min, math.max
  local function round(n) return floor(n + 0.5) end
  local function clamp(v, a, b) return max(a, min(b, v)) end
  local function rgb(hex)
    return C.rgb((hex >> 16) & 255, (hex >> 8) & 255, hex & 255)
  end
  local defaults = {
    surface=rgb(0x192535), raised=rgb(0x24354a), track=rgb(0x0d1724), edge=rgb(0x34465c),
    ink=rgb(0xf4f8ff), muted=rgb(0x93a8c1), accent=rgb(0x75e5c5), onAccent=rgb(0x122a2b),
    focus=rgb(0xb3fbe3), shade=rgb(0x050c18), size=14, radius=6,
  }
  local view = {canvas=assert(G.canvas(width,height)), theme=theme or {}, time=0}
  local interactive = {button=true, switch=true, check=true, slider=true, field=true, choice=true}
  local byId, order, targets, pool, heat = {}, {}, {}, {}, {}
  local focused, captured, hot, modal, root
  local motions={}
  -- Tween numeric fields on the existing node. A second tween on the same field replaces it.
  function view:animate(id,key,target,duration)
    local n=assert(byId[id],"unknown pixel UI id").node
    assert(type(n[key])=="number" and type(target)=="number" and duration>=0)
    local group=motions[n] or {}
    motions[n]=group
    group[key]={start=n[key],target=target,t=0,duration=duration}
  end
  local function token(name) return view.theme[name] or defaults[name] end
  local function contains(r,x,y)
    return x>=r.x and y>=r.y and x<r.x+r.w and y<r.y+r.h
  end
  local function length(value, span, fallback)
    if type(value)=="string" then
      return round(assert(tonumber(value:match("^([%d.]+)%%$")), "expected percentage") * span / 100)
    end
    return round(value or fallback)
  end
  local function place(n, parent, x,y,w,h, depth)
    if n.hidden then return end
    assert(depth<=32 and #order<512, "pixel UI exceeds 32 levels or 512 nodes")
    local kind = n.kind or "stack"
    if kind=="choice" then assert(n.items and #n.items>0,"choice needs items") end
    local r = {node=n, parent=parent, kind=kind, x=x,y=y,w=max(0,w),h=max(0,h),
               disabled=n.disabled or (parent and parent.disabled)}
    if n.id then
      assert(type(n.id)=="string" and n.id~="" and not byId[n.id], "invalid or duplicate pixel UI id")
      byId[n.id] = r
    end
    if n.modal then modal=r end
    if interactive[kind] or n.focusable then
      assert(n.id, "interactive pixel UI nodes need an id")
      r.control=true
    end
    if kind=="field" and not n.buffer then n.buffer=I.field{max=n.limit or 32,ime=true} end
    order[#order+1]=r
    r.index=#order
    local children=n.children or {}
    local pad=n.padding or 0
    local px,py=n.padX or pad,n.padY or pad
    local iw,ih=max(0,w-px*2),max(0,h-py*2)
    local gap=n.gap or 0
    local row=kind=="row"
    local flow=row or kind=="column" or kind=="scroll"
    local span=row and iw or ih
    local axis=row and "w" or "h"
    local count,fixed,weight=0,0,0
    for _,child in ipairs(children) do
      if not child.hidden then
        count=count+1
        if flow then
          if child[axis] then fixed=fixed+length(child[axis],span,0)
          else weight=weight+(child.grow or 1) end
        end
      end
    end
    fixed=fixed+max(0,count-1)*gap
    local free,offset,used=max(0,span-fixed),0,0
    if weight==0 then
      if n.justify=="center" then offset=round(free/2)
      elseif n.justify=="end" then offset=free
      elseif n.justify=="between" and count>1 then gap=gap+free/(count-1) end
    end
    if kind=="scroll" then
      r.limit=max(0,fixed-ih)
      n.offset=clamp(round(n.offset or 0),0,r.limit)
      offset=offset-n.offset
    end
    local cols=max(1,floor(n.columns or 1))
    local rows=max(1,math.ceil(count/cols))
    local index=0
    for _,child in ipairs(children) do
      if not child.hidden then
        local cw,ch=length(child.w,iw,iw),length(child.h,ih,ih)
        local dx,dy=0,0
        if flow then
          local size=length(child[axis],span,0)
          if not child[axis] and weight>0 then
            local nextWeight=used+(child.grow or 1)
            size=round(free*nextWeight/weight)-round(free*used/weight)
            used=nextWeight
          end
          local align=child.alignSelf or n.align
          local cross=(row and ih-ch or iw-cw)
          local shift=align=="center" and round(cross/2) or align=="end" and cross or 0
          if row then dx,dy,cw=offset,shift,size else dx,dy,ch=shift,offset,size end
          offset=offset+size+gap
        elseif kind=="grid" then
          local col,line=index%cols,floor(index/cols)
          local ux,uy=(iw+gap)/cols,(ih+gap)/rows
          dx,dy=round(col*ux),round(line*uy)
          cw,ch=round((col+1)*ux)-gap-dx,round((line+1)*uy)-gap-dy
        else
          dx=(iw-cw)*(child.anchorX or 0)
          dy=(ih-ch)*(child.anchorY or 0)
        end
        place(child,r,round(x+px+dx+(child.x or 0)),round(y+py+dy+(child.y or 0)),cw,ch,depth+1)
        index=index+1
      end
    end
    r.last=#order
  end

  local function layout()
    byId,order,targets,modal={},{},{},nil
    place(root,nil,0,0,width,height,1)
    for _,r in ipairs(order) do
      r.active=not modal or (r.index>=modal.index and r.index<=modal.last)
      if r.control and r.active and not r.disabled and r.w>0 and r.h>0 then
        targets[#targets+1]=r
      end
    end
    local f=byId[focused]
    if not f or not f.control or not f.active or f.disabled or f.w==0 or f.h==0 then
      focused=targets[1] and targets[1].node.id
    end
  end
  local function hit(r,x,y)
    if not r.active or not contains(r,x,y) then return false end
    local p=r.parent
    while p do
      if (p.node.clip or p.limit) and not contains(p,x,y) then return false end
      p=p.parent
    end
    return true
  end
  local function reveal(r)
    local p=r and r.parent
    while p do
      if p.limit then
        local delta=r.y<p.y and r.y-p.y or max(0,r.y+r.h-p.y-p.h)
        p.node.offset=clamp(p.node.offset+delta,0,p.limit)
        if delta~=0 then layout() end
      end
      r,p=p,p.parent
    end
  end
  function view:set(spec)
    root=assert(spec)
    captured,hot,motions=nil,nil,{}
    layout()
    reveal(byId[focused])
    return self
  end
  function view:focus(id)
    if id then
      local r=byId[id]
      if r and r.control and r.active and not r.disabled and r.w>0 and r.h>0 then
        focused=id; reveal(r)
      end
    end
    return focused
  end
  function view:rect(id)
    local r=byId[id]
    if r then return r.x,r.y,r.w,r.h end
  end
  function view:find(id) return byId[id] and byId[id].node end
  local function move(dx,dy,sameRow)
    local cur=byId[focused]
    if not cur then return end
    local dir=dx<0 and "left" or dx>0 and "right" or dy<0 and "up" or "down"
    local neighbor=cur.node.nav and cur.node.nav[dir]
    if neighbor and neighbor~=focused and view:focus(neighbor)==neighbor then return true end
    local best,score
    for _,r in ipairs(targets) do
      local x,y=r.x-cur.x+(r.w-cur.w)/2,r.y-cur.y+(r.h-cur.h)/2
      local along,cross=x*dx+y*dy,math.abs(x*dy-y*dx)
      local cost=along+cross*2
      if along>0 and (not sameRow or cross<(r.h+cur.h)/2) and (not score or cost<score) then
        best,score=r,cost
      end
    end
    if best then view:focus(best.node.id); return true end
  end
  local function input()
    local x,y,inside=view.canvas:mouse()
    return {x=x,y=y,inside=inside,wheel=I.mouse().wheel,press=I.pressed("mouse1"),
      held=I.down("mouse1"),release=I.released("mouse1"),accept=I.pressed("a") or I.pressed("start"),
      next=I.pressed("select"),cancel=I.pressed("b"), left=I.pressed("left"),right=I.pressed("right"),
      up=I.pressed("up"),down=I.pressed("down")}
  end
  local function bounds(n) return n.min or 0,n.max or 1 end
  function view:update(dt,keys)
    assert(root,"set a pixel UI tree first")
    self.time=self.time+dt
    for n,group in pairs(motions) do
      for key,m in pairs(group) do
        m.t=m.t+dt
        local t=m.duration==0 and 1 or clamp(m.t/m.duration,0,1)
        n[key]=m.start+(m.target-m.start)*t*t*(3-2*t)
        if t==1 then group[key]=nil end
      end
      if not next(group) then motions[n]=nil end
    end
    layout()
    self.ownsInput=inspect and self.agent~=false and (not keys or self.agent==true)
    local k=keys or input()
    local activated=false
    local events={}
    local function emit(n,kind,value)
      events[#events+1]={id=n.id,kind=kind,value=value}
    end
    local function change(n,value)
      if value~=n.value then n.value=value; emit(n,"change",value) end
    end
    local function activate(n)
      if n.kind=="switch" or n.kind=="check" then change(n,not n.value)
      elseif n.kind=="choice" then change(n,(n.value or 1)%#n.items+1)
      elseif n.kind~="slider" then emit(n,"activate",n.value) end
    end
    local function slide(r,value)
      local n=r.node
      local lo,hi=bounds(n)
      local step=n.step or (hi-lo)/100
      assert(step>0 and hi>lo,"invalid slider range")
      change(n,value>=hi and hi or clamp(lo+round((value-lo)/step)*step,lo,hi))
    end
    local x,y=k.x or -1,k.y or -1
    local pointer=k.inside~=false and x>=0 and y>=0 and x<width and y<height
    hot=nil
    if pointer then
      if k.wheel and k.wheel~=0 then
        for i=#order,1,-1 do
          local r=order[i]
          if r.limit and not r.disabled and hit(r,x,y) then
            r.node.offset=clamp(r.node.offset-k.wheel*(r.node.speed or 24),0,r.limit)
            layout()
            break
          end
        end
      end
      for i=#order,1,-1 do
        local r=order[i]
        if (r.control or r.node.block) and hit(r,x,y) then
          if not r.disabled and r.control then hot=r.node.id end
          break
        end
      end
    end
    if k.press then
      captured=hot
      if hot then focused=hot end
    end
    local drag=byId[captured]
    if drag and drag.active and not drag.disabled and drag.control then
      if drag.kind=="slider" and (k.held or k.press or k.release) then
        local lo,hi=bounds(drag.node)
        slide(drag,lo+clamp((x-drag.x-8)/max(1,drag.w-16),0,1)*(hi-lo))
      elseif k.release and hot==captured then activate(drag.node) end
    else captured=nil end
    if k.release or (not k.held and not k.press) then captured=nil end
    -- Only the view owning real input consumes queued requests, once per update.
    if self.ownsInput then
      local focus,action=commands()
      if focus~="" then self:focus(focus) end
      if action~="" and self:focus(action)==action then
        captured=nil
        activate(byId[action].node)
        activated=true
      end
    end
    local cur=byId[focused]
    if cur then
      local n=cur.node
      local dx=(k.right and 1 or 0)-(k.left and 1 or 0)
      local dy=(k.down and 1 or 0)-(k.up and 1 or 0)
      if n.kind=="field" and not keys then
        -- Printable A/B must not activate or dismiss the focused text input.
        k.accept=I.pressed("start")
        k.cancel=false
        n.buffer:feed()
        change(n,n.buffer.value)
      end
      if k.next then
        for i,r in ipairs(targets) do
          if r==cur then self:focus(targets[i%#targets+1].node.id); break end
        end
      elseif dx~=0 and n.kind=="slider" then
        local lo,hi=bounds(n)
        local old=n.value or lo
        slide(cur,old+dx*(n.step or (hi-lo)/100))
        if old==n.value then move(dx,0,true) end
      elseif dx~=0 and n.kind=="choice" then
        local i=(n.value or 1)+dx
        if (i>=1 and i<=#n.items) or not move(dx,0,true) then
          change(n,(i-1)%#n.items+1)
        end
      elseif dx~=0 then move(dx,0)
      elseif dy~=0 then move(0,dy)
      elseif k.accept and not activated then activate(n) end
    end
    if k.cancel then emit(modal and modal.node or root,"cancel") end
    local nextHeat={}
    for _,r in ipairs(targets) do
      local id=r.node.id
      local old=heat[id] or 0
      local target=(id==focused or id==hot) and 1 or 0
      nextHeat[id]=old+(target-old)*clamp(dt*14,0,1)
    end
    heat=nextHeat
    return events
  end

  -- Rounded rectangles use scanlines only for curved ends and gradients.
  local function box(dst,x,y,w,h,r,color,alpha,last)
    if not color or w<1 or h<1 then return end
    assert(w<=8192 and h<=8192,"pixel UI box too large")
    r=clamp(round(r or 0),0,floor(min(w,h)/2))
    if not last and h>2*r then dst:rect(x,y+r,w,h-2*r,color,alpha) end
    for i=0,(last and h or r)-1 do
      local d=max(0,r-min(i,h-1-i)-0.5)
      local inset=round(r-math.sqrt(r*r-d*d))
      local tint=last and C.mix(color,last,i/max(1,h-1)) or color
      dst:rect(x+inset,y+i,w-2*inset,1,tint,alpha)
      if not last then dst:rect(x+inset,y+h-1-i,w-2*inset,1,color,alpha) end
    end
  end
  local function image(dst,src,x,y,w,h,n)
    local sw,sh=src.width,src.height
    local slice=n.slice
    if slice then
      assert(slice>0 and slice*2<min(sw,sh) and slice*2<=min(w,h),"invalid nine-slice")
      local function part(i,span)
        if i==0 then return 0,slice end
        if i==1 then return slice,span-2*slice end
        return span-slice,slice
      end
      for j=0,2 do
        local v,b=part(j,sh)
        local dy,dh=part(j,h)
        for i=0,2 do
          local u,a=part(i,sw)
          local dx,dw=part(i,w)
          if dw>0 and dh>0 then
            dst:blit(src,x+dx,y+dy,{x=u,y=v,w=a,h=b,sx=dw/a,sy=dh/b,tint=n.tint,opacity=n.opacity})
          end
        end
      end
    else
      local sx,sy=w/sw,h/sh
      if n.fit~="stretch" then sx=min(sx,sy); sy=sx end
      dst:blit(src,x+(w-sw*sx)/2,y+(h-sh*sy)/2,{sx=sx,sy=sy,tint=n.tint,opacity=n.opacity,angle=n.angle})
    end
  end
  local function label(dst,x,y,w,h,text,fg,n,align)
    if not text or text=="" or w<=0 or h<=0 then return end
    align=align or n.textAlign or "left"
    local size=n.size or token("size")
    local style={size=size,align=align,valign="middle",line_height=n.lineHeight,
                 shadow=n.textShadow,outline=n.outline,opacity=n.opacity}
    if n.overflow~="visible" and G.measure_text(text,style).width>w then
      local a,b=0,utf8.len(text)
      while a<b do
        local mid=math.ceil((a+b)/2)
        local trial=text:sub(1,utf8.offset(text,mid+1)-1).."…"
        if G.measure_text(trial,style).width<=w then a=mid else b=mid-1 end
      end
      text=text:sub(1,utf8.offset(text,a+1)-1).."…"
      if G.measure_text(text,style).width>w then return end
    end
    local offset=align=="center" and w/2 or align=="right" and w or 0
    dst:text(round(x+offset),round(y+h/2),text,fg,style)
  end
  local function paint(dst,r,x,y)
    local n,w,h,kind=r.node,r.w,r.h,r.kind
    local style=(view.theme.styles or {})[n.class or kind] or {}
    local function prop(key,fallback)
      if n[key]~=nil then return n[key] end
      if style[key]~=nil then return style[key] end
      return fallback
    end
    local selected=n.id and n.id==focused and r.active
    local amount=heat[n.id] or 0
    local accent=prop("accent",token("accent"))
    local radius=prop("radius",token("radius"))
    local bg=prop("bg")
    local ink=prop("fg",token("ink"))
    local edge=prop("border")
    local dark=token("track")
    if kind=="panel" or kind=="scroll" then bg=bg or token("surface") end
    if kind=="button" or kind=="choice" or kind=="badge" then
      bg=bg or (n.primary and accent or token("raised"))
      if n.primary then ink=prop("fg",token("onAccent")) end
    elseif kind=="field" then bg=bg or dark end
    if r.disabled then ink=token("muted"); if bg then bg=C.mix(bg,dark,0.5) end
    elseif r.control then
      if bg then
        bg=C.mix(bg,prop("hover",accent),amount*0.17)
        if captured==n.id then bg=prop("pressed",C.mix(bg,dark,0.28)) end
      end
      if selected then edge=prop("focus",token("focus")) end
    end
    local shadow=prop("shadow")
    if shadow then
      box(dst,x+(shadow.x or 0),y+(shadow.y or 4),w,h,radius,shadow.color or token("shade"),shadow.opacity or 0.45)
    end
    local stroke=edge and clamp(prop("stroke",1),0,floor(min(w,h)/2)) or 0
    if edge and bg then box(dst,x,y,w,h,radius,edge,n.opacity) end
    if edge and not bg and stroke>0 then
      dst:rect(x,y,w,stroke,edge)
      dst:rect(x,y+h-stroke,w,stroke,edge)
      dst:rect(x,y,stroke,h,edge)
      dst:rect(x+w-stroke,y,stroke,h,edge)
    end
    box(dst,x+stroke,y+stroke,w-stroke*2,h-stroke*2,radius-stroke,bg,n.opacity,prop("gradient"))
    if n.image then image(dst,n.image,x,y,w,h,n) end
    local cy=y+floor(h/2)
    local inset=prop("inset",8)
    if kind=="progress" or kind=="slider" then
      local lo,hi=bounds(n)
      local value=clamp(((n.value or lo)-lo)/max(1e-9,hi-lo),0,1)
      local bar=prop("thickness",kind=="slider" and 5 or h)
      local left=kind=="slider" and 8 or 0
      local wide=max(0,w-2*left)
      local fill=round(wide*value)
      box(dst,x+left,cy-floor(bar/2),wide,bar,bar/2,dark)
      box(dst,x+left,cy-floor(bar/2),fill,bar,bar/2,accent)
      if kind=="slider" then
        dst:disc(x+left+fill,cy,6,accent)
        dst:disc(x+left+fill,cy,3,token("onAccent"))
      end
    elseif kind=="switch" or kind=="check" then
      local sx,sy=x+w-inset-30,cy-8
      label(dst,x+inset,y,w-inset*2-34,h,n.text,ink,n)
      if kind=="switch" then
        box(dst,sx,sy,30,16,8,n.value and accent or dark)
        dst:disc(sx+(n.value and 22 or 8),cy,5,n.value and token("onAccent") or ink)
      else
        box(dst,sx+14,sy,16,16,4,n.value and accent or dark)
        if n.value then
          dst:line(sx+17,cy,sx+21,cy+4,dark)
          dst:line(sx+21,cy+4,sx+27,cy-4,dark)
        end
      end
    elseif kind=="field" then
      local value=n.buffer.value
      if selected and view.time%1<0.55 then value=value.."|" end
      label(dst,x+inset,y,w-inset*2,h,value~="" and value or n.placeholder,
            value~="" and ink or token("muted"),n)
    elseif kind=="choice" then
      label(dst,x+inset,y,w-2*inset,h,"‹  "..n.items[n.value or 1].."  ›",ink,n,"center")
    elseif kind=="text" then
      label(dst,x,y,w,h,n.text,ink,n)
    elseif kind=="button" or kind=="badge" then
      label(dst,x+inset,y,w-2*inset,h,n.text,ink,n,n.textAlign or "center")
    elseif kind=="rule" then dst:rect(x,cy,w,1,edge or token("edge")) end
    if n.paint then
      n.paint(dst,x,y,w,h,{focus=selected,hover=hot~=nil and hot==n.id,active=captured~=nil and captured==n.id,
                           disabled=r.disabled,heat=amount,time=view.time})
    end
  end
  -- Clip the entire subtree, including user paint, using a reusable offscreen canvas per depth.
  local function drawRange(dst,first,last,ox,oy,depth)
    local i=first
    while i<=last do
      local r=order[i]
      local n=r.node
      local x,y,w,h=r.x-ox,r.y-oy,r.w,r.h
      if w>0 and h>0 and x<dst.width and y<dst.height and x+w>0 and y+h>0 then
        if r.limit or n.clip then
          local temp=pool[depth]
          if not temp or temp.width~=w or temp.height~=h then
            if temp then temp:release() end
            temp=assert(G.canvas(w,h))
            pool[depth]=temp
          end
          temp:clear()
          paint(temp,r,0,0)
          drawRange(temp,i+1,r.last,r.x,r.y,depth+1)
          if r.limit and r.limit>0 then
            local bar=max(6,round(h*h/(h+r.limit)))
            box(temp,w-3,round(n.offset*(h-bar)/r.limit),2,bar,1,token("muted"),0.7)
          end
          dst:blit(temp,x,y)
          i=r.last
        else paint(dst,r,x,y) end
      elseif r.limit or n.clip then i=r.last end
      i=i+1
    end
  end
  local function snapshot()
    local widgets={}
    local out={screen=view.screen or "pixel",focus=focused or "",
               width=width,height=height,units="px"}
    for _,r in ipairs(order) do
      if r.control and r.active and r.w>0 and r.h>0 then
        if #widgets==64 then out.truncated=true; break end
        local n=r.node
        local state={enabled=not r.disabled}
        local label=n.text or n.placeholder or ""
        if r.kind=="slider" then
          state.min,state.max=bounds(n)
          state.value=n.value or state.min
        elseif r.kind=="choice" then
          state.selected,state.count=n.value or 1,#n.items
          label=n.items[state.selected]
        elseif r.kind=="switch" or r.kind=="check" then state.checked=not not n.value
        elseif r.kind=="field" then state.text=n.buffer.value end
        widgets[#widgets+1]={id=n.id,role=r.kind,label=label,state=state,
                             x=r.x,y=r.y,w=r.w,h=r.h}
      end
    end
    publish(out,widgets)
  end
  function view:draw(layer)
    self.canvas:clear()
    drawRange(self.canvas,1,#order,0,0,1)
    if self.ownsInput then snapshot() end
    if layer then self.canvas:present(layer) end
    return self.canvas
  end
  function view:release()
    for _,temp in pairs(pool) do temp:release() end
    pool={}
    self.canvas:release()
  end
  return view
end
