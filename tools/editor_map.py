"""与 phos.assets.rows 和 phos.collision.grid 共用的 ASCII 地图。"""

from pathlib import Path
from editor_files import save_file
from editor_ui import ask_fields, project_title
from editor_colors import colors as palette
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from editor_watch import shared_read

MAX_MAP_BYTES = 512 * (512 + 2)  # 允许每行以 CRLF 结束。


def load_rows(data):
    # 与 phos.assets.rows 的 getline 一致。splitlines 还会吞掉垂直制表符等地图内容。
    rows = data.decode("ascii").removesuffix("\n").split("\n")
    rows = [row.removesuffix("\r") for row in rows]
    if (not 1 <= len(rows) <= 512 or not 1 <= len(rows[0]) <= 512 or
            any(len(row) != len(rows[0]) or not row.isprintable() for row in rows)):
        raise ValueError("需要 1..512 行等宽可打印 ASCII 文本，宽度 1..512 格")
    return rows


def map_path(project, filename):
    path = Path(filename).resolve()
    if path.suffix.lower() not in (".map", ".txt") or project.resolve() not in path.parents:
        raise ValueError("请在当前卡带内选择 .map 或 .txt 地图")
    return path


class MapEditor(ttk.Frame):
    colors = {"#": "#35769a", ".": "#162339", " ": "#162339", "@": "#43cfb4",
              "*": "#efbf66", "/": "#7155b5", "\\": "#7155b5", "X": "#dc646d"}

    def __init__(self, parent, status, refresh):
        super().__init__(parent, padding=(16, 12))
        self.status, self.refresh = status, refresh
        self.project = self.path = self.original = None
        self.symbol = tk.StringVar(value="#")
        self.name = tk.StringVar()
        self.last, self.recorded = (0,0), False
        self.size = 22
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        for label, command in (("新建", self.new), ("打开", self.open), ("保存", self.save),
                               ("撤销", self.undo), ("重做", self.redo)):
            ttk.Button(bar, text=label, command=command, width=5,
                       style="Go.TButton" if label == "保存" else "TButton").pack(side="left", padx=(0, 6))
        project_title(bar, self.name, bg=palette.BG, fg=palette.DIM, bold=False).pack(
            side="left", fill="x", expand=True, padx=(8, 0))
        tools = ttk.Frame(self)
        tools.pack(fill="x", pady=12)
        ttk.Label(tools, text="画笔  ").pack(side="left")
        swatches = {}
        for ch in ("#", ".", "@", "*", "/", "\\", "X"):
            button = tk.Button(tools, text=ch, bg=self.colors[ch], fg="#102027" if ch in "@*" else "white",
                               activebackground=self.colors[ch], activeforeground="#102027" if ch in "@*" else "white",
                               highlightbackground=palette.BG, highlightcolor=palette.MINT,
                               relief="flat", bd=1, font=("Consolas", -15, "bold"), width=3,
                               cursor="hand2", command=lambda s=ch: self.symbol.set(s))
            button.pack(side="left", padx=2)
            swatches[ch] = button

        def select_brush(*_):
            for ch, button in swatches.items():
                button.configure(relief="sunken" if ch == self.symbol.get() else "flat")

        self.symbol.trace_add("write", select_brush)
        select_brush()
        ttk.Entry(tools, width=4, textvariable=self.symbol, justify="center").pack(side="left", padx=10)
        for text, delta in (("＋", 4), ("－", -4)):
            ttk.Button(tools, text=text, width=3,
                       command=lambda d=delta: self.zoom(d)).pack(side="right", padx=2)
        self.scale = ttk.Label(tools, text=f"{self.size} px / 格", style="Dim.TLabel")
        self.scale.pack(side="right", padx=(0, 8))
        view = ttk.Frame(self)
        view.pack(fill="both", expand=True)
        self.canvas = c = tk.Canvas(view, bg="#0c1421", highlightthickness=0, cursor="crosshair")
        v = ttk.Scrollbar(view, orient="vertical", command=c.yview)
        h = ttk.Scrollbar(view, orient="horizontal", command=c.xview)
        def scroll(bar, a, b):
            bar.set(a, b)
            self.render_view()
        c.configure(xscrollcommand=lambda a,b: scroll(h,a,b),
                    yscrollcommand=lambda a,b: scroll(v,a,b))
        c.bind("<Configure>", lambda e: self.render_view())
        view.columnconfigure(0, weight=1)
        view.rowconfigure(0, weight=1)
        c.grid(row=0, column=0, sticky="nsew")
        h.grid(row=1, column=0, sticky="ew")
        v.grid(row=0, column=1, sticky="ns")
        for button in (1, 3):
            c.bind(f"<Button-{button}>", lambda e, b=button: self.paint(e, b, True))
            c.bind(f"<B{button}-Motion>", lambda e, b=button: self.paint(e, b, False))
        c.bind("<MouseWheel>", lambda e: c.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.help = ttk.Label(self, style="Dim.TLabel")
        self.help.pack(side="bottom", before=view, anchor="w", pady=(10, 0))
        self.shortcut_hint("Ctrl+S")
        self.reset()

    def shortcut_hint(self, save):
        self.help.configure(text=f"左键连续绘制    右键擦除    自定义画笔可输入单个 ASCII 字符    {save} 保存")

    def reset(self, cols=28, rows=16, path=None):
        data = shared_read(path, MAX_MAP_BYTES) if path else None
        lines = load_rows(data) if path else ["." * cols] * rows
        self.original, self.path = data, path
        self.rows = lines
        self.saved = lines.copy()
        self.past, self.future = [], []
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)
        self.redraw()

    def confirm(self):
        if self.rows == self.saved:
            return True
        choice = messagebox.askyesnocancel("地图未保存", "先保存当前地图吗？")
        return self.save() if choice else choice is False

    def new(self):
        if not self.confirm():
            return
        size = ask_fields(self, "新建地图", "宽度和高度均可设置为 1 到 512 格。",
                          [("宽度（格）", (28, 1, 512)), ("高度（格）", (16, 1, 512))], "创建地图")
        if size:
            self.reset(*map(int, size))

    def open(self, path=None):
        if not self.project or not self.confirm():
            return False
        filename = path or filedialog.askopenfilename(initialdir=self.project,
                                                       filetypes=[("字符地图", "*.map *.txt")])
        if filename:
            try:
                self.reset(path=map_path(self.project, filename))
                return True
            except (OSError, ValueError) as err:
                messagebox.showerror("无法打开", str(err))
        return False

    def save(self):
        if not self.project:
            return False
        name = self.path or filedialog.asksaveasfilename(initialdir=self.project, initialfile="level.map",
                    defaultextension=".map", filetypes=[("字符地图", "*.map *.txt")])
        if not name:
            return False
        try:
            path = map_path(self.project, name)
            if self.path and path != self.path:
                raise ValueError("文件在外部已改变，请重新打开")
            original = self.original
            if not self.path and path.exists():
                original = shared_read(path, MAX_MAP_BYTES)
            data = ("\n".join(self.rows) + "\n").encode("ascii")
            save_file(self.project, path, original, data)
            self.original, self.path, self.saved = data, path, self.rows.copy()
            self.caption()
            self.refresh()
            self.status("已保存    " + str(path.relative_to(self.project)))
            return True
        except (OSError, ValueError) as err:
            messagebox.showerror("保存失败", str(err))
            return False

    def caption(self):
        file = self.path.name if self.path else "新地图"
        mark = " •" if self.rows != self.saved else ""
        self.name.set(f"{file}{mark}     {len(self.rows[0])} × {len(self.rows)}")

    def zoom(self, delta):
        self.size = max(6, min(42, self.size + delta))
        self.scale.configure(text=f"{self.size} px / 格")
        self.redraw()

    def redraw(self):
        # 大地图也只绘制可见单元格。拖动滚动条后由同一视图回调重绘。
        c = self.canvas
        c.configure(scrollregion=(0, 0, len(self.rows[0])*self.size, len(self.rows)*self.size))
        self.caption()
        self.render_view()

    def render_view(self):
        c, s = self.canvas, self.size
        c.delete("all")
        x0, y0 = max(0, int(c.canvasx(0)//s)), max(0, int(c.canvasy(0)//s))
        for y in range(y0, min(len(self.rows), y0+c.winfo_height()//s+2)):
            for x in range(x0, min(len(self.rows[y]), x0+c.winfo_width()//s+2)):
                self.tile(x, y)

    def tile(self, x, y):
        c, s = self.canvas, self.size
        ch = self.rows[y][x]
        tag = f"t{x}-{y}"
        c.delete(tag)
        c.create_rectangle(x*s, y*s, (x+1)*s, (y+1)*s, fill=self.colors.get(ch, "#405372"),
                           outline="#243650", tags=tag)
        if ch not in ". " and s >= 12:
            c.create_text(x*s+s/2, y*s+s/2, text=ch, fill="white", tags=tag,
                          font=("Consolas", -int(s*.7), "bold"))

    def paint(self, event, button, start):
        if not self.project:
            return
        s = self.size
        x, y = int(self.canvas.canvasx(event.x)//s), int(self.canvas.canvasy(event.y)//s)
        ch = "." if button == 3 else self.symbol.get()
        if len(ch) != 1 or not ch.isascii() or not ch.isprintable():
            self.status("画笔需要一个可打印的 ASCII 字符")
            return
        if start:
            self.last = x, y
            self.recorded = False
        if not (0 <= y < len(self.rows) and 0 <= x < len(self.rows[0])):
            return
        u, v = self.last
        steps = max(abs(x-u), abs(y-v), 1)
        for n in range(steps+1):
            i, j = round(u+(x-u)*n/steps), round(v+(y-v)*n/steps)
            if not (0 <= j < len(self.rows) and 0 <= i < len(self.rows[0])):
                continue
            line = self.rows[j]
            if line[i] == ch:
                continue
            if not self.recorded:
                self.past = self.past[-49:] + [self.rows.copy()]
                self.future.clear()
                self.recorded = True
            self.rows[j] = line[:i] + ch + line[i+1:]
            self.tile(i, j)
        self.last = x, y
        self.caption()

    def undo(self):
        if self.past:
            self.future.append(self.rows)
            self.rows = self.past.pop()
            self.redraw()

    def redo(self):
        if self.future:
            self.past.append(self.rows)
            self.rows = self.future.pop()
            self.redraw()
