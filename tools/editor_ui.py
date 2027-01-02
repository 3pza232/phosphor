"""PHOSPHOR 桌面组件。所有装饰只在窗口尺寸、焦点或数据改变时重绘。"""

import re
import tkinter as tk
from tkinter import font, ttk

from editor_art import box, indicator, pixel_icon, rounded
from editor_colors import colors as palette

UI, MONO = "Microsoft YaHei UI", "Cascadia Mono"


def focused_widget(widget):
    """下拉列表由 Tcl 创建，持有焦点时没有对应的 tkinter 对象。"""
    try:
        return widget.focus_get()
    except KeyError:
        return None


def work_area(widget, x, y):
    """返回光标所在显示器的可用区域，保留副屏负坐标。"""
    import ctypes as ct
    from ctypes import wintypes as wt

    class Monitor(ct.Structure):
        _fields_ = [("size", wt.DWORD), ("screen", wt.RECT), ("work", wt.RECT), ("flags", wt.DWORD)]

    try:
        user = ct.WinDLL("user32")
        user.MonitorFromPoint.argtypes = (wt.POINT, wt.DWORD)
        user.MonitorFromPoint.restype = wt.HANDLE
        user.GetMonitorInfoW.argtypes = (wt.HANDLE, ct.POINTER(Monitor))
        info = Monitor(ct.sizeof(Monitor))
        if user.GetMonitorInfoW(user.MonitorFromPoint(wt.POINT(x, y), 2), ct.byref(info)):
            box = info.work
            return box.left, box.top, box.right, box.bottom
    except (OSError, AttributeError):
        pass
    return 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight()


def position(win, parent, *, size=None, cursor=None):
    win.update_idletasks()
    w, h = size or (win.winfo_reqwidth(), win.winfo_reqheight())
    x, y = cursor or (parent.winfo_rootx() + parent.winfo_width() // 2,
                      parent.winfo_rooty() + parent.winfo_height() // 2)
    left, top, right, bottom = work_area(parent, x, y)
    pad = 6 if cursor else 32
    w, h = min(w, right-left-12), min(h, bottom-top-pad-12)
    if not cursor:
        x, y = x-w//2, y-h//2
    x = max(left+6, min(x, right-w-6))
    y = max(top+pad, min(y, bottom-h-6))
    win.geometry(f"{w}x{h}+{x}+{y}")


class FormBody(ttk.Frame):
    """只有内容超高时才滚动。操作栏留在外部，焦点落到屏外时自动跟随。"""

    def __init__(self, parent, *, gutter=0):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, bg=palette.BG, highlightthickness=0, width=1, height=1)
        self.canvas.pack(fill="both", expand=True, padx=(0, gutter))
        self.body = ttk.Frame(self.canvas)
        self.item = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.scroll = ttk.Scrollbar(self, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.canvas.bind("<Configure>", self.layout)
        self.body.bind("<Configure>", self.layout)
        parent.winfo_toplevel().bind("<MouseWheel>", self.wheel, add="+")
        parent.winfo_toplevel().bind("<FocusIn>", self.reveal, add="+")

    def layout(self, event):
        canvas = self.canvas
        width, height = canvas.winfo_width(), self.body.winfo_reqheight()
        if height > canvas.winfo_height():
            if not self.scroll.winfo_manager():
                self.scroll.place(relx=1, anchor="ne", relheight=1)
        elif self.scroll.winfo_manager():
            self.scroll.place_forget()
        canvas.itemconfigure(self.item, width=width)
        canvas.configure(scrollregion=(0, 0, width, height))

    def wheel(self, event):
        if self.scroll.winfo_manager() and not isinstance(event.widget, (ttk.Combobox, ttk.Spinbox)):
            self.canvas.yview_scroll(-int(event.delta / 120), "units")

    def reveal(self, event):
        if not self.scroll.winfo_manager() or not str(event.widget).startswith(str(self.body)+"."):
            return
        y = event.widget.winfo_rooty() - self.body.winfo_rooty()
        top = self.canvas.canvasy(0)
        bottom = y + event.widget.winfo_height() - self.canvas.winfo_height()
        if y < top or bottom > top:
            offset = y - 6 if y < top else bottom + 6
            self.canvas.yview_moveto(offset / max(1, self.body.winfo_height()))


def ask_fields(parent, title, prompt, fields, confirm, *, required=None):
    """小型模态表单。取消始终返回 None，破坏性操作须完整输入指定名称。"""
    win = tk.Toplevel(parent, bg=palette.BG)
    win.withdraw()
    win.title("PHOSPHOR    /    " + title)
    win.transient(parent.winfo_toplevel())
    win.resizable(False, False)
    header = tk.Frame(win, bg=palette.PANEL, padx=20, pady=14)
    header.pack(fill="x")
    label(header, title, size=17, bold=True, fg=palette.FAIL if required else palette.INK).pack(anchor="w")
    surface = FormBody(win)
    surface.pack(fill="both", expand=True)
    pane = surface.body
    pane.configure(padding=(20, 16))
    pane.columnconfigure(1, weight=1)
    ttk.Label(pane, text=prompt, wraplength=420, justify="left", style="Dim.TLabel").grid(
        row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
    values, inputs = [], []
    for row, (caption, default) in enumerate(fields, 1):
        ttk.Label(pane, text=caption).grid(row=row, column=0, sticky="w", padx=(0, 16))
        var = tk.StringVar(win)
        if isinstance(default, tuple):
            initial, low, high = default
            var.set(initial)
            field = ttk.Spinbox(pane, textvariable=var, from_=low, to=high)
        else:
            var.set(default)
            field = ttk.Entry(pane, textvariable=var)
        field.grid(row=row, column=1, sticky="ew", pady=4)
        values.append(var)
        inputs.append(field)
    result = None

    def submit(event=None):
        nonlocal result
        if not accept.instate(["disabled"]):
            result = [value.get() for value in values]
            win.destroy()

    def validate(*_):
        for value, (_, default) in zip(values, fields):
            text = value.get()
            valid = text == required if required is not None else bool(text.strip())
            if isinstance(default, tuple):
                _, low, high = default
                valid = text.isdecimal() and len(text) <= len(str(high)) and low <= int(text) <= high
            if not valid:
                accept.state(["disabled"])
                return
        accept.state(["!disabled"])

    actions = ttk.Frame(win, padding=(20, 12, 20, 16))
    actions.pack(side="bottom", before=surface, fill="x")
    tk.Frame(win, height=1, bg=palette.EDGE).pack(side="bottom", before=surface, fill="x")
    accept = ttk.Button(actions, text=confirm, command=submit, style="TButton" if required else "Go.TButton")
    accept.pack(side="right")
    ttk.Button(actions, text="取消", command=win.destroy).pack(side="right", padx=8)
    for value in values:
        value.trace_add("write", validate)
    validate()
    win.bind("<Escape>", lambda e: win.destroy())
    for field in inputs:
        field.bind("<Return>", submit)
    win.update_idletasks()
    position(win, parent, size=(464, header.winfo_reqheight() + pane.winfo_reqheight() + actions.winfo_reqheight() + 2))
    win.deiconify()
    win.grab_set()
    inputs[0].focus_set()
    inputs[0].selection_range(0, "end")
    parent.wait_window(win)
    return result


def form_columns(form, labels, auxiliary):
    """用所有模式的文字测量两侧列，剩余空间只分给控件。"""
    face = font.Font(form, family=UI, size=-14)
    form.columnconfigure(0, minsize=max(map(face.measure, labels)) + 20)
    form.columnconfigure(1, weight=1)
    form.columnconfigure(2, minsize=max(map(face.measure, auxiliary)) + 48)


class Combo(ttk.Combobox):
    """保留 Tk 的键盘、滚轮及选择行为，弹出时同步缓存的 Tcl 列表。"""

    def __init__(self, parent, **options):
        options.setdefault("font", (UI, -14))
        super().__init__(parent, postcommand=self._style_popup, **options)

    def _style_popup(self):
        # Tk 的弹层不是 tkinter 子控件，主题切换时遍历 winfo_children 无法触及。
        call = self.tk.call
        popup = str(call("ttk::combobox::PopdownWindow", self))
        entries = popup + ".f.l"
        if call("winfo", "exists", entries):
            call(popup, "configure", "-background", palette.BORDER)
            call("grid", "configure", popup + ".f", "-padx", 1, "-pady", 1)
            call(entries, "configure", "-font", self["font"], "-relief", "flat",
                 "-borderwidth", 7, "-highlightthickness", 0, "-selectborderwidth", 0,
                 "-background", palette.PANEL, "-foreground", palette.INK,
                 "-selectbackground", palette.SELECT, "-selectforeground", palette.INK)


def _indicators(root, style):
    # Tk 的样式元素不可重定义，按主题在当前解释器里各缓存一套。
    if not hasattr(root, "_indicators"):
        root._indicators = {}
    for name in ("Checkbutton", "Radiobutton"):
        kind = "T" + name
        element = f"Phos.{palette.mode}.{name}.indicator"
        if element not in root._indicators:
            radio = name == "Radiobutton"
            normal = indicator(root, radio, palette.SURFACE, palette.DIM)
            hover = indicator(root, radio, palette.HOVER, palette.MINT)
            checked = indicator(root, radio, palette.SIGNAL, palette.SIGNAL, palette.PRIMARY)
            muted = indicator(root, radio, palette.DIM, palette.DIM, palette.BG)
            root._indicators[element] = normal, hover, checked, muted
            style.element_create(element, "image", normal, ("selected", "disabled", muted),
                                 ("selected", checked), ("active", hover), ("focus", hover))
        style.layout(kind, [
            (element, {"side": "left", "sticky": ""}),
            (name + ".focus", {"side": "left", "sticky": "w",
                               "children": [(name + ".label", {"sticky": "nswe"})]}),
        ])
        style.configure(kind, focuscolor=palette.MINT)
        style.map(kind, background=[("active", palette.BG)])


def theme(root):
    root.configure(bg=palette.BG)
    for kind in ("TEntry", "TSpinbox"):
        root.option_add(f"*{kind}.font", (UI, -14))
    root.option_add("*TCombobox*Listbox.background", palette.PANEL)
    root.option_add("*TCombobox*Listbox.foreground", palette.INK)
    for option, value in (("selectBackground", palette.SELECT), ("selectForeground", palette.INK),
                          ("inactiveSelectBackground", palette.ACTIVE), ("insertBackground", palette.MINT)):
        root.option_add("*" + option, value)
    style = ttk.Style(root)
    if style.theme_use() != 'clam':
        style.theme_use('clam')
    style.configure(
        ".",
        background=palette.BG,
        foreground=palette.INK,
        fieldbackground=palette.SURFACE,
        borderwidth=0,
        font=(UI, -14),
        bordercolor=palette.EDGE,
        lightcolor=palette.EDGE,
        darkcolor=palette.EDGE,
    )
    style.map(".", foreground=[("disabled", palette.DIM)],
              background=[("disabled", palette.BG), ("active", palette.HOVER)])
    style.configure("Title.TLabel", font=(UI, -22, "bold"))
    style.configure("Logo.TLabel", foreground=palette.MINT, font=("Segoe UI", -19, "bold"))
    style.configure("Dim.TLabel", foreground=palette.DIM, font=(UI, -13))
    style.configure(
        "TButton", background=palette.SURFACE, padding=(12, 8), relief="flat", bordercolor=palette.BORDER,
        focuscolor=palette.MINT, anchor="center"
    )
    style.map("TButton", background=[("disabled", palette.ALT), ("pressed", palette.SELECT),
                                     ("active", palette.HOVER)],
              bordercolor=[("disabled", palette.EDGE), ("focus", palette.MINT), ("active", palette.DIM)],
              lightcolor=[("pressed", palette.SELECT)], darkcolor=[("pressed", palette.SELECT)])
    style.configure(
        "Go.TButton", background=palette.SIGNAL, foreground=palette.PRIMARY, focuscolor=palette.PRIMARY, font=(UI, -14, "bold")
    )
    style.map("Go.TButton", bordercolor=[("disabled", palette.EDGE), ("focus", palette.INK)],
              background=[("disabled", palette.ALT), ("pressed", palette.HOT), ("active", palette.HOT)],
              lightcolor=[("disabled", palette.ALT), ("pressed", palette.HOT)],
              darkcolor=[("disabled", palette.ALT), ("pressed", palette.HOT)])
    style.layout("TNotebook", [("Notebook.client", {"sticky": "nswe"})])
    style.configure("TNotebook", borderwidth=0, background=palette.BG, lightcolor=palette.BG, darkcolor=palette.BG)
    style.layout("TNotebook.Tab", [])
    # clam 默认会在按下箭头、只读或获得焦点时混入系统的灰白色与蓝色。
    for kind in ("TEntry", "TCombobox", "TSpinbox"):
        style.configure(kind, padding=(10, 7), insertcolor=palette.INK, foreground=palette.INK,
                        fieldbackground=palette.SURFACE, background=palette.SURFACE,
                        lightcolor=palette.SURFACE, darkcolor=palette.SURFACE,
                        bordercolor=palette.BORDER, arrowcolor=palette.SOFT,
                        selectbackground=palette.SELECT, selectforeground=palette.INK)
        style.map(kind, fieldbackground=[("disabled", palette.ALT), ("readonly", palette.SURFACE)],
                  foreground=[("disabled", palette.DIM), ("readonly", palette.INK)],
                  background=[("disabled", palette.ALT), ("pressed", palette.SELECT),
                              ("active", palette.HOVER), ("readonly", palette.SURFACE)],
                  lightcolor=[("focus", palette.SURFACE)], darkcolor=[("focus", palette.SURFACE)],
                  arrowcolor=[("disabled", palette.DIM), ("active", palette.MINT)],
                  selectbackground=[("readonly", palette.SELECT)], selectforeground=[("readonly", palette.INK)],
                  bordercolor=[("disabled", palette.EDGE), ("focus", palette.MINT), ("active", palette.DIM)])
    style.configure("TCombobox", arrowsize=15)
    style.configure("TSpinbox", arrowsize=15)
    style.configure("ComboboxPopdownFrame", background=palette.PANEL, bordercolor=palette.BORDER,
                    lightcolor=palette.PANEL, darkcolor=palette.PANEL, borderwidth=1, relief="flat")
    style.configure("Key.TEntry", padding=(8, 5), font=(MONO, -13))
    style.map("Key.TEntry", fieldbackground=[("focus", palette.ACTIVE), ("readonly", palette.PANEL)])
    style.configure("Compact.TButton", padding=(8, 5))
    style.configure("Go.TButton", bordercolor=palette.SIGNAL, lightcolor=palette.SIGNAL, darkcolor=palette.SIGNAL)
    style.configure("Form.TLabel", foreground=palette.SOFT, font=(UI, -14))
    for axis in ("Vertical", "Horizontal"):
        style.layout(
            axis + ".TScrollbar",
            [
                (
                    axis + ".Scrollbar.trough",
                    {
                        "sticky": "nswe",
                        "children": [(axis + ".Scrollbar.thumb", {"sticky": "nswe", "expand": True})],
                    },
                )
            ],
        )
        style.configure(
            axis + ".TScrollbar",
            gripcount=0,
            arrowsize=7,
            background=palette.SCROLL,
            troughcolor=palette.PANEL,
            bordercolor=palette.PANEL,
            lightcolor=palette.PANEL,
            darkcolor=palette.PANEL,
        )
        style.map(axis + ".TScrollbar", background=[("active", palette.DIM)])
    _indicators(root, style)
    style.configure(
        "Treeview",
        background=palette.PANEL,
        fieldbackground=palette.PANEL,
        foreground=palette.SOFT,
        rowheight=34,
        borderwidth=0,
        font=(UI, -13),
    )
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.map("Treeview", background=[("selected", palette.SELECT)], foreground=[("selected", palette.MINT)])
    style.configure(
        "Treeview.Heading",
        background=palette.ALT,
        foreground=palette.DIM,
        padding=(8, 9),
        borderwidth=0,
        font=(UI, -12, "bold"),
    )
    style.map("Treeview.Heading", background=[("active", palette.SURFACE)])
    # Tk 的数据单元格自带少量文字留白，独立设置表头和单元格，避免给数据补空格。
    for name in ("Report", "Projects"):
        style.configure(name + ".Treeview.Cell", padding=(10, 0))
        style.configure(name + ".Treeview.Heading", padding=(14, 10))
    style.configure("Projects.Treeview", rowheight=48, font=(UI, -14))
    style.configure("Projects.Treeview.Heading", anchor="w", padding=(14, 11))


def label(parent, text="", *, size=13, fg=None, bg=None, bold=False, face=UI, **options):
    return tk.Label(
        parent,
        text=text,
        bg=bg or palette.PANEL,
        fg=fg or palette.SOFT,
        font=(face, -size, "bold" if bold else "normal"),
        bd=0,
        padx=0,
        pady=0,
        anchor="w",
        **options,
    )


def fit_tail(face, text, width, *, middle=False):
    """路径保留末尾，项目名同时保留开头与区分版本的后缀。"""
    if face.measure(text) <= width:
        return text

    def clipped(count):
        head = (count + 1) // 2 if middle else 0
        return text[:head] + "…" + text[len(text) - count + head:]

    low, high = 0, len(text)
    while low + 1 < high:
        mid = (low + high) // 2
        if face.measure(clipped(mid)) <= width:
            low = mid
        else:
            high = mid
    return clipped(low)


def project_title(parent, name, *, bold=True, **options):
    title = label(parent, width=1, bold=bold, **options)
    face = font.Font(title, font=title["font"])

    def resize(*_):
        title.configure(text=fit_tail(face, name.get(), title.winfo_width(), middle=True))

    name.trace_add("write", resize)
    title.bind("<Map>", resize)
    title.bind("<Configure>", resize)
    return title


class Action(tk.Canvas):
    def __init__(self, parent, title, command, width, symbol="", primary=False, bg=None, height=38):
        super().__init__(
            parent,
            width=width,
            height=height,
            highlightthickness=0,
            bd=0,
            bg=bg or palette.BG,
            cursor="hand2",
            takefocus=1,
        )
        self.title, self.command, self.symbol = title, command, symbol
        self.primary, self.hover = primary, False
        self.skins = {}
        self.bind("<Enter>", lambda e: self.over(True))
        self.bind("<ButtonPress-1>", lambda e: self.focus_set())
        self.bind("<Leave>", lambda e: self.over(False))
        self.bind("<FocusIn>", lambda e: self.paint())
        self.bind("<FocusOut>", lambda e: self.paint())
        self.bind(
            "<ButtonRelease-1>",
            lambda e: command()
            if 0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height()
            else None,
        )
        for key in ("<Return>", "<space>"):
            self.bind(key, lambda e: command())
        self.paint()

    def over(self, hover):
        self.hover = hover
        self.paint()

    def rename(self, text, symbol):
        self.title, self.symbol = text, symbol
        self.paint()

    def paint(self):
        self.delete("all")
        w, h = int(self["width"]), int(self["height"])
        fill = (
            (palette.HOT if self.hover else palette.SIGNAL)
            if self.primary
            else (palette.HOVER if self.hover else palette.SURFACE)
        )
        fg = palette.PRIMARY if self.primary else palette.INK
        edge = palette.INK if focused_widget(self) == self else fill if self.primary else palette.BORDER
        if (fill, edge) not in self.skins:
            self.skins[fill, edge] = rounded(self, w, h, fill, edge)
        self.create_image(0, 0, anchor="nw", image=self.skins[fill, edge])
        if self.symbol:
            self.create_text(21, h / 2, text=self.symbol, fill=fg, font=("Segoe MDL2 Assets", -15))
        self.create_text(
            w / 2 + (10 if self.symbol else 0), h / 2 - 1, text=self.title, fill=fg, font=(UI, -13, "bold")
        )


class ScrollRows(tk.Canvas):
    """文件动态列表只绘制可见行。"""

    def __init__(self, parent, callback):
        super().__init__(
            parent, width=1, height=1, highlightthickness=0, bd=0, bg=palette.PANEL, cursor="hand2", takefocus=1
        )
        self.callback = callback
        self.rows, self.selected, self.hover = [], -1, -1
        self.count = 1
        self.pitch, self.top = 65, 0
        self.bind("<Configure>", lambda e: self.scroll(0))
        self.bind("<Motion>", lambda e: self.point(e.y))
        self.bind("<Leave>", lambda e: self.point(-1))
        self.bind("<Button-1>", self.click)
        self.bind("<Double-1>", lambda e: self.pick(self.top + e.y // self.pitch))
        self.bind("<MouseWheel>", lambda e: self.scroll(-int(e.delta / 120)))
        for key, delta in (("Up", -1), ("Down", 1)):
            self.bind("<" + key + ">", lambda e, d=delta: self.move(d))
        self.bind("<Return>", lambda e: self.pick(self.selected))

    def populate(self, rows, selected=-1, reset=False):
        self.rows, self.selected = rows, selected
        if reset:
            self.top = 0
        self.scroll(0)

    def scroll(self, delta):
        self.count = max(1, self.winfo_height() // self.pitch)
        self.top = max(0, min(self.top + delta, len(self.rows) - self.count))
        self.paint()

    def point(self, y):
        row = -1 if y < 0 else self.top + y // self.pitch
        if row != self.hover:
            self.hover = row
            self.paint()

    def click(self, event):
        self.focus_set()
        index = self.top + event.y // self.pitch
        if 0 <= index < len(self.rows):
            self.selection_set(index)

    def move(self, delta):
        if self.rows:
            self.selection_set(max(0, min(self.selected + delta, len(self.rows) - 1)))

    def pick(self, i):
        if 0 <= i < len(self.rows):
            self.selection_set(i)
            self.callback(i)

    def selection_set(self, i):
        self.selected = i
        self.top = max(0, min(i, max(self.top, i - self.count + 1)))
        self.paint()

    def curselection(self):
        return (self.selected,) if 0 <= self.selected < len(self.rows) else ()

    def paint(self):
        raise NotImplementedError


class Rows(ScrollRows):
    def __init__(self, parent, callback):
        super().__init__(parent, callback)
        self.title_face = font.Font(self, family=UI, size=-14, weight="bold")
        self.subtitle_face = font.Font(self, family=UI, size=-12)

    def paint(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20:
            return
        if not self.rows:
            y = max(36, h // 3)
            self.create_text(w / 2, y, text="\ue81c", fill=palette.DIM, font=("Segoe MDL2 Assets", -32))
            self.create_text(w / 2, y + 41, text="暂无文件变更", fill=palette.SOFT, font=(UI, -14, "bold"))
            self.create_text(w / 2, y + 68, text="保存文件后，变更会显示在这里", fill=palette.DIM, font=(UI, -12))
            return
        for idx in range(self.top, min(len(self.rows), self.top + self.count)):
            y = (idx - self.top) * self.pitch
            active = idx == self.selected
            if active or idx == self.hover:
                box(self, 7, y + 1, w - 14, self.pitch - 3, palette.SELECT if active else palette.SURFACE)
            stamp, event = self.rows[idx]
            kind = event.action
            color = {"新增": palette.MINT, "修改": palette.INFO, "删除": palette.FAIL}.get(kind, palette.DIM)
            suffix = event.name.suffix.lower()
            tag, ink = {
                ".lua": ("λ", palette.KEY),
                ".png": ("▧", palette.MINT),
                ".map": ("▦", palette.WARN),
                ".wav": ("♪", palette.FAIL),
            }.get(suffix, ("≡", palette.SOFT))
            self.create_text(32, y + 31, text=tag, font=("Segoe UI", -18, "bold"), fill=ink)
            title = fit_tail(self.title_face, event.name.name, w - 114, middle=True)
            project = fit_tail(self.subtitle_face, event.project.name, w - 140, middle=True)
            self.create_text(55, y + 21, anchor="w", text=title, fill=palette.INK, font=self.title_face)
            self.create_text(w - 18, y + 21, anchor="e", text=kind, fill=color, font=(UI, -12))
            self.create_text(55, y + 43, anchor="w", text=project, fill=palette.DIM, font=self.subtitle_face)
            self.create_text(w - 18, y + 43, anchor="e", text=stamp, fill=palette.DIM, font=("Consolas", -12))
            self.create_line(59, y + 64, w - 18, y + 64, fill=palette.EDGE)
        if len(self.rows) > self.count:
            size = h * self.count / len(self.rows)
            pos = h * self.top / len(self.rows)
            self.create_rectangle(w - 4, pos, w - 1, pos + size, fill=palette.SCROLL, width=0)


class ProjectTree(ttk.Treeview):
    """按文件路径和 Git 标记增量更新。内容变化不应重建节点、折叠目录或抢走选择。"""

    def __init__(self, parent):
        super().__init__(parent, show="tree", columns=("git",), selectmode="browse")
        self.column("#0", width=191, minwidth=80)
        self.column("git", width=36, anchor="center", stretch=False)
        for key, color in (("new", palette.MINT), ("change", palette.WARN), ("deleted", palette.FAIL)):
            self.tag_configure(key, foreground=color)
        self.icons = {kind: pixel_icon(self, kind) for kind in ("folder", ".lua", ".map", "file")}
        self.visible = {}

    def reset(self):
        self.delete(*self.get_children())
        self.visible.clear()

    def sync(self, entries, changes):
        # Tk 节点名区分大小写，即使 Windows Path 判断两个名称相同。
        files = {p.as_posix(): changes.get(p, "") for p in entries}
        for path in changes.keys() - entries.keys():
            if path.parts and not path.anchor and ".." not in path.parts:
                files[path.as_posix()] = changes[path]
        if files == self.visible:
            return
        # 先插入新路径，避免同一目录内重命名时删除又重建父节点。
        for name in sorted(files.keys() - self.visible.keys()):
            parent = ""
            parts = name.split("/")
            for part in parts:
                key = parent + "/" + part if parent else part
                if not self.exists(key):
                    self.insert(parent, "end", iid=key, text=part, open=len(parts) < 3, image=self.icons["folder"])
                parent = key

        for name, status in files.items():
            if status == self.visible.get(name):
                continue
            if "D" in status:
                tag = "deleted"
            elif status in ("??", "A"):
                tag = "new"
            else:
                tag = "change" if status else ""
            kind = "." + name.rpartition(".")[2].lower()
            self.item(name, values=(status,), tags=(tag,), image=self.icons.get(kind, self.icons["file"]))

        for key in self.visible.keys() - files.keys():
            # 文件变成目录，或已被另一条删除路径连同空父目录一起清理。
            if not self.exists(key):
                continue
            if self.get_children(key):
                self.item(key, values=("",), tags=(), image=self.icons["folder"])
                continue
            while key and key not in files and not self.get_children(key):
                self.delete(key)
                key = key.rpartition("/")[0]
        self.visible = files


class SourceView(tk.Frame):
    """只读源码与跟随差异。导航只定位已保存的文本，不重新读取项目。"""

    hunk = re.compile(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
    tokens = re.compile(
        r"(?P<comment>--[^\n]*)|(?P<literal>\"[^\"\n]*\"|'[^'\n]*')|"
        r"(?P<key>\b(?:and|break|do|else|elseif|end|false|for|function|if|in|local|nil|not|or|repeat|return|then|true|until|while)\b)|"
        r"(?P<api>\bphos(?:\.\w+)*)"
    )

    def __init__(self, parent, pin, *, editable=False):
        super().__init__(parent, bg=palette.PANEL)
        self.pin = pin
        self.hunks = []
        self.index = 0
        self.editable = editable
        if not editable:
            self.make_diff_bar()

        self.content = tk.Frame(self, bg=palette.PANEL)
        self.content.pack(fill="both", expand=True)
        self.numbers = {}
        self.gutter = tk.Canvas(self.content, bg=palette.DEEP, bd=0, highlightthickness=0)
        self.body = body = tk.Text(
            self.content, bg=palette.PANEL, fg=palette.INK, font=("Consolas", -15), relief="flat", padx=15, pady=12,
            height=6, width=30, state="disabled", wrap="none", spacing1=3,
        )
        horizontal = ttk.Scrollbar(self.content, orient="horizontal", command=body.xview)
        self.vertical = ttk.Scrollbar(self.content, command=body.yview)
        horizontal.pack(side="bottom", fill="x")
        self.vertical.pack(side="right", fill="y")
        for scroll in (horizontal, self.vertical):
            scroll.bind("<ButtonPress-1>", pin, add="+")
        body.configure(xscrollcommand=horizontal.set, yscrollcommand=self.scrolled)
        self.gutter.bind("<Configure>", self.draw_numbers)
        self.gutter.bind("<MouseWheel>", lambda e: body.event_generate("<MouseWheel>", delta=e.delta))
        body.pack(fill="both", expand=True)
        for gesture in ("<ButtonPress-1>", "<KeyPress>", "<MouseWheel>"):
            body.bind(gesture, pin, add="+")
        if not editable:
            body.bind("<F7>", lambda _: self.jump(1))
            body.bind("<Shift-F7>", lambda _: self.jump(-1))
        for tag, color in (("comment", palette.COMMENT), ("literal", palette.LITERAL), ("key", palette.KEY), ("api", palette.MINT)):
            body.tag_configure(tag, foreground=color)
        for tag, fg, bg in (("+", palette.MINT, palette.PLUS), ("-", palette.FAIL, palette.MINUS),
                            ("@", palette.INFO, palette.HUNK)):
            body.tag_configure(tag, foreground=fg, background=bg)
        body.tag_configure("current", foreground=palette.INK, background=palette.SELECT)
        body.tag_configure("file", foreground=palette.SOFT, font=(UI, -13, "bold"))
        body.tag_raise("sel")

    def make_diff_bar(self):
        bar = self.bar = tk.Frame(self, bg=palette.BG)
        self.count = label(bar, bg=palette.BG, fg=palette.INK, bold=True)
        self.count.pack(side="left", padx=(16, 12))
        self.added = label(bar, bg=palette.BG, fg=palette.MINT, face=MONO)
        self.removed = label(bar, bg=palette.BG, fg=palette.FAIL, face=MONO)
        self.added.pack(side="left")
        self.removed.pack(side="left", padx=12)
        self.next_btn = Action(bar, "下一处", lambda: self.jump(1), 96, "\ue70d", height=30)
        self.prev_btn = Action(bar, "上一处", lambda: self.jump(-1), 96, "\ue70e", height=30)
        self.next_btn.pack(side="right", padx=(0, 16), pady=10)
        self.prev_btn.pack(side="right", padx=8)

    def scrolled(self, first, last):
        self.vertical.set(first, last)
        self.draw_numbers()

    def draw_numbers(self, event=None):
        # 只查询视口内的行。独立侧栏不影响复制，中文字体回退时也按实际行高对齐。
        if not self.gutter.winfo_manager():
            return
        self.gutter.delete("all")
        n = int(self.body.index("@0,0").split(".")[0])
        while info := self.body.dlineinfo(f"{n}.0"):
            if self.hunks and n == 1:
                for x, caption in ((43, "原版"), (94, "新版")):
                    self.gutter.create_text(x, info[1] + info[3] // 2 + 1, text=caption,
                                            anchor="e", font=(UI, -12), fill=palette.DIM)
                n += 1
                continue
            if self.hunks:
                value = self.numbers.get(n)
            else:
                value = str(n) if self.editable else str(n - 2) if n > 2 else ""
            if value:
                self.gutter.create_text(self.gutter.winfo_width() - 10, info[1] + info[3] // 2 + 1,
                                        text=value, anchor="e", font=("Consolas", -13), fill=palette.DIM)
            n += 1

    def jump(self, offset):
        if self.hunks:
            self.pin()
            self.index = (self.index + offset) % len(self.hunks)
            self.body.xview_moveto(0)
            self.body.yview(self.hunks[self.index])
            self.highlight()
        return "break"

    def highlight(self):
        start = self.hunks[self.index]
        self.body.tag_remove("current", "1.0", "end")
        self.body.tag_add("current", start, f"{start} lineend+1c")
        # 按统一差异头里的行号定位，跳过区段开头未改动的上下文。
        lines = self.body.get(start, f"{start} +5lines").split("\n")
        match = self.hunk.match(lines[0])
        location = ""
        if match:
            for offset, text in enumerate(lines[1:]):
                if text.startswith(("+", "-")):
                    side, line = ("原", match[1]) if text.startswith("-") else ("新", match[2])
                    location = f"    ·    {side}版第 {int(line) + offset} 行"
                    break
        suffix = "    ·    已截断" if self.truncated else ""
        self.count.configure(text=f"变更区段    {self.index + 1} / {len(self.hunks)}{location}{suffix}")

    def show(self, content, *, diff=False):
        self.bar.pack_forget()
        self.hunks.clear()
        self.numbers.clear()
        self.gutter.pack_forget()
        self.index = 0
        body = self.body
        body.configure(state="normal")
        body.delete("1.0", "end")
        body.insert("1.0", content)
        body.configure(state="disabled")
        body.xview_moveto(0)
        body.yview_moveto(0)
        lua = ".lua " in content.partition("\n")[0].lower()
        if not diff and not lua:
            return
        body.tag_add("file", "1.0", "1.end")
        # 按标签批量发送范围，避免每个词都跨一次 Python/Tk 边界。
        spans = {}
        old = new = 0
        for n, line in enumerate(content[:65536].split("\n")[2:], 3):
            if diff and (match := self.hunk.match(line)):
                old, new = int(match[1]), int(match[2])
            elif diff and line.startswith((" ", "+", "-")):
                left = str(old) if line[0] != "+" else ""
                right = str(new) if line[0] != "-" else ""
                self.numbers[n] = f"{left:>5}  {right:>5}"
                old += bool(left)
                new += bool(right)
            if diff and line.startswith(("+", "-", "@@")):
                tag = line[0]
                spans.setdefault(tag, []).extend((f"{n}.0", f"{n}.end+1c"))
                if tag == "@":
                    self.hunks.append(f"{n}.0")
            elif lua:
                for m in self.tokens.finditer(line):
                    spans.setdefault(m.lastgroup, []).extend((f"{n}.{m.start()}", f"{n}.{m.end()}"))
        for tag, ranges in spans.items():
            body.tag_add(tag, *ranges)
        if self.hunks or not diff:
            self.gutter.configure(width=104 if self.hunks else 60)
            self.gutter.pack(side="left", fill="y", before=body)
            self.draw_numbers()
        if self.hunks:
            self.truncated = content.endswith("\n… 差异已截断")
            self.added.configure(text=f"+{len(spans.get('+', ())) // 2}")
            self.removed.configure(text=f"−{len(spans.get('-', ())) // 2}")
            self.highlight()
            self.bar.pack(before=self.content, fill="x")


class Tabs(ttk.Notebook):
    """自绘导航与原生页面共用选择状态。"""

    def __init__(self, parent, symbols, on_browse):
        self.nav = tk.Frame(parent, bg=palette.BG)
        self.nav.pack(fill="x", pady=(0, 12))
        self.observation = tk.Frame(self.nav, bg=palette.BG)
        self.observation.pack(side="left")
        self.tools = tk.Frame(self.nav, bg=palette.BG)
        self.tools.pack(side="right")
        self.symbols = symbols
        self.buttons = []
        super().__init__(parent)
        self.on_browse = on_browse
        for key in ("<Left>", "<Right>", "<Control-Tab>", "<Control-Shift-Tab>", "<Control-ISO_Left_Tab>"):
            self.bind(key, on_browse)
        self.bind("<<NotebookTabChanged>>", lambda _: self.update_nav())

    def add(self, child, text, *, tool=False):
        idx = len(self.buttons)
        super().add(child, text=text)
        tab = tk.Frame(self.tools if tool else self.observation, bg=palette.BG, cursor="hand2", takefocus=1)
        tab.pack(side="left", padx=(3, 0) if tool else (0, 5))
        marker = tk.Frame(tab, bg=palette.BG, height=2)
        marker.pack(side="bottom", fill="x")
        icon = label(tab, self.symbols[idx], fg=palette.DIM, bg=palette.BG, size=15, face="Segoe MDL2 Assets")
        if not tool:
            icon.pack(side="left", padx=(11, 7))
        caption = label(tab, text, fg=palette.DIM, bg=palette.BG, size=13 if tool else 14, bold=not tool)
        caption.pack(side="left", padx=(8, 8) if tool else (0, 11), pady=8)
        self.buttons.append((icon, caption, marker))

        def browse(event):
            self.on_browse()
            self.select(idx)

        for widget in (tab, icon, caption, marker):
            widget.bind("<Button-1>", browse)
            widget.bind("<Enter>", lambda e: self.update_nav(idx))
            widget.bind("<Leave>", lambda e: self.update_nav())
        tab.bind("<Return>", browse)
        tab.bind("<space>", browse)
        tab.bind("<FocusIn>", lambda e: self.update_nav(idx))
        tab.bind("<FocusOut>", lambda e: self.update_nav())
        self.update_nav()

    def update_nav(self, hover=None):
        current = self.index("current")
        focus = focused_widget(self)
        for idx, (icon, caption, marker) in enumerate(self.buttons):
            color = palette.MINT if idx == current else palette.INK if idx == hover else palette.DIM
            bg = palette.ACTIVE if idx == current else palette.PANEL if idx == hover else palette.BG
            caption.master.configure(bg=bg)
            icon.configure(fg=color, bg=bg)
            caption.configure(fg=color, bg=bg)
            marker.configure(bg=palette.INK if focus == caption.master else
                             palette.MINT if idx == current else bg)


def plot_timings(c, rows):
    c.delete("all")
    w = c.winfo_width()
    if not rows or w < 100:
        return
    items = sorted(rows, key=lambda row: row[1], reverse=True)[:4]
    limit = max(1, items[0][1])
    c.create_text(16, 18, text="P95 耗时排名", anchor="w", font=(UI, -13, "bold"), fill=palette.INK)
    c.create_text(w - 16, 18, text="毫秒", anchor="e", font=(UI, -12), fill=palette.DIM)
    face = font.Font(c, family=UI, size=-13)
    for i, (name, value, *_) in enumerate(items):
        y = 45 + i * 22
        c.create_text(16, y, text=fit_tail(face, name, 124, middle=True), anchor="w", font=(UI, -13), fill=palette.SOFT)
        span = w - 225
        box(c, 151, y - 4, span, 8, palette.SURFACE)
        box(c, 151, y - 4, max(7, span * value / limit), 8, (palette.SIGNAL, palette.MINT, palette.INFO, palette.KEY)[i])
        for x in range(161, 151 + span, 12):
            box(c, x, y - 4, 2, 8, palette.PANEL)
        c.create_text(w - 16, y, text=f"{value:.2f}", anchor="e", font=("Consolas", -13), fill=palette.INK)


def file_size(n):
    if n < 1024:
        return f"{n} B"
    if n < 1024**2:
        return f"{n / 1024:.1f} KiB"
    return f"{n / 1024**2:.2f} MiB"


class AssetView(ttk.Frame):
    """按观察器已有的文件元数据统计体积，不在界面线程打开文件。"""

    @property
    def groups(self):
        return (
            ("脚本", (".lua",), palette.MINT),
            ("图片", (".png", ".jpg", ".jpeg"), palette.WARN),
            ("音频", (".wav", ".ogg"), palette.INFO),
            ("数据", (), palette.KEY),
        )

    def __init__(self, parent):
        super().__init__(parent)
        self.graph = tk.Canvas(self, width=1, height=105, bg=palette.PANEL, highlightthickness=0)
        self.graph.pack(fill="x", pady=(0, 12))
        self.graph.bind("<Configure>", lambda _: self.draw())
        self.rows = ttk.Treeview(self, columns=("path", "type", "size", "share"), show="headings", style="Report.Treeview")
        for key, title, width in zip(
            self.rows["columns"], ("工作区文件", "类型", "文件大小", "占比"), (218, 80, 112, 88)
        ):
            self.rows.heading(key, text=title, anchor="e" if key in ("size", "share") else "w")
            self.rows.column(
                key,
                width=width,
                minwidth=50,
                stretch=key == "path",
                anchor="e" if key in ("size", "share") else "w",
            )
        scroll = ttk.Scrollbar(self, command=self.rows.yview)
        self.rows.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.rows.pack(fill="both", expand=True)
        self.pending = {}
        self.total = self.count = 0
        self.sizes = [0] * len(self.groups)
        self.bind("<Map>", lambda _: self.refresh())

    def update_files(self, entries):
        self.pending = entries
        if self.winfo_ismapped():
            self.refresh()

    def refresh(self):
        if self.pending is None:
            return
        entries, self.pending = self.pending, None
        self.count = len(entries)
        self.total = sum(n for _, n in entries.values())
        self.sizes = [0] * len(self.groups)
        self.rows.delete(*self.rows.get_children())
        for path, (_, n) in sorted(entries.items(), key=lambda item: (-item[1][1], item[0])):
            index = next(
                i for i, (_, ext, _) in enumerate(self.groups) if not ext or path.suffix.lower() in ext
            )
            self.sizes[index] += n
            self.rows.insert(
                "",
                "end",
                values=(
                    path.as_posix(),
                    self.groups[index][0],
                    file_size(n),
                    f"{n / max(1, self.total):.1%}",
                ),
            )
        self.draw()

    def draw(self):
        c = self.graph
        c.delete("all")
        w = c.winfo_width() - 32
        if w < 80:
            return
        c.create_text(
            16,
            21,
            text=f"{file_size(self.total)}    /    {self.count} 个文件",
            anchor="w",
            fill=palette.INK,
            font=(UI, -15, "bold"),
        )
        c.create_text(w + 16, 21, text="监测范围内的原始文件", anchor="e", fill=palette.DIM, font=(UI, -12))
        box(c, 16, 42, w, 14, palette.DEEP)
        pos = 0
        for i, ((name, _, ink), n) in enumerate(zip(self.groups, self.sizes)):
            x = 16 + i * w // 4
            span = w * n / max(1, self.total)
            if n:
                box(c, 16 + round(pos), 42, round(pos + span) - round(pos), 14, ink)
            pos += span
            box(c, x, 69, 7, 7, ink)
            c.create_text(x + 12, 72, text=name, anchor="w", fill=palette.SOFT, font=(UI, -12))
            c.create_text(x + 12, 89, text=file_size(n), anchor="w", fill=ink, font=("Consolas", -13))
