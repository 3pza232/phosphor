"""项目导出参数和异步作业窗口。"""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from editor_art import format_icon
from editor_colors import colors as palette
from editor_ui import Action, Combo, FormBody, UI, form_columns, label, position
from export_game import ROOT, BUILD, OUT, check_destination, export_folder, export_game
from export_mini import export_mini
from export_web import FONT_FALLBACK, export_web, font_tools
from export_android import export_android, validate_identity


class ExportPanel:
    """编辑器和提交快照共用格式与参数表单，卡带来源由窗口决定。"""

    snapshot_runtime = None
    MINI_FORMATS = {"微信小游戏": "wechat", "抖音小游戏": "douyin"}
    WEB_FORMATS = {
        "普通网页 · 单 HTML": "web",
        "Google Ads · Playable ZIP": "google",
        "AppLovin · Playable HTML": "applovin",
    }

    def make_export(self, parent):
        self.title, self.icon = tk.StringVar(), tk.StringVar()
        self.cell, self.lang = tk.StringVar(value="12"), tk.StringVar(value="zh")
        self.mode = tk.StringVar(value="Release")
        self.signing = {"apk": {}, "windows": {}}
        self.appid = tk.StringVar()
        self.full, self.full_font = tk.BooleanVar(), tk.BooleanVar()
        self.target = tk.StringVar(value="exe")
        formats = tk.Frame(parent, bg=palette.BG)
        formats.pack(fill="x")
        cards = {}
        for i, (target, name, desc) in enumerate(
            (
                ("exe", "单个 EXE", "Windows"),
                ("zip", "游戏 ZIP", "Windows"),
                ("html", "Web 网页", "网页 · 广告"),
                ("apk", "Android", "双架构 APK"),
                ("mini", "小游戏", "微信 · 抖音"),
            )
        ):
            formats.columnconfigure(i*2, weight=1, uniform="formats")
            if i:
                formats.columnconfigure(i*2-1, minsize=6)
            tile = tk.Frame(formats, padx=7, pady=12, highlightthickness=1, takefocus=1)
            tile.grid(row=0, column=i*2, sticky="nsew")
            tile.bind("<Left>", lambda e, n=i: choose(n - 1))
            tile.bind("<Right>", lambda e, n=i: choose(n + 1))
            icon = format_icon(tile, target)
            icon.pack(side="left", padx=(0, 6))
            heading = label(tile, name, bold=True, size=15, fg=palette.INK)
            heading.pack(anchor="w")
            label(tile, desc, size=12, fg=palette.DIM).pack(anchor="w", pady=(3, 0))
            cards[target] = tile, heading
            for widget in (tile, *tile.winfo_children()):
                widget.configure(cursor="hand2")
                for event in ("<Button-1>", "<Return>", "<space>"):
                    widget.bind(event, lambda e, key=target: self.target.set(key))

        def choose(index):
            key = list(cards)[index % len(cards)]
            self.target.set(key)
            cards[key][0].focus_set()

        def hover(key, inside):
            tile, heading = cards[key]
            if key == self.target.get():
                return
            bg = palette.HOVER if inside else palette.PANEL
            tile.configure(bg=bg)
            for child in tile.winfo_children():
                child.configure(bg=bg)

        for key, (tile, _) in cards.items():
            tile.bind("<Enter>", lambda e, k=key: hover(k, True))
            tile.bind("<Leave>", lambda e, k=key: hover(k, False))

        actions = tk.Frame(parent, bg=palette.BG)
        actions.pack(side="bottom", fill="x", pady=(8, 0))
        tk.Frame(actions, height=1, bg=palette.EDGE).pack(fill="x", pady=(0, 13))
        confirm = Action(actions, "选择位置并导出", self.export, 166, "\ue898", True)
        confirm.pack(side="right")
        self.confirm = confirm
        output = label(actions, bg=palette.BG, fg=palette.DIM)
        output.pack(side="left")
        surface = FormBody(parent)
        surface.pack(fill="both", expand=True, pady=(10, 0))
        form = surface.body
        form_columns(form, ("游戏分辨率", "目标平台", "商店链接"),
                     ("已选签名 · 设置", "16∶9   ·   32 px / 格", "导入时可选测试号"))
        help_cell = dict(column=2, padx=(12, 0), sticky="w")
        for row, (name, var) in enumerate(
            (
                ("游戏标题", self.title),
                ("默认语言", self.lang),
                ("游戏图标", self.icon),
                ("游戏分辨率", self.cell),
            ),
            1,
        ):
            ttk.Label(form, text=name, style="Form.TLabel").grid(row=row, column=0, sticky="w", padx=(0, 18))
            if row in (1, 3):
                field = ttk.Entry(form, textvariable=var)
            else:
                if row == 4:
                    values = [f"{n*80} × {n*45}" for n in range(4, 33)]
                    self.resolution = Combo(form, values=values, state="readonly", height=10)
                    field = self.resolution
                    field.bind("<<ComboboxSelected>>", lambda e: self.cell.set(str(self.resolution.current() + 4)))
                else:
                    field = Combo(form, textvariable=var, values=["zh", "en"], state="readonly")
            field.configure(font=(UI, -14))
            field.grid(row=row, column=1, sticky="ew", pady=4)
        ttk.Label(form, text="留空沿用卡带", style="Dim.TLabel").grid(row=1, **help_cell)

        def browse():
            name = filedialog.askopenfilename(
                parent=self.root,
                initialdir=OUT if self.snapshot_runtime else self.project,
                filetypes=[("图标", "*.png *.jpg *.ico")],
            )
            if name:
                self.icon.set(name)

        ttk.Button(form, text="选择图标", command=browse).grid(row=3, **help_cell)
        size = tk.StringVar()

        def resize(*_):
            n = int(self.cell.get())
            self.resolution.current(n - 4)
            size.set(f"16∶9   ·   {n} px / 格")

        self.cell.trace_add("write", resize)
        resize()
        ttk.Label(form, textvariable=size, style="Dim.TLabel").grid(row=4, **help_cell)
        self.signature = tk.StringVar()
        mode_fields = (
            ttk.Label(form, text="构建模式", style="Dim.TLabel"),
            Combo(form, textvariable=self.mode, values=("Release", "Debug"), state="readonly"),
            ttk.Button(form, textvariable=self.signature, command=self.configure_signing),
        )
        for col, widget in enumerate(mode_fields):
            if col == 0:
                widget.configure(style="Form.TLabel")
            widget.grid(row=5, column=col, sticky="ew" if col == 1 else "w",
                        padx=(12, 0) if col == 2 else 0, pady=4)
        fullscreen = ttk.Checkbutton(form, text="全屏启动", variable=self.full)
        fullscreen.grid(row=6, column=1, sticky="w", pady=5)
        title_fields = form.grid_slaves(row=1)
        icon_fields = form.grid_slaves(row=3)
        self.mini_format = tk.StringVar(value=next(iter(self.MINI_FORMATS)))
        mini_fields = (ttk.Label(form, text="目标平台", style="Dim.TLabel"),
                       Combo(form, textvariable=self.mini_format, values=list(self.MINI_FORMATS), state="readonly"),
                       ttk.Label(form, text="导入时可选测试号", style="Dim.TLabel"))
        for col, widget in enumerate(mini_fields):
            if col == 0:
                widget.configure(style="Form.TLabel")
            widget.grid(row=1, column=col, sticky="ew" if col == 1 else "w",
                        padx=(12, 0) if col == 2 else 0, pady=4)
        mini_note = ttk.Label(form, text="生成独立工程目录。请在开发者工具中选择「小游戏 → 导入」。",
                              style="Dim.TLabel")
        appid_label = ttk.Label(form, text="AppID", style="Form.TLabel")
        appid_label.grid(row=3, column=0, sticky="w")
        appid_entry = ttk.Entry(form, textvariable=self.appid, font=(UI, -14))
        appid_entry.grid(row=3, column=1, sticky="ew", pady=4)
        mini_note.grid(row=6, column=1, columnspan=2, sticky="w", pady=10)
        self.web_format = tk.StringVar(value=next(iter(self.WEB_FORMATS)))
        self.store_url = tk.StringVar()
        web_fields = (
            ttk.Label(form, text="导出格式", style="Form.TLabel"),
            Combo(
                form, textvariable=self.web_format, values=list(self.WEB_FORMATS), state="readonly"
            ),
        )
        store_fields = (
            ttk.Label(form, text="商店链接", style="Form.TLabel"),
            ttk.Entry(form, textvariable=self.store_url),
        )
        for row, (caption, field) in ((3, web_fields), (5, store_fields)):
            caption.grid(row=row, column=0, sticky="w", padx=(0, 18))
            field.configure(font=(UI, -14))
            field.grid(row=row, column=1, sticky="ew", pady=4)
        optional = ttk.Label(form, text="可选", style="Dim.TLabel")
        optional.grid(row=5, **help_cell)
        store_fields += (optional,)
        web = ttk.Frame(form)
        web.grid(row=6, column=1, columnspan=2, sticky="ew", pady=6)
        font_option = ttk.Checkbutton(web, text="保留完整中文字体，适合动态文本", variable=self.full_font)
        font_option.pack(anchor="w")
        hint = tk.StringVar()
        ttk.Label(web, textvariable=hint, style="Dim.TLabel").pack(anchor="w", pady=(7, 0))

        # 首次切换使用对应平台默认值，手动选择后保留用户的分辨率。
        defaults = {"exe": 12, "zip": 12, "html": 8, "apk": 8, "mini": 8}
        last_target = "exe"

        def update(*_):
            nonlocal last_target
            target = self.target.get()
            if target != last_target:
                surface.canvas.yview_moveto(0)
                defaults[last_target] = int(self.cell.get())
                if {target, last_target} <= {"exe", "zip"}:
                    defaults[target] = defaults[last_target]
                self.cell.set(str(defaults[target]))
                last_target = target
            for key, (tile, heading) in cards.items():
                selected = key == target
                color = palette.ACTIVE if selected else palette.PANEL
                edge = palette.MINT if selected else palette.EDGE
                tile.configure(bg=color, highlightbackground=edge, highlightcolor=palette.INK)
                for child in tile.winfo_children():
                    child.configure(bg=color)
                heading.configure(fg=palette.MINT if selected else palette.INK)
            portable = target in ("html", "apk")
            if portable and not font_tools():
                self.full_font.set(True)
                font_option.configure(text=FONT_FALLBACK, state="disabled")
            for widget in title_fields:
                widget.grid_remove() if target == "mini" else widget.grid()
            for widget in (*mini_fields, mini_note, appid_label, appid_entry):
                widget.grid() if target == "mini" else widget.grid_remove()
            for widget in icon_fields:
                widget.grid_remove() if target in ("html", "mini") else widget.grid()
            for widget in mode_fields:
                widget.grid() if target in ("exe", "zip", "apk") else widget.grid_remove()
            fullscreen.grid() if target in ("exe", "zip") else fullscreen.grid_remove()
            self.refresh_signature()
            kind = self.export_kind()
            output.configure(text={
                "exe": "Windows    /    独立可执行文件  .exe",
                "zip": "Windows    /    游戏压缩包  .zip",
                "apk": f"Android    /    {self.mode.get()}  .apk",
                "wechat": "微信小游戏    /    工程目录",
                "douyin": "抖音小游戏    /    工程目录",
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
                    "apk": ("Android 8+   /   正式包需选择签名文件和密钥别名" if self.mode.get() == "Release"
                            else "Android 8+   /   使用本地调试证书，限试玩"),
                    "web": "离线网页   /   键盘、鼠标与触屏   /   不支持联机",
                    "google": "ZIP ≤ 5 MB   /   点按开始   /   安装按钮由 Google Ads 提供",
                    "applovin": "HTML ≤ 5 MB   /   不填商品链接时隐藏下载按钮",
                }.get(kind, "")
            )
            web.grid() if portable else web.grid_remove()

        self.mode.trace_add("write", update)
        self.target.trace_add("write", update)
        self.web_format.trace_add("write", update)
        self.mini_format.trace_add("write", update)
        update()

    def refresh_signature(self):
        apk = self.target.get() == "apk"
        signed = self.signing["apk" if apk else "windows"].get("keystore")
        if apk and self.mode.get() == "Debug":
            self.signature.set("调试包设置")
        elif apk:
            self.signature.set("已选签名 · 设置" if signed else "签名与版本")
        else:
            self.signature.set("已选签名 · 设置" if signed else "签名（可选）")

    def configure_signing(self):
        apk = self.target.get() == "apk"
        debug = apk and self.mode.get() == "Debug"
        kind = "apk" if apk else "windows"
        old = self.signing[kind]
        win = tk.Toplevel(self.root)
        win.transient(self.root)
        win.configure(bg=palette.BG)
        win.title("Android  ·  签名与版本" if apk else "Windows  ·  代码签名")
        win.withdraw()
        win.minsize(550, 310)
        header = tk.Frame(win, bg=palette.PANEL, padx=22, pady=14)
        header.pack(fill="x")
        label(header, "版本设置" if debug else "签名与版本" if apk else "代码签名",
              size=17, bold=True, fg=palette.INK).pack(side="left")
        label(header, "Android" if apk else "Windows", fg=palette.DIM).pack(side="right")
        surface = FormBody(win, gutter=14)
        surface.pack(fill="both", expand=True, padx=(22, 8), pady=(12, 12))
        form = surface.body
        form.columnconfigure(1, weight=1)
        fields = {}

        def field(name, caption, default="", secret=False):
            row = len(fields)
            fields[name] = var = tk.StringVar(win, value=old.get(name, default))
            ttk.Label(form, text=caption, style="Form.TLabel").grid(row=row, column=0, sticky="w", padx=(0, 18))
            ttk.Entry(form, textvariable=var, width=18, show="●" if secret else "").grid(
                row=row, column=1, sticky="ew", pady=4)

        def browse():
            pattern = "*.jks *.keystore *.p12 *.pfx" if apk else "*.pfx *.p12"
            path = filedialog.askopenfilename(parent=win, filetypes=[("签名文件", pattern)])
            if path:
                fields["keystore"].set(path)
                fields["password"].set("")
                if apk:
                    fields["key_password"].set("")
                    fields["alias"].set("")

        if not debug:
            field("keystore", "签名文件")
            ttk.Button(form, text="浏览…", command=browse).grid(row=0, column=2, padx=(12, 0))
            field("password", "密钥库密码", secret=True)
            if apk:
                field("alias", "密钥别名")
                field("key_password", "私钥密码（可选）", secret=True)
        if apk:
            field("app_id", "应用 ID（可选）")
            field("version_code", "版本号", "1")
            field("version_name", "版本名称", "1.0")
        note = ("使用本地调试签名。指定应用 ID 时请避免和正式包冲突。" if debug else
                "使用 JKS 或 PKCS12，私钥密码留空时沿用库密码。" if apk else
                "可选 PFX 或 P12 代码签名证书。留空导出未签名的 EXE。")
        ttk.Label(form, text=note, style="Dim.TLabel").grid(row=8, column=0, columnspan=3, sticky="w", pady=6)
        if not debug:
            ttk.Label(form, text="请把证书保存在项目外。密码只在本次导出窗口中使用。", style="Dim.TLabel").grid(
                row=9, column=0, columnspan=3, sticky="w")

        def close():
            win.destroy()
            self.root.grab_set()

        def save():
            values = {k: v.get() if "password" in k else v.get().strip() for k, v in fields.items()}
            if apk:
                code = values["version_code"]
                if not code.isascii() or not code.isdigit() or len(code) > 10:
                    error.set("版本号须为 1 到 2100000000 之间的整数")
                    return
                values["version_code"] = int(code)
                try:
                    validate_identity(values["app_id"], values["version_code"], values["version_name"])
                except ValueError as err:
                    error.set(str(err))
                    return
            if not debug and values["keystore"] and not Path(values["keystore"]).is_file():
                error.set("请选择有效的签名文件")
                return
            if not debug and not values["keystore"]:
                values["password"] = ""
            self.signing[kind].update(values)
            self.refresh_signature()
            close()

        actions = ttk.Frame(win, padding=(22, 12, 22, 16))
        actions.pack(side="bottom", fill="x", before=surface)
        tk.Frame(win, height=1, bg=palette.EDGE).pack(side="bottom", fill="x", before=surface)
        error = tk.StringVar(win)
        ttk.Button(actions, text="确定", style="Go.TButton", command=save).pack(side="right")
        ttk.Button(actions, text="取消", command=close).pack(side="right", padx=8)
        notice = label(actions, textvariable=error, fg=palette.FAIL, bg=palette.BG, justify="left")
        notice.pack(side="left", fill="x", expand=True)
        notice.bind("<Configure>", lambda e: notice.configure(wraplength=max(100, e.width - 8)))
        win.protocol("WM_DELETE_WINDOW", close)
        win.bind("<Escape>", lambda e: close())
        win.update_idletasks()
        height = header.winfo_reqheight() + form.winfo_reqheight() + actions.winfo_reqheight() + 26
        position(win, self.root, size=(610, height))
        win.deiconify()
        win.grab_set()
        win.focus_set()

    def export_kind(self):
        if self.target.get() == "mini":
            return self.MINI_FORMATS[self.mini_format.get()]
        if self.target.get() == "html":
            return self.WEB_FORMATS[self.web_format.get()]
        return self.target.get()

    def export(self):
        if not self.ready():
            self.message.set("已有导出任务正在进行，请稍候")
            return
        target = self.target.get()
        kind = self.export_kind()
        original = getattr(self, "original", self.project)
        mode = self.mode.get().lower()
        signing = self.signing["apk" if target == "apk" else "windows"].copy()
        if target == "apk" and mode == "debug":
            signing = {k: v for k, v in signing.items() if k in ("app_id", "version_code", "version_name")}
        if target == "apk" and mode == "release" and not all(signing.get(k) for k in ("keystore", "alias", "password")):
            self.message.set("请先填写正式签名文件、密钥别名及库密码，或选择 Debug 试玩")
            self.configure_signing()
            return
        if target in ("apk", "exe", "zip") and signing.get("keystore"):
            if original.resolve() in Path(signing["keystore"]).resolve().parents:
                self.message.set("请将签名文件保存在游戏项目外")
                return
        try:
            folder = export_folder(original, kind)
            folder.mkdir(parents=True, exist_ok=True)
        except (OSError, ValueError) as err:
            self.message.set(str(err))
            return
        if target == "mini":
            # 只创建新目录，不合并或替换开发者工具写入的配置。
            stem = f"{self.project.name}-{kind}"
            proposed = stem
            index = 1
            while (folder / proposed).exists():
                index += 1
                proposed = f"{stem}-{index}"
            name = filedialog.asksaveasfilename(parent=self.root, initialdir=folder,
                                               initialfile=proposed, title="指定新工程目录名")
        else:
            suffix = ".zip" if kind == "google" else "." + target
            tag = "-" + kind if target == "html" else "-" + mode if target == "apk" else "-win64"
            if target in ("exe", "zip") and mode == "debug":
                tag += "-debug"
            name = filedialog.asksaveasfilename(
                parent=self.root, initialdir=folder, initialfile=self.project.name + tag + suffix,
                defaultextension=suffix, filetypes=[("游戏", "*" + suffix)], confirmoverwrite=True,
            )
        if name:
            path = self.project
            replace = Path(name).exists()
            sizes = {}
            opts = dict(title=self.title.get().strip(), lang=self.lang.get(), cell=int(self.cell.get()))
            if target in ("exe", "zip", "apk"):
                opts.update(mode=mode, **signing)
            if target == "mini":
                exporter = export_mini
                opts = dict(target=kind, lang=self.lang.get(), cell=int(self.cell.get()), appid=self.appid.get().strip())
            elif target in ("html", "apk"):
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
                    fullscreen=self.full.get(),
                )
            if self.snapshot_runtime:
                dest = Path(name).resolve()
                try:
                    check_destination(original, dest)
                except ValueError as err:
                    self.message.set(str(err))
                    return
                if (ROOT in dest.parents and original / "build" not in dest.parents
                        and (BUILD / "tests-out").resolve() not in dest.parents):
                    self.message.set("请保存到项目 build/ 或仓库外")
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

            summary = f"{kind.upper()} · {mode}" if target in ("exe", "zip", "apk") else kind.upper()
            description = f"{summary} · {self.cell.get()} px/格 · {self.lang.get()} · {self.revision}"
            self.destination = None
            self.reveal.configure(state="disabled")
            self.copy_path.configure(state="disabled", text="复制路径")

            def finished(out):
                self.destination = out
                self.reveal.configure(state="normal")
                self.copy_path.configure(state="normal")
                if target == "mini":
                    self.message.set(f"已导出 {description}    {out}")
                    return
                result = f"已导出 {description}    {out.stat().st_size / 1024**2:.2f} MiB    "
                if sizes:
                    result += (
                        f"{out.name}    /    HTML 内嵌卡带 {sizes['cart'] / 1024:.0f} KiB"
                        f"   ·   字体 {(sizes['font'] + sizes['cjk']) / 1024:.0f} KiB"
                        f"   ·   Wasm {sizes['wasm'] / 1024:.0f} KiB"
                    )
                else:
                    result += out.name
                self.message.set(result)

            args = (path, name) if target == "mini" else (path, name, replace)
            self.run("检查并导出 · " + description, lambda: exporter(*args, **opts), finished)

    def run(self, label, task, done):
        if self.job:
            self.message.set("请等待当前任务完成")
            return
        self.message.set(label + " …")
        self.confirm.configure(cursor="watch", takefocus=False)
        self.confirm.rename("正在导出…", "\ue895")
        self.job = self.worker.submit(task)

        def poll():
            if not self.job.done():
                self.root.after(80, poll)
                return
            job, self.job = self.job, None
            self.confirm.configure(cursor="hand2", takefocus=True)
            self.confirm.rename("选择位置并导出", "\ue898")
            try:
                done(job.result())
            except Exception as err:
                self.message.set(label + "失败")
                messagebox.showerror(label, str(err)[:2500], parent=self.root)

        self.root.after(80, poll)
