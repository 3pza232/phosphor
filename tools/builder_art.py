"""工作台的像素机壳与待机风景。仅在界面发生变化时绘制，不读取卡带或主题文件。"""

from functools import lru_cache
from math import sin
import random
import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

# Foundry 的冷色烤漆、黄铜标牌与橙色警示漆。
VOID, DARK, STEEL, LIGHT = "#090f15", "#242f38", "#42505a", "#78878a"
BRASS, PAPER, SIGNAL, LED = "#c2ad80", "#f7e5bd", "#ff9953", "#82efc6"

# 与机壳丝印使用相同的 5×7 点阵。
GLYPHS = {
    "P": (30,17,17,30,16,16,16), "H": (17,17,17,31,17,17,17),
    "O": (14,17,17,17,17,17,14), "S": (15,16,16,14,1,1,30),
    "R": (30,17,17,30,20,18,17), "B": (30,17,17,30,17,17,30),
    "U": (17,17,17,17,17,17,14), "I": (31,4,4,4,4,4,31),
    "L": (16,16,16,16,16,16,31), "D": (30,17,17,17,17,17,30),
    "E": (31,16,16,30,16,16,31),
}


def box(c,x,y,w,h,color):
    c.create_rectangle(x,y,x+w,y+h,fill=color,width=0)


def plate(c,x,y,w,h,fill,hi,lo):
    box(c,x,y,w,h,fill)
    box(c,x,y,w,1,hi)
    box(c,x,y,1,h,hi)
    box(c,x,y+h-1,w,1,lo)
    box(c,x+w-1,y,1,h,lo)


def screw(c,x,y):
    for dx,dy,w,h,tone in ((-4,-3,8,8,LIGHT),(-4,-4,8,8,VOID),(-5,-2,10,4,VOID),
                          (-3,-3,6,6,STEEL),(-3,-3,6,2,"#9ca498"),(-2,-1,4,2,VOID)):
        box(c,x+dx,y+dy,w,h,tone)


def stripes(c,x,y,n):
    for i in range(n):
        x0=x+i*10
        c.create_polygon(x0,y+10,x0+5,y,x0+10,y,x0+5,y+10,fill=SIGNAL,outline="")


def stamp(c,x,y,text,ink,scale):
    for ch in text:
        for j,row in enumerate(GLYPHS[ch]):
            for i in range(5):
                if row & (16 >> i):
                    box(c,x+i*scale,y+j*scale,scale,scale,ink)
        x+=6*scale+1


def brand(parent, bg):
    c=tk.Canvas(parent, width=203, height=34, bg=bg, highlightthickness=0)
    plate(c,0,0,203,34,STEEL,LIGHT,VOID)
    plate(c,3,3,197,28,"#141c21",VOID,"#697477")
    stripes(c,11,12,2)
    stamp(c,40,10,"PHOSPHOR",PAPER,2)
    stamp(c,146,14,"BUILDER",SIGNAL,1)
    return c


def format_icon(parent,kind):
    """导出卡片的四色像素图标。"""
    c=tk.Canvas(parent,width=32,height=32,highlightthickness=0)
    if kind=="exe":
        plate(c,0,3,32,23,STEEL,LIGHT,VOID)
        box(c,3,6,26,16,"#16212c")
        box(c,10,26,12,3,LIGHT)
        box(c,6,29,20,2,STEEL)
        for i in range(4):
            box(c,9+8*(i%2),8+7*(i//2),6,5,LED)
    elif kind=="zip":
        plate(c,3,5,26,25,"#bb7540","#ffce81",VOID)
        box(c,2,3,28,6,"#ffbc69")
        box(c,13,3,6,17,DARK)
        for i in range(5):
            box(c,13+3*(i%2),4+i*3,3,2,PAPER)
        plate(c,12,18,8,7,BRASS,PAPER,DARK)
        box(c,14,21,4,2,DARK)
    elif kind=="html":
        plate(c,0,3,32,26,"#87c1df","#cceeff",VOID)
        box(c,2,10,28,17,"#172738")
        for i in range(3):
            box(c,4+i*4,6,2,2,DARK)
            for dy in (-1,1):
                box(c,5+i*2,17+dy*i*2,2,2,LED)
                box(c,25-i*2,17+dy*i*2,2,2,LED)
        for i in range(5):
            box(c,17-i,13+i*2,2,2,SIGNAL)
    else:
        plate(c,6,0,20,32,STEEL,LIGHT,VOID)
        box(c,8,4,16,22,"#101c2b")
        for i in range(4):
            box(c,12+2*i,9+2*i,2,14-4*i,LED)
        box(c,14,28,4,2,PAPER)
    return c


def vent(parent):
    c=tk.Canvas(parent, height=28,width=1,bg=parent["bg"],highlightthickness=0)
    def draw(event):
        c.delete("all")
        w=event.width
        if w<52:
            return
        screw(c,8,13)
        screw(c,w-9,13)
        for x in range(32,w-31,9):
            if (x-32)%144<112:
                plate(c,x,6,5,16,VOID,"#080e14","#536068")
    c.bind("<Configure>",draw)
    c.pack(side="left",fill="x",expand=True,padx=18)


def bezel(parent):
    """屏幕在金属边框内独立布局，窗口旁观和截图不包含装饰。"""
    c=tk.Canvas(parent,bg=DARK,highlightthickness=0,width=1,height=1)
    c.pack(fill="both",expand=True)
    def draw(event):
        w,h=event.width,event.height
        c.delete("all")
        if min(w,h)<50:
            return
        plate(c,0,0,w,h,STEEL,LIGHT,VOID)
        plate(c,2,2,w-4,h-4,"#34404a","#596971","#151d23")
        plate(c,13,10,w-26,h-20,DARK,VOID,"#7e8a87")
        plate(c,15,12,w-30,h-24,VOID,"#0c131b","#53616b")
        for x in (7,w-8):
            for y in (8,h-10):
                screw(c,x,y)
            for y in range(h//2-32,h//2+33,6):
                plate(c,x-4,y,9,4,VOID,DARK,"#67757b")
        for x in (24,w-60):
            box(c,x,4,34,2,BRASS)
            box(c,x,h-7,34,2,"#606d73")
        for i,col in enumerate((SIGNAL,BRASS,LED)):
            box(c,w//2-12+i*9,4,5,2,col)
    c.bind("<Configure>",draw)
    return c


@lru_cache(maxsize=1)
def harbor():
    """待机屏，叠绘天光、云团、远山、海面、工厂与前景信号塔。"""
    rng=random.Random(1986)
    rand=rng.randrange
    im=Image.new("RGB",(400,190))
    d=ImageDraw.Draw(im)
    def rect(x,y,w,h,c):
        d.rectangle((x,y,x+w-1,y+h-1),fill=c)
    def ramp(y0,y1,a,b):
        for y in range(y0,y1):
            v=(y-y0)/(y1-y0)
            col=tuple(round(m+(n-m)*v) for m,n in zip(a,b))
            d.line((0,y,399,y),fill=col)
    ramp(0,48,(17,30,65),(96,81,139))
    ramp(48,85,(96,81,139),(238,124,113))
    ramp(85,117,(238,124,113),(255,203,127))
    for i in range(132):
        x,y=rand(400),rand(55)
        col=rng.choice(("#9386aa","#858bac","#d9c1c2"))
        if not i%16:
            rect(x-1,y,3,1,col)
            rect(x,y-1,1,3,col)
        d.point((x,y),fill=col)
    # 低云的高光沿底部断续展开。
    for x,y,n in ((21,33,18),(223,46,14),(75,61,16),(337,29,17),(185,79,11),(383,75,16)):
        for i in range(n):
            dx=rand(-46,46)
            height=rand(2,5)+int((46-abs(dx))*.18)
            w=rand(6,29)
            rect(x+dx,y-height,w,height,"#675084" if y<50 else "#c36a91")
            rect(x+dx,y-1,w,1,"#fa9b9a" if y<50 else "#ffc09c")
        for i in range(8):
            rect(x+rand(-64,62),y+rand(2,7),rand(3,26),1,"#e98e9b")
    d.ellipse((99,56,155,112),fill="#fff1ad")
    for y in (82,88,94,99,103):
        rect(97,y,60,1 if y<95 else 2,"#ffb27e")
    for i in range(30):
        rect(rand(75,160),rand(76,106),rand(4,26),1,"#ffdc96")
    for base,a,ink,hi in ((91,8,"#b36789","#ef8a87"),(100,11,"#734e7d","#ad6587"),
                          (108,9,"#454170","#785180")):
        jitter=0
        for x in range(400):
            jitter=max(-4,min(4,jitter+rand(-1,2)))
            y=base+int(a*sin(x/29+base)+4*sin(x/12)+jitter)
            rect(x,y,1,124-y,ink)
            if x%11<7:
                rect(x,y,1,1,hi)
    ramp(117,190,(97,74,122),(14,22,42))
    for i in range(920):
        y=rand(117,190)
        x=rand(400)
        col=rng.choice(("#5e5485","#3d4777","#756086","#b47892"))
        if abs(x-125)<rand(3,12+(y-108)//2):
            col=rng.choice(("#ffdb88","#f99179","#ec7d76"))
        rect(x,y,rand(1,8),1,col)
    # 远岸的楼群与码头。
    for i in range(108):
        x=rand(400)
        if 85<x<159:
            continue
        w=rand(4,15)
        y=rand(85 if x>180 else 96,115)
        rect(x,y,w,119-y,"#36365b")
        rect(x,y,2,119-y,"#935578")
        rect(x+1,y-2,w-3,2,"#36365b")
        if i%5==0:
            rect(x+2,y-9,1,9,"#36365b")
            rect(x+2,y-10,1,1,"#ff9c82")
        for k in range(6):
            rect(x+rand(1,w-1),rand(y+2,118),1,1,rng.choice(("#ffad70","#746391")))
    # 信号站的钢架、观测室、天线与斜拉线。
    navy,shadow,rim="#1a223a","#101a2c","#aa5772"
    for x0 in (302,336):
        for j in range(6):
            x=x0+j
            d.line((319,32,x,137),fill=rim if j==0 else navy)
    for y in range(45,136,9):
        e=(y-32)//6
        d.line((320-e,y,321+e,y,320-e-1,y+9),fill=navy,width=2)
    for x,y,w,h in ((320,10,2,46),(314,23,1,18),(328,29,2,14),(309,37,27,3),
                    (309,41,25,12),(303,52,38,3),(300,73,45,4),(307,64,33,10)):
        rect(x,y,w,h,navy)
        rect(x,y,1,h,rim)
    for x in range(311,334,4):
        rect(x,44,3,4,"#ff9954")
        rect(x,44,3,1,"#fff0a3")
    for x in range(308,340,4):
        rect(x,67,2,2,"#74cecd")
    for x,y in ((320,10),(314,23),(340,51),(300,72)):
        rect(x-1,y-1,3,3,"#c44762")
        rect(x,y,1,1,"#ffec9f")
    for x,y in ((40,76),(278,85),(376,62)):
        rect(x,y,3,90,navy)
        for k in (3,9):
            rect(x-5,y+k,13,2,navy)
    for a,b,y0,y1 in ((-20,40,51,79),(40,278,79,88),(278,376,88,65),(376,405,65,58)):
        for offset in (0,6):
            for x in range(a,b):
                t=(x-a)/(b-a)
                y=y0+(y1-y0)*t+min(10,(b-a)/8)*4*t*(1-t)
                d.point((x,int(y)+offset),fill=navy)
    for x in (*range(0,82,7),*range(224,400,7)):
        y=rand(96,119)+int(22*sin(x/33)) if x<100 else rand(91,113)+(340-x)//4
        rect(x,y,rand(10,26),190-y,navy)
        rect(x,y,10,1,rim)
        if x%2:
            rect(x+2,y-5,3,6,navy)
        for j in range(8):
            rect(x+rand(7),y+rand(3,28),2,1,rng.choice(("#ffa561","#6fb9bf","#544972")))
    # 前景栈桥，屏幕下沿保留平静的深色区用于操作提示。
    d.polygon([(0,124),(122,154),(198,154),(261,126),(400,110),(400,190),(0,190)],fill=shadow)
    for x in range(0,400,12):
        y=146-min(38,abs(x-146)//4)
        if 98<x<202:
            continue
        rect(x,y,1,18,shadow)
        d.line((x,y,x+12,y+(3 if x<146 else -3)),fill=shadow)
    for i in range(125):
        rect(rand(400),rand(160,190),rand(2,18),1,"#132237")
    return im


def idle_art(c,w,h,face,selected):
    scene=harbor()
    ratio=max(w/scene.width,h/scene.height)
    # 超宽或窄高窗口只为可见区分配像素。
    sx,sy=max(0,(scene.width-w/ratio)/2),max(0,(scene.height-h/ratio)/2)
    view=scene.resize((w,h),Image.Resampling.NEAREST,box=(sx,sy,scene.width-sx,scene.height-sy))
    c.scene=ImageTk.PhotoImage(view,master=c)
    c.create_image(w//2,h//2,image=c.scene)
    title="按 F5 预览已提交的卡带" if selected else "从左侧选择一张卡带"
    y=h-max(24,h//10)
    plate(c,w//2-118,y-17,236,34,"#131e2c","#58647a","#090f19")
    stripes(c,w//2-106,y-5,1)
    stripes(c,w//2+92,y-5,1)
    c.create_text(w//2,y,text=title,fill=PAPER,font=(face,-14,"bold"))
