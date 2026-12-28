"""PHOSPHOR 卡带工作台。从源码仓库运行 python tools/studio.py。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageTk

from export_game import BUILD, ROOT, OUT, execute, export_game
from studio_map import MapEditor

CARTS = ROOT / "package/carts"
EXAMPLES = ROOT / "package/devkit/examples"
CLI = BUILD / "phosphor.exe"
PLAYER = BUILD / "phosphor_player.exe"
WORK = BUILD / "tests-out/studio"
BG, SURFACE, PANEL, INK, DIM, MINT = "#141f31", "#1d2c43", "#0c1421", "#edf4fc", "#9bb1c8", "#63e3c6"


def theme(root):
    root.configure(bg=BG)
    root.option_add("*TCombobox*Listbox.background", SURFACE)
    root.option_add("*TCombobox*Listbox.foreground", INK)
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=BG, foreground=INK, fieldbackground=SURFACE,
                borderwidth=0, font=("Microsoft YaHei UI", 10))
    s.configure("Title.TLabel", font=("Microsoft YaHei UI", 15, "bold"))
    s.configure("Logo.TLabel", foreground=MINT, font=("Consolas", 16, "bold"))
    s.configure("Dim.TLabel", foreground=DIM)
    s.configure("TButton", background=SURFACE, padding=(10, 7), relief="flat", anchor="center")
    s.map("TButton", background=[("active", "#354867")])
    s.configure("Go.TButton", background=MINT, foreground=PANEL, font=("Microsoft YaHei UI", 10, "bold"))
    s.map("Go.TButton", background=[("active", "#a0f6df")])
    s.configure("TNotebook", bordercolor=SURFACE, lightcolor=BG, darkcolor=BG, tabmargins=0)
    s.configure("TNotebook.Tab", bordercolor=BG, lightcolor=BG, darkcolor=BG, padding=(18, 9), foreground=DIM, background=BG)
    s.map("TNotebook.Tab", padding=[("selected", (18, 9))], background=[("selected", SURFACE)], foreground=[("selected", MINT)])
    s.configure("TEntry", padding=7, insertcolor=INK, bordercolor=SURFACE)
    s.configure("TCombobox", padding=6, arrowcolor=INK, background=SURFACE)
    s.map("TCombobox", fieldbackground=[("readonly", SURFACE)])
    s.configure("Vertical.TScrollbar", gripcount=0, bordercolor=PANEL, lightcolor=PANEL, darkcolor=PANEL, background=SURFACE, troughcolor=PANEL, arrowcolor=DIM)
    s.map("TCheckbutton", background=[("active", BG)], indicatorbackground=[("selected", MINT)])


def listing(parent, width, select):
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True)
    box = tk.Listbox(frame, width=width, bg=PANEL, fg=INK, font=("Consolas", 11),
                     highlightthickness=0, bd=8, relief="flat", activestyle="none",
                     selectbackground="#254860", selectforeground=MINT, exportselection=False)
    scroll = ttk.Scrollbar(frame, command=box.yview)
    box.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    box.pack(side="left", fill="both", expand=True)
    box.bind("<<ListboxSelect>>", lambda e: select(box.curselection()[0]) if box.curselection() else None)
    return box


class Studio:
    def __init__(self, root, carts=CARTS, examples=EXAMPLES, initial=None):
        self.root, self.carts, self.examples = root, carts, examples
        root.title("PHOSPHOR   /   卡带工作台")
        root.geometry("1080x680")
        root.minsize(960, 580)
        theme(root)
        self.project = self.job = None
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.message = tk.StringVar(value="就绪")
        self.heading = tk.StringVar(value="选择卡带")
        self.query = tk.StringVar()
        ttk.Label(root, textvariable=self.message, style="Dim.TLabel", padding=(20, 10),
                  anchor="w").pack(side="bottom", fill="x")
        left = ttk.Frame(root, padding=(18, 16, 10, 0), width=236)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        ttk.Label(left, text="▤ PHOSPHOR", style="Logo.TLabel").pack(anchor="w", pady=(0, 12))
        ttk.Button(left, text="＋  新建卡带", command=self.create).pack(fill="x")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(18, 8))
        ttk.Label(row, text="筛选项目", style="Dim.TLabel").pack(side="left")
        ttk.Button(row, text="刷新", width=5, command=self.refresh).pack(side="right")
        ttk.Entry(left, textvariable=self.query).pack(fill="x", pady=(0, 8))
        self.projects = listing(left, 20, self.select)
        self.query.trace_add("write", lambda *_: self.filter())
        main = ttk.Frame(root, padding=(10, 16, 18, 0))
        main.pack(fill="both", expand=True)
        head = ttk.Frame(main)
        head.pack(fill="x", pady=(0, 12))
        ttk.Button(head, text="▶  试玩", command=self.play, style="Go.TButton").pack(side="right")
        ttk.Button(head, text="检查卡带", command=self.check).pack(side="right", padx=8)
        ttk.Label(head, textvariable=self.heading, style="Title.TLabel").pack(side="left")
        self.tabs = ttk.Notebook(main)
        self.tabs.pack(fill="both", expand=True)
        assets = ttk.Frame(self.tabs, padding=12)
        self.editor = MapEditor(self.tabs, self.message.set, self.scan)
        export = ttk.Frame(self.tabs, padding=20)
        for page, label in ((assets, "资源浏览"), (self.editor, "地图编辑"), (export, "导出游戏")):
            self.tabs.add(page, text=label)
        self.make_assets(assets)
        self.make_export(export)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Control-s>", lambda e: self.editor.save() if self.on_map() else None)
        root.bind("<Control-z>", lambda e: self.editor.undo() if self.on_map() else None)
        root.bind("<Control-y>", lambda e: self.editor.redo() if self.on_map() else None)
        root.bind("<F5>", lambda e: self.play())
        self.refresh(initial)

    def on_map(self):
        return self.tabs.select() == str(self.editor)

    def refresh(self, preferred=None):
        self.paths = [p for folder in (self.carts, self.examples) for p in sorted(folder.iterdir())
                      if p.is_dir() and not p.is_symlink() and (p / "manifest.lua").is_file()]
        self.filter()
        target = preferred or self.project
        if target in self.filtered:
            self.select(self.filtered.index(target))
        elif self.filtered and not self.project:
            self.select(0)
        elif self.project and self.project.exists():
            self.scan()

    def filter(self):
        self.projects.delete(0, "end")
        self.filtered = [p for p in self.paths if self.query.get().lower() in p.name.lower()]
        for p in self.filtered:
            self.projects.insert("end", ("◇ " if p.parent == self.examples else "  ") + p.name)
        self.highlight()

    def highlight(self):
        self.projects.selection_clear(0, "end")
        if self.project in self.filtered:
            idx = self.filtered.index(self.project)
            self.projects.selection_set(idx)
            self.projects.see(idx)

    def select(self, idx):
        path = self.filtered[idx]
        if path != self.project:
            if not self.editor.confirm():
                self.highlight()
                return
            self.project = self.editor.project = path
            self.editor.reset()
            for file in sorted(path.glob("*.map")):
                if file.is_file() and path in file.resolve().parents:
                    self.editor.open(file)
                    break
            self.title.set("")
            self.icon.set("")
            self.heading.set(("示例  /  " if path.parent == self.examples else "卡带  /  ") + path.name)
        self.highlight()
        self.scan()

    def run(self, label, task, done):
        if self.job:
            self.message.set("请等待当前任务完成")
            return
        self.message.set(label + " …")
        self.job = self.worker.submit(task)

        def poll():
            if not self.job.done():
                self.root.after(80, poll)
                return
            job, self.job = self.job, None
            try:
                done(job.result())
            except Exception as err:
                self.message.set(label + "失败")
                messagebox.showerror(label, str(err)[:2500])
        self.root.after(80, poll)

    def create(self):
        key = simpledialog.askstring("新建卡带", "卡带 ID（小写英文开头，可含数字与连字符）")
        if not key:
            return
        if not re.fullmatch(r"[a-z][a-z0-9-]*", key) or (self.carts / key).exists():
            messagebox.showerror("新建卡带", "请使用有效且未被占用的 ID")
            return
        def created(_):
            self.query.set("")
            self.refresh(self.carts / key)
        self.run("新建卡带", lambda: execute(CLI, "--new", self.carts / key), created)

    def ready(self):
        return self.project and (self.editor.rows == self.editor.saved or self.editor.save())

    def check(self):
        if self.ready():
            path = self.project
            self.run("检查卡带", lambda: execute(CLI, "--check-cart", path, "--json"),
                     lambda _: self.message.set(path.name + "    卡带检查通过"))

    def play(self):
        if self.ready():
            try:
                path = self.project
                subprocess.Popen([PLAYER, "--cart", path, "--save-dir", WORK / "saves" / path.name],
                                 cwd=BUILD)
                self.message.set("试玩    " + path.name + "     存档位于 build/tests-out/studio/saves")
            except OSError as err:
                messagebox.showerror("启动失败", str(err))

    def make_assets(self, parent):
        files = ttk.Frame(parent, width=242)
        files.pack(side="left", fill="y", padx=(0, 12))
        files.pack_propagate(False)
        self.count = tk.StringVar()
        ttk.Label(files, textvariable=self.count, style="Dim.TLabel").pack(anchor="w", pady=(0, 10))
        self.assets = listing(files, 22, self.preview)
        self.assets.bind("<Double-Button-1>", lambda e: self.open_map())
        self.info = tk.StringVar()
        ttk.Label(parent, textvariable=self.info, style="Dim.TLabel").pack(anchor="w", pady=(0, 10))
        self.preview_widget = tk.Label(parent, bg=PANEL, fg=DIM, justify="left", anchor="center")
        self.preview_widget.pack(fill="both", expand=True)
        self.preview_widget.bind("<Configure>", lambda e: self.show_image())

    def scan(self):
        path = self.project
        self.files = sorted((p for p in path.rglob("*") if p.is_file() and path in p.resolve().parents
                            and p.suffix.lower() in (".lua", ".png", ".txt", ".map", ".wav", ".json")),
                            key=lambda p: (p.suffix != ".png", p.suffix != ".map", p))
        self.assets.delete(0, "end")
        self.image = self.photo = None
        self.preview_widget.configure(image="", text="")
        self.info.set("")
        for file in self.files:
            name = file.relative_to(path).as_posix().removeprefix("resources/")
            self.assets.insert("end", name if len(name) < 25 else "…/" + name[-22:])
        self.count.set(f"{len(self.files)} 个资源    ·    双击地图编辑")
        self.message.set(str(path))
        if self.files:
            self.assets.selection_set(0)
            self.preview(0)

    def preview(self, idx):
        self.image = self.photo = None
        file = self.files[idx]
        self.message.set(file.relative_to(self.project).as_posix())
        self.preview_widget.configure(image="", text="")
        try:
            label = f"{file.name}    ·    {file.stat().st_size / 1024:.1f} KB"
            self.info.set(label)
            if file.suffix.lower() == ".png":
                with Image.open(file) as im:
                    self.info.set(f"{label}    ·    {im.width} × {im.height}    {im.mode}")
                    if im.width * im.height > 16_777_216:
                        raise ValueError("图像过大，跳过预览")
                    self.image = im.convert("RGBA")
                self.show_image()
            elif file.suffix.lower() == ".wav":
                self.preview_widget.configure(text=file.name)
            else:
                with file.open("rb") as src:
                    text = src.read(4096).decode("utf8", "replace")
                self.preview_widget.configure(text="\n".join(x[:60] for x in text.splitlines()[:21]),
                                              font=("Consolas", 10), anchor="nw", padx=12, pady=12)
        except (ValueError, OSError, Image.DecompressionBombError) as err:
            self.preview_widget.configure(text=str(err))

    def show_image(self):
        image = getattr(self, "image", None)
        if image:
            area = self.preview_widget
            ratio = min(max(1, area.winfo_width()-24) / image.width,
                        max(1, area.winfo_height()-24) / image.height, 8)
            size = (max(1, round(image.width*ratio)), max(1, round(image.height*ratio)))
            method = Image.Resampling.NEAREST if ratio >= 1 else Image.Resampling.LANCZOS
            self.photo = ImageTk.PhotoImage(image.resize(size, method))
            area.configure(image=self.photo, anchor="center", padx=0, pady=0)

    def open_map(self):
        if self.assets.curselection():
            path = self.files[self.assets.curselection()[0]]
            if path.suffix.lower() in (".txt", ".map"):
                self.tabs.select(self.editor)
                self.editor.open(path)

    def make_export(self, parent):
        self.title, self.icon = tk.StringVar(), tk.StringVar()
        self.cell, self.lang = tk.StringVar(value="12"), tk.StringVar(value="zh")
        self.single, self.full = tk.BooleanVar(value=True), tk.BooleanVar()
        ttk.Label(parent, text="Windows   /   x64", style="Title.TLabel").grid(row=0, column=0, columnspan=3,
                                                                               sticky="w", pady=(0, 12))
        parent.columnconfigure(1, weight=1)
        for row, (name, var) in enumerate((("窗口标题", self.title), ("游戏图标", self.icon),
                                          ("每格像素", self.cell), ("默认语言", self.lang)), 1):
            ttk.Label(parent, text=name, style="Dim.TLabel").grid(row=row, column=0, sticky="w", padx=(0, 18))
            if row < 3:
                field = ttk.Entry(parent, textvariable=var)
            else:
                values = list(range(4, 33)) if row == 3 else ["zh", "en"]
                field = ttk.Combobox(parent, textvariable=var, values=values, state="readonly")
            field.grid(row=row, column=1, sticky="ew", pady=6)
        ttk.Label(parent, text="留空沿用卡带", style="Dim.TLabel").grid(row=1, column=2, padx=12)
        def browse():
            name = filedialog.askopenfilename(initialdir=self.project, filetypes=[("图标", "*.png *.jpg *.ico")])
            if name:
                self.icon.set(name)
        ttk.Button(parent, text="选择图标", command=browse).grid(row=2, column=2, padx=12)
        size = tk.StringVar()
        def resize(*_):
            n = int(self.cell.get())
            size.set(f"{n*80} × {n*45}")
        self.cell.trace_add("write", resize)
        resize()
        ttk.Label(parent, textvariable=size, style="Dim.TLabel").grid(row=3, column=2)
        ttk.Checkbutton(parent, text="全屏启动", variable=self.full).grid(row=5, column=1, sticky="w", pady=8)
        ttk.Checkbutton(parent, text="单文件 EXE    ·    取消后导出 ZIP", variable=self.single).grid(
            row=6, column=1, sticky="w")
        ttk.Button(parent, text="选择位置并导出", command=self.export, style="Go.TButton").grid(
            row=7, column=1, sticky="ew", pady=18)

    def export(self):
        if not self.ready():
            return
        suffix = ".exe" if self.single.get() else ".zip"
        OUT.mkdir(parents=True, exist_ok=True)
        name = filedialog.asksaveasfilename(initialdir=OUT, initialfile=self.project.name+"-win64"+suffix,
                    defaultextension=suffix, filetypes=[("游戏", "*"+suffix)], confirmoverwrite=True)
        if name:
            path = self.project
            replace = Path(name).exists()
            opts = dict(single=self.single.get(), title=self.title.get().strip(), icon=self.icon.get() or None,
                        cell=int(self.cell.get()), lang=self.lang.get(), fullscreen=self.full.get())
            self.run("检查并导出 " + path.name, lambda: export_game(path, name, replace, **opts),
                     lambda out: self.message.set("已导出    " + str(out)))

    def close(self):
        if self.job:
            self.message.set("正在处理任务，完成后可关闭工作台")
        elif self.editor.confirm():
            self.worker.shutdown(wait=False)
            self.root.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cart", type=Path, help="启动时选中的卡带源码目录")
    args = parser.parse_args()
    app = tk.Tk()
    Studio(app, initial=args.cart.resolve() if args.cart else None)
    app.mainloop()
