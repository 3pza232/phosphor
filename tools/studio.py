"""PHOSPHOR 卡带工作台。从源码仓库运行 python tools/studio.py。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageTk

from builder_ui import BG, SURFACE, PANEL, INK, DIM, MINT, Action, Rows, Tabs, brand, label, theme
from export_game import BUILD, ROOT, OUT, execute, export_game
from export_web import export_web
from export_android import export_android
from studio_map import MapEditor

CARTS = ROOT / "package/carts"
EXAMPLES = ROOT / "package/devkit/examples"
CLI = BUILD / "phosphor.exe"
PLAYER = BUILD / "phosphor_player.exe"
WORK = BUILD / "tests-out/studio"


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


class ExportPanel:
    """编辑器和提交快照共用格式与参数表单，卡带来源由窗口决定。"""
    snapshot_runtime = None
    WEB_FORMATS = {"普通网页 · 单 HTML": "web", "Google Ads · Playable ZIP": "google",
                   "AppLovin · Playable HTML": "applovin"}

    def make_export(self, parent):
        self.title, self.icon = tk.StringVar(), tk.StringVar()
        self.cell, self.lang = tk.StringVar(value="12"), tk.StringVar(value="zh")
        self.full, self.full_font = tk.BooleanVar(), tk.BooleanVar()
        self.target = tk.StringVar(value="exe")
        formats = tk.Frame(parent, bg=BG)
        formats.pack(fill="x")
        cards = {}
        for i, (target, name, desc, symbol) in enumerate((
                ("exe", "单个 EXE", "Windows  ·  x64", "\ue770"),
                ("zip", "游戏 ZIP", "Windows  ·  x64", "\ue8b7"),
                ("html", "Web 网页", "HTML  ·  试玩广告", "\ue774"),
                ("apk", "Android", "调试 APK  ·  64 位", "\ue8ea"))):
            formats.columnconfigure(i, weight=1, uniform="formats")
            tile = tk.Frame(formats, padx=10, pady=12, highlightthickness=1, takefocus=1)
            tile.grid(row=0, column=i, sticky="ew", padx=(0, 10 if i < 3 else 0))
            icon = label(tile, symbol, face="Segoe MDL2 Assets", size=22)
            icon.pack(side="left", padx=(0, 8))
            label(tile, name, bold=True, size=15, fg=INK).pack(anchor="w")
            label(tile, desc, size=12, fg=DIM).pack(anchor="w", pady=(3,0))
            cards[target] = tile, icon
            for widget in (tile, *tile.winfo_children()):
                widget.configure(cursor="hand2")
                for event in ("<Button-1>", "<Return>", "<space>"):
                    widget.bind(event, lambda e, key=target: self.target.set(key))
        form = ttk.Frame(parent)
        form.pack(fill="x", pady=(16,0))
        form.columnconfigure(1, weight=1)
        for row, (name, var) in enumerate((("游戏标题", self.title), ("默认语言", self.lang),
                                          ("游戏图标", self.icon), ("每格像素", self.cell)), 1):
            ttk.Label(form, text=name, style="Dim.TLabel").grid(row=row, column=0, sticky="w", padx=(0,18))
            if row in (1, 3):
                field = ttk.Entry(form, textvariable=var)
            else:
                values = list(range(4, 33)) if row == 4 else ["zh", "en"]
                field = ttk.Combobox(form, textvariable=var, values=values, state="readonly")
            field.grid(row=row, column=1, sticky="ew", pady=6)
        ttk.Label(form, text="留空沿用卡带", style="Dim.TLabel").grid(row=1, column=2, padx=12)

        def browse():
            name = filedialog.askopenfilename(parent=self.root, initialdir=OUT if self.snapshot_runtime else self.project, filetypes=[("图标", "*.png *.jpg *.ico")])
            if name:
                self.icon.set(name)

        ttk.Button(form, text="选择图标", command=browse).grid(row=3, column=2, padx=12)
        size = tk.StringVar()
        def resize(*_):
            n = int(self.cell.get())
            size.set(f"{n*80} × {n*45}")
        self.cell.trace_add("write", resize)
        resize()
        ttk.Label(form, textvariable=size, style="Dim.TLabel").grid(row=4, column=2)
        ttk.Checkbutton(form, text="全屏启动", variable=self.full).grid(row=5, column=1, sticky="w", pady=8)
        icon_fields = form.grid_slaves(row=3)
        windows = form.grid_slaves(row=4) + form.grid_slaves(row=5)
        self.web_format = tk.StringVar(value=next(iter(self.WEB_FORMATS)))
        self.store_url = tk.StringVar()
        web_fields = (ttk.Label(form, text="导出格式", style="Dim.TLabel"),
                      ttk.Combobox(form, textvariable=self.web_format, values=list(self.WEB_FORMATS),
                                   state="readonly"))
        store_fields = (ttk.Label(form, text="商店链接", style="Dim.TLabel"),
                        ttk.Entry(form, textvariable=self.store_url))
        for row, (caption, field) in enumerate((web_fields, store_fields), 3):
            caption.grid(row=row, column=0, sticky="w", padx=(0,18))
            field.grid(row=row, column=1, columnspan=2, sticky="ew", pady=6)
        web = ttk.Frame(form)
        web.grid(row=5, column=1, columnspan=2, sticky="ew", pady=6)
        ttk.Checkbutton(web, text="保留完整中文字体，适合动态文本", variable=self.full_font).pack(anchor="w")
        hint = tk.StringVar()
        ttk.Label(web, textvariable=hint,
                  style="Dim.TLabel").pack(anchor="w", pady=(12,0))
        ttk.Button(form, text="选择位置并导出", command=self.export, style="Go.TButton").grid(
            row=6, column=1, sticky="ew", pady=14)

        def update(*_):
            target = self.target.get()
            for key, (tile, icon) in cards.items():
                selected = key == target
                color = "#18352f" if selected else PANEL
                edge = MINT if selected else SURFACE
                tile.configure(bg=color, highlightbackground=edge, highlightcolor=INK)
                for child in tile.winfo_children():
                    child.configure(bg=color)
                icon.configure(fg=MINT if selected else DIM)
            portable = target in ("html", "apk")
            for widget in icon_fields:
                widget.grid_remove() if target == "html" else widget.grid()
            for widget in windows:
                widget.grid_remove() if portable else widget.grid()
            kind = self.WEB_FORMATS[self.web_format.get()] if target == "html" else target
            for widget in web_fields:
                widget.grid() if target == "html" else widget.grid_remove()
            for widget in store_fields:
                widget.grid() if kind == "applovin" else widget.grid_remove()
            hint.set({
                "apk": "Android 8+   /   ARM64 与 x86_64   /   本地调试签名，限试玩",
                "web": "640 × 360   /   键盘、鼠标与触屏   /   不支持联机",
                "google": "ZIP ≤ 5 MB   /   点按开始   /   安装按钮由 Google Ads 提供",
                "applovin": "HTML ≤ 5 MB   /   填写 Google Play 或 App Store 商品链接",
            }.get(kind, ""))
            web.grid() if portable else web.grid_remove()
        self.target.trace_add("write", update)
        self.web_format.trace_add("write", update)
        update()

    def export(self):
        if not self.ready():
            return
        target = self.target.get()
        kind = self.WEB_FORMATS[self.web_format.get()] if target == "html" else target
        suffix = ".zip" if kind == "google" else "." + target
        tag = "-" + kind if target == "html" else "-debug" if target == "apk" else "-win64"
        OUT.mkdir(parents=True, exist_ok=True)
        name = filedialog.asksaveasfilename(parent=self.root, initialdir=OUT, initialfile=self.project.name+tag+suffix,
                    defaultextension=suffix, filetypes=[("游戏", "*"+suffix)], confirmoverwrite=True)
        if name:
            path = self.project
            replace = Path(name).exists()
            sizes = {}
            opts = dict(title=self.title.get().strip(), lang=self.lang.get())
            if target in ("html", "apk"):
                exporter = export_android if target == "apk" else export_web
                opts.update(full_font=self.full_font.get())
                if target == "apk":
                    opts.update(icon=self.icon.get() or None)
                else:
                    opts.update(target=kind, sizes=sizes,
                                store_url=self.store_url.get().strip() if kind == "applovin" else "")
            else:
                exporter = export_game
                opts.update(single=target=="exe", icon=self.icon.get() or None,
                            cell=int(self.cell.get()), fullscreen=self.full.get())
            if self.snapshot_runtime:
                dest = Path(name).resolve()
                if ROOT in dest.parents and (BUILD / 'tests-out').resolve() not in dest.parents:
                    self.message.set("请保存到仓库外或 build/tests-out 中，以免覆盖开发文件")
                    return
                if opts.get("icon") and (ROOT / "package") in Path(opts["icon"]).resolve().parents:
                    self.message.set("观察模式请从源码目录外选择图标")
                    return
                opts["runtime"] = self.snapshot_runtime
            def finished(out):
                result = f"已导出    {out.stat().st_size/1024**2:.2f} MiB    "
                if sizes:
                    result += (f"{out.name}    /    HTML 内嵌卡带 {sizes['cart']/1024:.0f} KiB"
                               f"   ·   字体 {(sizes['font']+sizes['cjk'])/1024:.0f} KiB"
                               f"   ·   Wasm {sizes['wasm']/1024:.0f} KiB")
                else:
                    result += str(out)
                self.message.set(result)
            self.run("检查并导出 " + path.name, lambda: exporter(path, name, replace, **opts), finished)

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
                messagebox.showerror(label, str(err)[:2500], parent=self.root)
        self.root.after(80, poll)


class Studio(ExportPanel):
    def __init__(self, root, carts=CARTS, examples=EXAMPLES, initial=None):
        self.root, self.carts, self.examples = root, carts, examples
        root.title("PHOSPHOR Builder   /   编辑模式 · 当前源码")
        root.geometry("1080x680")
        root.minsize(960, 580)
        theme(root)
        self.project = self.job = None
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.message = tk.StringVar(value="编辑模式    ·    试玩和导出使用当前源码")
        self.heading = tk.StringVar(value="选择卡带")
        self.query = tk.StringVar()
        ttk.Label(root, textvariable=self.message, style="Dim.TLabel", padding=(20, 10),
                  anchor="w").pack(side="bottom", fill="x")
        left = ttk.Frame(root, padding=(18, 16, 10, 0), width=236)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        brand(left, BG).pack(anchor="w", pady=(0,18))
        ttk.Button(left, text="＋  新建卡带", command=self.create).pack(fill="x")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(18, 8))
        ttk.Label(row, text="筛选项目", style="Dim.TLabel").pack(side="left")
        ttk.Button(row, text="刷新", width=5, command=self.refresh).pack(side="right")
        ttk.Entry(left, textvariable=self.query).pack(fill="x", pady=(0, 8))
        self.projects = Rows(left, self.select)
        self.projects.pack(fill="both",expand=True)
        self.query.trace_add("write", lambda *_: self.filter())
        main = ttk.Frame(root, padding=(10, 16, 18, 0))
        main.pack(fill="both", expand=True)
        head = ttk.Frame(main)
        head.pack(fill="x", pady=(0, 12))
        Action(head,"试玩源码",self.play,114,"\ue768",True).pack(side="right")
        Action(head,"检查卡带",self.check,114,"\ue73e").pack(side="right",padx=8)
        ttk.Label(head, textvariable=self.heading, style="Title.TLabel").pack(side="left")
        self.tabs = Tabs(main, "\ue8b7\ue707\ue74e")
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
        self.filtered = [p for p in self.paths if self.query.get().lower() in p.name.lower()]
        self.projects.populate([(p, p.parent == self.examples) for p in self.filtered], reset=True)
        self.highlight()

    def highlight(self):
        if self.project in self.filtered:
            self.projects.selection_set(self.filtered.index(self.project))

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
