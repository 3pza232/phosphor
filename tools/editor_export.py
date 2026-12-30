"""项目导出参数和异步作业窗口。"""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from editor_art import format_icon
from editor_ui import Action, BG, EDGE, PANEL, INK, DIM, MINT, UI, label
from export_game import ROOT, BUILD, OUT, export_game
from export_web import FONT_FALLBACK, export_web, font_tools
from export_android import export_android


class ExportPanel:
    """编辑器和提交快照共用格式与参数表单，卡带来源由窗口决定。"""

    snapshot_runtime = None
    WEB_FORMATS = {
        "普通网页 · 单 HTML": "web",
        "Google Ads · Playable ZIP": "google",
        "AppLovin · Playable HTML": "applovin",
    }

    def make_export(self, parent):
        self.title, self.icon = tk.StringVar(), tk.StringVar()
        self.cell, self.lang = tk.StringVar(value="12"), tk.StringVar(value="zh")
        self.full, self.full_font = tk.BooleanVar(), tk.BooleanVar()
        self.target = tk.StringVar(value="exe")
        formats = tk.Frame(parent, bg=BG)
        formats.pack(fill="x")
        cards = {}
        for i, (target, name, desc) in enumerate(
            (
                ("exe", "单个 EXE", "Windows  ·  x64"),
                ("zip", "游戏 ZIP", "Windows  ·  x64"),
                ("html", "Web 网页", "HTML  ·  试玩广告"),
                ("apk", "Android", "调试 APK  ·  64 位"),
            )
        ):
            formats.columnconfigure(i, weight=1, uniform="formats")
            tile = tk.Frame(formats, padx=10, pady=12, highlightthickness=1, takefocus=1)
            tile.grid(row=0, column=i, sticky="ew", padx=(0, 10 if i < 3 else 0))
            icon = format_icon(tile, target)
            icon.pack(side="left", padx=(0, 8))
            heading = label(tile, name, bold=True, size=15, fg=INK)
            heading.pack(anchor="w")
            label(tile, desc, size=12, fg=DIM).pack(anchor="w", pady=(3, 0))
            cards[target] = tile, heading
            for widget in (tile, *tile.winfo_children()):
                widget.configure(cursor="hand2")
                for event in ("<Button-1>", "<Return>", "<space>"):
                    widget.bind(event, lambda e, key=target: self.target.set(key))
        actions = tk.Frame(parent, bg=BG)
        actions.pack(side="bottom", fill="x", pady=(8, 0))
        tk.Frame(actions, height=1, bg=EDGE).pack(fill="x", pady=(0, 13))
        confirm = Action(actions, "选择位置并导出", self.export, 166, "\ue898", True)
        confirm.pack(side="right")
        output = label(actions, bg=BG, fg=DIM)
        output.pack(side="left")
        form = ttk.Frame(parent)
        form.pack(fill="x", pady=(12, 0))
        form.columnconfigure(1, weight=1)
        for row, (name, var) in enumerate(
            (
                ("游戏标题", self.title),
                ("默认语言", self.lang),
                ("游戏图标", self.icon),
                ("每格像素", self.cell),
            ),
            1,
        ):
            ttk.Label(form, text=name, style="Dim.TLabel").grid(row=row, column=0, sticky="w", padx=(0, 18))
            if row in (1, 3):
                field = ttk.Entry(form, textvariable=var)
            else:
                values = list(range(4, 33)) if row == 4 else ["zh", "en"]
                field = ttk.Combobox(form, textvariable=var, values=values, state="readonly")
            field.configure(font=(UI, -14))
            field.grid(row=row, column=1, sticky="ew", pady=4)
        ttk.Label(form, text="留空沿用卡带", style="Dim.TLabel").grid(row=1, column=2, padx=12)

        def browse():
            name = filedialog.askopenfilename(
                parent=self.root,
                initialdir=OUT if self.snapshot_runtime else self.project,
                filetypes=[("图标", "*.png *.jpg *.ico")],
            )
            if name:
                self.icon.set(name)

        ttk.Button(form, text="选择图标", command=browse).grid(row=3, column=2, padx=12)
        size = tk.StringVar()

        def resize(*_):
            n = int(self.cell.get())
            size.set(f"{n * 80} × {n * 45}")

        self.cell.trace_add("write", resize)
        resize()
        ttk.Label(form, textvariable=size, style="Dim.TLabel").grid(row=4, column=2)
        ttk.Checkbutton(form, text="全屏启动", variable=self.full).grid(row=5, column=1, sticky="w", pady=8)
        icon_fields = form.grid_slaves(row=3)
        windows = form.grid_slaves(row=4) + form.grid_slaves(row=5)
        self.web_format = tk.StringVar(value=next(iter(self.WEB_FORMATS)))
        self.store_url = tk.StringVar()
        web_fields = (
            ttk.Label(form, text="导出格式", style="Dim.TLabel"),
            ttk.Combobox(
                form, textvariable=self.web_format, values=list(self.WEB_FORMATS), state="readonly"
            ),
        )
        store_fields = (
            ttk.Label(form, text="商店链接", style="Dim.TLabel"),
            ttk.Entry(form, textvariable=self.store_url),
        )
        for row, (caption, field) in enumerate((web_fields, store_fields), 3):
            caption.grid(row=row, column=0, sticky="w", padx=(0, 18))
            field.configure(font=(UI, -14))
            field.grid(row=row, column=1, columnspan=2, sticky="ew", pady=4)
        web = ttk.Frame(form)
        web.grid(row=5, column=1, columnspan=2, sticky="ew", pady=6)
        font_option = ttk.Checkbutton(web, text="保留完整中文字体，适合动态文本", variable=self.full_font)
        font_option.pack(anchor="w")
        hint = tk.StringVar()
        ttk.Label(web, textvariable=hint, style="Dim.TLabel").pack(anchor="w", pady=(7, 0))

        def update(*_):
            target = self.target.get()
            for key, (tile, heading) in cards.items():
                selected = key == target
                color = "#19373a" if selected else PANEL
                edge = MINT if selected else EDGE
                tile.configure(bg=color, highlightbackground=edge, highlightcolor=INK)
                for child in tile.winfo_children():
                    child.configure(bg=color)
                heading.configure(fg=MINT if selected else INK)
            portable = target in ("html", "apk")
            if portable and not font_tools():
                self.full_font.set(True)
                font_option.configure(text=FONT_FALLBACK, state="disabled")
            for widget in icon_fields:
                widget.grid_remove() if target == "html" else widget.grid()
            for widget in windows:
                widget.grid_remove() if portable else widget.grid()
            kind = self.WEB_FORMATS[self.web_format.get()] if target == "html" else target
            output.configure(text={
                "exe": "Windows    /    独立可执行文件  .exe",
                "zip": "Windows    /    游戏压缩包  .zip",
                "apk": "Android    /    双架构调试包  .apk",
                "web": "Web    /    独立网页  .html",
                "google": "Google Ads    /    试玩广告  .zip",
                "applovin": "AppLovin    /    试玩广告  .html",
            }[kind])
            for widget in web_fields:
                widget.grid() if target == "html" else widget.grid_remove()
            for widget in store_fields:
                widget.grid() if kind == "applovin" else widget.grid_remove()
            hint.set(
                {
                    "apk": "Android 8+   /   ARM64 与 x86_64   /   本地调试签名，限试玩",
                    "web": "640 × 360   /   键盘、鼠标与触屏   /   不支持联机",
                    "google": "ZIP ≤ 5 MB   /   点按开始   /   安装按钮由 Google Ads 提供",
                    "applovin": "HTML ≤ 5 MB   /   填写 Google Play 或 App Store 商品链接",
                }.get(kind, "")
            )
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
        name = filedialog.asksaveasfilename(
            parent=self.root,
            initialdir=OUT,
            initialfile=self.project.name + tag + suffix,
            defaultextension=suffix,
            filetypes=[("游戏", "*" + suffix)],
            confirmoverwrite=True,
        )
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
                    opts.update(
                        target=kind,
                        sizes=sizes,
                        store_url=self.store_url.get().strip() if kind == "applovin" else "",
                    )
            else:
                exporter = export_game
                opts.update(
                    single=target == "exe",
                    icon=self.icon.get() or None,
                    cell=int(self.cell.get()),
                    fullscreen=self.full.get(),
                )
            if self.snapshot_runtime:
                dest = Path(name).resolve()
                if getattr(self, "original", None) in dest.parents or (
                    ROOT in dest.parents and (BUILD / "tests-out").resolve() not in dest.parents
                ):
                    self.message.set("请保存到项目外，仓库内试包请使用 build/tests-out")
                    return
                if opts.get("icon"):
                    icon = Path(opts["icon"]).resolve()
                    if self.original in icon.parents:
                        copy = self.project / icon.relative_to(self.original)
                        if not copy.is_file():
                            self.message.set("图标不在本次导出副本中，请检查所选来源或重新打开导出窗口")
                            return
                        opts["icon"] = str(copy)
                opts["runtime"] = self.snapshot_runtime

            def finished(out):
                result = f"已导出    {out.stat().st_size / 1024**2:.2f} MiB    "
                if sizes:
                    result += (
                        f"{out.name}    /    HTML 内嵌卡带 {sizes['cart'] / 1024:.0f} KiB"
                        f"   ·   字体 {(sizes['font'] + sizes['cjk']) / 1024:.0f} KiB"
                        f"   ·   Wasm {sizes['wasm'] / 1024:.0f} KiB"
                    )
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
