"""PHOSPHOR 桌面组件。所有装饰只在窗口尺寸、焦点或数据改变时重绘。"""

import random
import tkinter as tk
from tkinter import ttk

BG, PANEL, SURFACE = "#0e1017", "#151822", "#222735"
INK, DIM, MINT = "#f1f4fa", "#99a4ba", "#6bf1bf"
EDGE, SOFT, DEEP = "#282d3b", "#bdc7d9", "#0a0d14"
ACCENTS = (MINT, "#ad97ff", "#73baff", "#f8b875", "#ed90b3", "#91d5ef")
UI, MONO = "Microsoft YaHei UI", "Cascadia Mono"


def theme(root):
    root.configure(bg=BG)
    root.option_add("*TCombobox*Listbox.background", SURFACE)
    root.option_add("*TCombobox*Listbox.foreground", INK)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=BG, foreground=INK, fieldbackground=SURFACE,
                    borderwidth=0, font=(UI, -14), bordercolor=EDGE, lightcolor=EDGE, darkcolor=EDGE)
    style.configure("Title.TLabel", font=(UI, -22, "bold"))
    style.configure("Logo.TLabel", foreground=MINT, font=("Segoe UI", -19, "bold"))
    style.configure("Dim.TLabel", foreground=DIM, font=(UI, -13))
    style.configure("TButton", background=SURFACE, padding=(13, 9), relief="flat",
                    focuscolor=SURFACE, anchor="center")
    style.map("TButton", background=[("pressed", "#1e3439"), ("active", "#32394c")])
    style.configure("Go.TButton", background=MINT, foreground=DEEP, focuscolor=MINT, font=(UI, -14, "bold"))
    style.map("Go.TButton", background=[("pressed", "#49c89f"), ("active", "#9efbd8")])
    style.layout("TNotebook", [("Notebook.client", {"sticky": "nswe"})])
    style.configure("TNotebook", borderwidth=0, background=BG, lightcolor=BG, darkcolor=BG)
    style.layout("TNotebook.Tab", [])
    style.configure("TEntry", padding=9, insertcolor=INK, bordercolor=SURFACE, lightcolor=SURFACE,
                    darkcolor=SURFACE, foreground=INK, selectbackground="#285456")
    style.configure("TCombobox", padding=7, arrowcolor=INK, background=SURFACE)
    style.map("TCombobox", fieldbackground=[("readonly", SURFACE)])
    for axis in ("Vertical","Horizontal"):
        style.layout(axis+".TScrollbar", [(axis+".Scrollbar.trough", {"sticky":"nswe", "children":[
            (axis+".Scrollbar.thumb", {"sticky":"nswe", "expand": True})]})])
        style.configure(axis+".TScrollbar", gripcount=0, arrowsize=7, background="#394256",
                        troughcolor=PANEL, bordercolor=PANEL, lightcolor=PANEL, darkcolor=PANEL)
        style.map(axis+".TScrollbar", background=[("active", DIM)])
    style.map("TCheckbutton", background=[("active", BG)], indicatorbackground=[("selected", MINT)])
    style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=SOFT, rowheight=34,
                    borderwidth=0, font=(UI,-13))
    style.map("Treeview", background=[("selected","#22433f")], foreground=[("selected",MINT)])
    style.configure("Treeview.Heading", background=SURFACE, foreground=INK, padding=(2,9),
                    borderwidth=0, font=(UI,-12,"bold"))
    style.map("Treeview.Heading", background=[("active",SURFACE)])


def label(parent, text="", *, size=13, fg=SOFT, bg=PANEL, bold=False, face=UI, **options):
    return tk.Label(parent, text=text, bg=bg, fg=fg, font=(face,-size,"bold" if bold else "normal"),
                    bd=0, padx=0, pady=0, anchor="w", **options)


def rounded(c, x, y, w, h, r, color):
    x1, y1 = x+w, y+h
    c.create_polygon(x+r,y, x1-r,y, x1,y, x1,y+r, x1,y1-r, x1,y1, x1-r,y1,
                     x+r,y1, x,y1, x,y1-r, x,y+r, x,y, smooth=True, splinesteps=10,
                     fill=color, outline="")


def cartridge(c, x, y, color, size=2):
    for j, row in enumerate((" ####### ","#########","##.....##","##.....##","#########",
                             "#########","#.#####.#","#.......#"," #.#.#.# ")):
        for i, ch in enumerate(row):
            if ch == "#":
                c.create_rectangle(x+i*size,y+j*size,x+(i+1)*size,y+(j+1)*size,fill=color,width=0)


def brand(parent, bg=PANEL):
    box = tk.Frame(parent, bg=bg)
    c = tk.Canvas(box, width=34,height=34, bg=bg,highlightthickness=0)
    c.pack(side="left", padx=(0,10))
    rounded(c,0,0,34,34,8,MINT)
    cartridge(c,8,8,DEEP)
    label(box,"PHOSPHOR",face="Segoe UI",fg=INK,size=18,bold=True,bg=bg).pack(side="left")
    label(box,"Builder",face="Segoe UI",fg=DIM,size=17,bg=bg).pack(side="left",padx=(7,0))
    return box


class Action(tk.Canvas):
    def __init__(self, parent, title, command, width, symbol="", primary=False, bg=BG, height=38):
        super().__init__(parent,width=width,height=height,highlightthickness=0,bd=0,bg=bg,
                         cursor="hand2",takefocus=1)
        self.title, self.command, self.symbol = title, command, symbol
        self.primary, self.hover = primary, False
        self.bind("<Enter>",lambda e:self.over(True))
        self.bind("<Leave>",lambda e:self.over(False))
        self.bind("<FocusIn>",lambda e:self.paint())
        self.bind("<FocusOut>",lambda e:self.paint())
        self.bind("<ButtonRelease-1>", lambda e: command() if
                  0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height() else None)
        for key in ("<Return>","<space>"):
            self.bind(key,lambda e:command())
        self.paint()

    def over(self, hover):
        self.hover=hover
        self.paint()

    def rename(self, text, symbol):
        self.title,self.symbol=text,symbol
        self.paint()

    def paint(self):
        self.delete("all")
        w,h = int(self["width"]),int(self["height"])
        fill=("#96ffda" if self.hover else MINT) if self.primary else ("#30374a" if self.hover else SURFACE)
        fg=DEEP if self.primary else INK
        rounded(self,0,0,w,h,8, MINT if self.focus_get()==self else fill)
        rounded(self,1,1,w-2,h-2,7,fill)
        if self.symbol:
            self.create_text(21,h/2, text=self.symbol, fill=fg, font=("Segoe MDL2 Assets",-15))
        self.create_text(w/2+(10 if self.symbol else 0),h/2-1,text=self.title,fill=fg,font=(UI,-13,"bold"))


class Rows(tk.Canvas):
    """只绘制可见行。项目与变更历史共用滚动、悬停和键盘选择。"""
    def __init__(self, parent, callback, history=False):
        super().__init__(parent, width=1,height=1, highlightthickness=0,bd=0,bg=PANEL,
                         cursor="hand2", takefocus=1)
        self.callback, self.history = callback, history
        self.rows, self.selected, self.hover = [], -1, -1
        self.count = 1
        self.pitch, self.top = (65 if history else 39), 0
        self.bind("<Configure>",lambda e:self.scroll(0))
        self.bind("<Motion>",lambda e:self.point(e.y))
        self.bind("<Leave>",lambda e:self.point(-1))
        self.bind("<Button-1>",self.click)
        self.bind("<MouseWheel>",lambda e:self.scroll(-int(e.delta/120)*(1 if history else 3)))
        for key,delta in (("Up",-1),("Down",1)):
            self.bind("<"+key+">",lambda e,d=delta:self.move(d))
        self.bind("<Return>",lambda e:self.pick(self.selected))

    def populate(self, rows, selected=-1, reset=False):
        self.rows, self.selected=rows,selected
        if reset:
            self.top=0
        self.scroll(0)

    def scroll(self, delta):
        self.count = max(1,self.winfo_height()//self.pitch)
        self.top=max(0,min(self.top+delta,len(self.rows)-self.count))
        self.paint()

    def point(self,y):
        row = -1 if y<0 else self.top+y//self.pitch
        if row!=self.hover:
            self.hover=row
            self.paint()

    def click(self,event):
        self.focus_set()
        self.pick(self.top+event.y//self.pitch)

    def move(self,delta):
        self.pick(max(0,min(self.selected+delta,len(self.rows)-1)))

    def pick(self,i):
        if 0<=i<len(self.rows):
            self.selection_set(i)
            self.callback(i)

    def selection_set(self,i):
        self.selected=i
        self.top=max(0,min(i,max(self.top,i-self.count+1)))
        self.paint()

    def curselection(self):
        return (self.selected,) if 0<=self.selected<len(self.rows) else ()

    def paint(self):
        self.delete("all")
        w,h=self.winfo_width(),self.winfo_height()
        if w<20:
            return
        if not self.rows:
            self.create_text(w/2,30,text="暂无记录" if self.history else "没有匹配的卡带",fill=DIM,font=(UI,-13))
            return
        for idx in range(self.top,min(len(self.rows),self.top+self.count)):
            y=(idx-self.top)*self.pitch
            active=idx==self.selected
            if active or idx==self.hover:
                rounded(self,7,y+1,w-14,self.pitch-3,7,"#203c39" if active else SURFACE)
            if self.history:
                stamp,event=self.rows[idx]
                kind=event.action
                color={"新增":MINT,"修改":"#83bcff","删除":"#ff8a95"}.get(kind,DIM)
                suffix=event.name.suffix.lower()
                tag,ink={".lua":("λ","#a59aff"),".png":("▧","#62d4d8"),".map":("▦","#ffc57e"),
                          ".wav":("♪","#ef94b1")}.get(suffix,("≡",SOFT))
                rounded(self,16,y+16,32,32,7,"#282b41")
                self.create_text(32,y+31,text=tag,font=("Segoe UI",-18,"bold"),fill=ink)
                title=event.name.name
                limit=max(12,(w-110)//8)
                if len(title)>limit:
                    title=title[:limit-6]+"…"+title[-5:]
                self.create_text(59,y+21,anchor="w",text=title,fill=INK,font=("Segoe UI",-14,"bold"))
                self.create_text(w-18,y+21,anchor="e",text=kind,fill=color,font=(UI,-12))
                self.create_text(59,y+43,anchor="w",text=event.project.name,fill=DIM,font=("Segoe UI",-12))
                self.create_text(w-18,y+43,anchor="e",text=stamp,fill=DIM,font=("Consolas",-12))
                self.create_line(59,y+64,w-18,y+64,fill=EDGE)
            else:
                path,example=self.rows[idx]
                color=ACCENTS[sum(map(ord,path.name))%len(ACCENTS)]
                cartridge(self,20,y+10,MINT if active else color)
                self.create_text(51,y+19,anchor="w",text=path.name[:20],fill=MINT if active else SOFT,
                                 font=("Segoe UI",-14,"bold" if active else "normal"))
                if example:
                    self.create_text(w-16,y+19,anchor="e",text="示例",fill=DIM,font=(UI,-11))
                if active:
                    self.create_rectangle(6,y+9,9,y+29,width=0,fill=MINT)
        if len(self.rows)>self.count:
            size=h*self.count/len(self.rows)
            pos=h*self.top/len(self.rows)
            self.create_rectangle(w-4,pos,w-1,pos+size,fill="#42495e",width=0)


def idle_art(c,w,h):
    """按整像素绘制待机机身和微型风景，不读取项目资源。"""
    rng=random.Random(28)
    for i in range(min(120,w*h//2300)):
        x,y=rng.randrange(w),rng.randrange(h)
        tint=("#31435e","#2d354b","#273149","#4c6f86")[i%4]
        c.create_rectangle(x,y,x+2,y+2,width=0,fill=tint)
        if i%11==0:
            c.create_line(x-3,y+1,x+5,y+1,fill=tint)
            c.create_line(x+1,y-3,x+1,y+5,fill=tint)
    s=max(1,min(4,(h-128)//36,w//90))
    ox,oy=w//2-35*s,h//2-18*s-35
    def box(x,y,a,b,color):
        c.create_rectangle(ox+x*s,oy+y*s,ox+(x+a)*s,oy+(y+b)*s,width=0,fill=color)
    for x,y in [(5,0),(66,34),(-5,23),(75,8)]:
        box(x,y-1,1,3,"#579899")
        box(x-1,y,3,1,"#579899")
    for y,color in [(3,"#224a55"),(1,"#45a595"),(0,"#69e4ba")]:
        for x,off in [(0,4),(1,2),(2,1),(4,0)]:
            box(x,off+y,70-2*x,32-2*off,color)
    box(4,0,62,1,"#c1ffdc")
    box(14,2,42,28,"#296267")
    box(15,2,40,27,"#142a3b")
    for i,col in enumerate(("#22244a","#383375","#594e99","#965d9b","#f19289","#ffc08d")):
        box(17,4+i*3,36,3,col)
    for x,y in [(20,7),(28,6),(35,9),(48,5),(46,10)]:
        box(x,y,1,1,"#e4feff")
    for i,d in enumerate([2,1,0,0,0,0,1,2]):
        box(37+d,10+i,8-2*d,1,"#ffe8a4")
    for x in range(36):
        high=max(1,10-abs(x-6),8-abs(x-30),5-abs(x-16))
        box(x+17,21-high,1,high,"#433d75")
        box(x+17,21-high,1,1,"#8976b8")
        high=max(1,7-abs(x-2),6-abs(x-33),3-abs(x-10))
        box(x+17,22-high,1,high,"#162844")
    box(17,22,36,5,"#1f586a")
    for x,y,n in [(18,23,8),(37,22,9),(40,24,4),(32,25,6),(23,26,7),(46,26,4)]:
        box(x,y,n,1,"#6dced2")
    for x,y,a,b in [(3,14,9,3),(6,11,3,9)]:
        box(x,y,a,b,"#122c38")
    box(6,14,3,3,"#244458")
    for x,y,col in [(58,15,"#ffae83"),(63,11,"#ff797e")]:
        box(x,y,4,5,"#255565")
        box(x,y,4,4,col)
        box(x+1,y,2,1,"#ffdfbf")
    for x in (5,7,9,60,62,64):
        box(x,24,1,3,"#39877e")
    cy=oy+36*s
    c.create_text(w/2,cy+24,text="选择卡带，开始试玩",fill=INK,font=(UI,-19,"bold"))
    c.create_text(w/2,cy+55,text="右上角可试玩、导出，编辑模式使用当前源码",fill=DIM,font=(UI,-13))


class Tabs(ttk.Notebook):
    """自绘导航与原生页面共用选择状态。"""
    def __init__(self, parent, symbols):
        self.nav = tk.Frame(parent,bg=BG)
        self.nav.pack(fill="x",pady=(0,12))
        self.symbols = symbols
        self.buttons = []
        super().__init__(parent)
        self.bind("<<NotebookTabChanged>>",lambda _:self.update_nav())

    def add(self, child, text):
        idx = len(self.buttons)
        super().add(child,text=text)
        tab = tk.Frame(self.nav,bg=BG,cursor="hand2",takefocus=1)
        tab.pack(side="left",padx=(0,22))
        marker = tk.Frame(tab,bg=BG,height=2)
        marker.pack(side="bottom",fill="x",pady=(9,0))
        icon = label(tab,self.symbols[idx],fg=DIM,bg=BG,size=15,face="Segoe MDL2 Assets")
        icon.pack(side="left",padx=(3,7))
        caption = label(tab,text,fg=DIM,bg=BG,size=14,bold=True)
        caption.pack(side="left",padx=(0,3))
        self.buttons.append((icon,caption,marker))
        for widget in (tab,icon,caption,marker):
            widget.bind("<Button-1>",lambda e:self.select(idx))
            widget.bind("<Enter>",lambda e:self.update_nav(idx))
            widget.bind("<Leave>",lambda e:self.update_nav())
        tab.bind("<Return>",lambda e:self.select(idx))
        tab.bind("<FocusIn>",lambda e:self.update_nav(idx))
        tab.bind("<FocusOut>",lambda e:self.update_nav())
        self.update_nav()

    def update_nav(self, hover=None):
        current = self.index("current")
        for idx,(icon,caption,marker) in enumerate(self.buttons):
            color = MINT if idx==current else INK if idx==hover else DIM
            icon.configure(fg=color)
            caption.configure(fg=color)
            marker.configure(bg=MINT if idx==current else BG)


def plot_timings(c, rows):
    c.delete("all")
    w=c.winfo_width()
    if not rows or w<100:
        return
    items=sorted(rows,key=lambda row:row[1],reverse=True)[:4]
    limit=max(1,items[0][1])
    c.create_text(16,18,text="P95 耗时排名",anchor="w",font=(UI,-13,"bold"),fill=INK)
    c.create_text(w-16,18,text="毫秒",anchor="e",font=(UI,-12),fill=DIM)
    for i,(name,value,*_) in enumerate(items):
        y=45+i*22
        c.create_text(16,y,text=name[:17],anchor="w",font=("Segoe UI",-13),fill=SOFT)
        span=w-225
        rounded(c,151,y-4,span,8,4,SURFACE)
        rounded(c,151,y-4,max(7,span*value/limit),8,4,(MINT,"#68cdbd","#6cbadd","#9499e4")[i])
        c.create_text(w-16,y,text=f"{value:.2f}",anchor="e",font=("Consolas",-13),fill=INK)
