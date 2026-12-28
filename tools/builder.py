"""独立工作台。默认只读观察，可用 --edit 显式启动原来的编辑器。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import math
import re
import os
from pathlib import Path
import tempfile
import sys
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from builder_watch import Change, Watch, catalog, committed, load_image, play, preview, snapshot
from builder_mirror import Mirror
from studio import BUILD, CARTS, EXAMPLES, ROOT, ExportPanel, Studio
from builder_art import DARK, LIGHT, SIGNAL, STEEL, bezel, brand, idle_art, plate, vent
from builder_ui import BG, DEEP, DIM, EDGE, INK, MINT, PANEL, SOFT, SURFACE, UI, Action, AssetView, Rows, Tabs, label, plot_timings, theme

OUT = BUILD / "tests-out"
RUNTIME = (Path(sys._MEIPASS) / "runtime" if getattr(sys, "frozen", False)
           else OUT / "builder/package/runtime")
INTERVAL = 2000


def now():
    return datetime.now().strftime("%H:%M:%S")


def lower_priority():
    if os.name == "nt":
        import ctypes as ct
        k = ct.WinDLL("kernel32")
        k.GetCurrentThread.restype = ct.c_void_p
        k.SetThreadPriority(ct.c_void_p(k.GetCurrentThread()), -1)


class SnapshotExport(ExportPanel):
    def __init__(self, parent, work, project, revision, runtime):
        self.work, self.project, self.snapshot_runtime = work, project, runtime
        self.job = None
        self.worker = ThreadPoolExecutor(max_workers=1, initializer=lower_priority)
        self.root = win = tk.Toplevel(parent)
        win.transient(parent)
        win.title("PHOSPHOR Builder    /    导出游戏")
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.minsize(750, 500)
        win.configure(bg=BG)
        win.geometry(f"820x540+{max(0,parent.winfo_rootx()+(parent.winfo_width()-820)//2)}"
                     f"+{max(0,parent.winfo_rooty()+(parent.winfo_height()-540)//2)}")
        header = tk.Frame(win, bg=PANEL, padx=22, pady=16)
        header.pack(fill="x")
        label(header, "▍", fg=SIGNAL,size=18).pack(side="left")
        label(header, "导出游戏", size=18, fg=INK, bold=True).pack(side="left")
        label(header, project.name, size=16, fg=MINT, bold=True).pack(side="left", padx=15)
        label(header, f"已提交版本    /    Git  {revision}", size=13).pack(side="right")
        self.message = tk.StringVar(value="使用此窗口打开时的提交，未提交的改动请在编辑模式中导出")
        footer = tk.Frame(win, bg=PANEL, padx=22, pady=10)
        footer.pack(side="bottom", fill="x")
        label(footer, textvariable=self.message, fg=SOFT).pack(fill="x")
        form = ttk.Frame(win, padding=(22,18))
        form.pack(fill="both", expand=True)
        self.make_export(form)
        win.grab_set()

    def ready(self):
        return self.job is None

    def close(self):
        if self.job:
            self.message.set("导出完成后可关闭窗口")
            return
        self.worker.shutdown(wait=False)
        self.work.cleanup()
        self.root.destroy()


class Builder:
    def __init__(self, root, roots=(CARTS, EXAMPLES), initial=None, repo=ROOT, runtime=RUNTIME):
        self.root, self.roots = root, roots
        self.project, self.pending_initial = None, initial
        self.preview_initial = False
        self.trial = self.export_dialog = None
        self.launching = False
        self.repo, self.runtime = repo, runtime
        self.mirror = Mirror(BUILD)
        self.mirroring = False
        self.watch = Watch()
        self.pool = ThreadPoolExecutor(max_workers=1, initializer=lower_priority)
        self.busy = self.paused = self.closed = False
        self.image = self.photo = self.timer = None
        self.events, self.paths, self.recent = [], [], []
        self.status = tk.StringVar(value="正在读取卡带目录")
        self.caption = tk.StringVar(value="选择卡带")
        self.subtitle = tk.StringVar()
        self.origin = tk.StringVar()
        self.live = tk.StringVar(value="●  只读观察")
        self.follow = tk.BooleanVar(value=not initial)
        self.filter = tk.StringVar()
        root.title("PHOSPHOR Builder   /   开发观察")
        root.geometry(f"{min(1380,root.winfo_screenwidth()-64)}x{min(840,root.winfo_screenheight()-96)}")
        root.minsize(970, 570)
        theme(root)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<F6>", lambda event: self.play_game())
        root.bind("<Control-e>", lambda event: self.open_export())
        root.bind("<F5>", lambda event: self.capture())
        root.bind("<F11>", lambda event: self.expand())
        root.bind("<Escape>", lambda event: self.expand() if self.large else None)
        self.large = False

        header = tk.Frame(root, bg=PANEL, padx=22, pady=13)
        header.pack(fill="x")
        brand(header, PANEL).pack(side="left")
        self.pause_btn = Action(header,"暂停观察",self.toggle,110,"\ue769",bg=PANEL,height=34)
        self.pause_btn.pack(side="right")
        Action(header, "编辑模式", self.open_editor, 112, "\ue70f", bg=PANEL, height=34).pack(
            side="right", padx=(0,8))
        vent(header)
        self.light = label(header,textvariable=self.live,fg=MINT)
        self.light.pack(side="right", padx=20)
        for color in (STEEL,DEEP):
            tk.Frame(root,bg=color,height=2).pack(fill="x")

        footer = tk.Frame(root, bg=PANEL, padx=18, pady=7)
        footer.pack(side="bottom", fill="x")
        label(footer,"F5 预览    ·    F6 试玩    ·    Ctrl+E 导出    ·    F11 展开",size=12,fg=DIM).pack(side="right")
        label(footer,"\ue72e",face="Segoe MDL2 Assets",fg=MINT).pack(side="left",padx=(0,8))
        label(footer,textvariable=self.status,fg=DIM,size=12).pack(side="left",fill="x",expand=True)
        self.left = left = tk.Frame(root,bg=PANEL,width=222)
        left.pack(side="left",fill="y")
        left.pack_propagate(False)
        title = tk.Frame(left,bg=PANEL)
        title.pack(fill="x",padx=18,pady=(20,13))
        label(title,"▍",fg=SIGNAL,size=16).pack(side="left")
        label(title,"卡带库",fg=INK,size=16,bold=True).pack(side="left")
        self.count = label(title,face="Consolas",fg=SIGNAL,size=16)
        self.count.pack(side="right")
        search = tk.Frame(left,bg=SURFACE,padx=10,pady=7)
        search.pack(fill="x",padx=13,pady=(0,13))
        label(search,"\ue721",face="Segoe MDL2 Assets",fg=DIM,bg=SURFACE).pack(side="left")
        field = tk.Entry(search,textvariable=self.filter,bg=SURFACE,fg=INK,font=(UI,-13),
                         insertbackground=MINT,bd=0,highlightthickness=0)
        field.pack(side="left",fill="x",expand=True,padx=(8,0))
        hint = label(field,"搜索卡带",fg=DIM,bg=SURFACE)
        hint.bind("<Button-1>",lambda e:field.focus_set())
        field.bind("<FocusIn>",lambda e:hint.place_forget())
        field.bind("<FocusOut>",lambda e:hint.place(x=0,y=0) if not self.filter.get() else None)
        hint.place(x=0,y=0)
        root.bind("<Control-f>", lambda e: field.focus_set())
        follow = tk.Frame(left,bg=PANEL,padx=15,pady=13)
        follow.pack(side="bottom",fill="x")
        label(follow,"跟随最近变更",size=13).pack(side="left")
        self.switch = tk.Canvas(follow,width=34,height=20,highlightthickness=0,bg=PANEL,cursor="hand2",takefocus=1)
        self.switch.pack(side="right")
        for key in ("<Button-1>","<space>"):
            self.switch.bind(key,lambda e:self.follow.set(not self.follow.get()))
        self.follow.trace_add("write", lambda *_:self.paint_switch())
        self.paint_switch()
        tk.Frame(left,bg=EDGE,height=1).pack(side="bottom",fill="x",padx=15)
        self.projects = Rows(left,self.choose)
        self.projects.pack(fill="both",expand=True)
        self.filter.trace_add("write",lambda *_:self.list_projects())

        self.right = right = tk.Frame(root,bg=PANEL,width=268)
        right.pack(side="right",fill="y")
        right.pack_propagate(False)
        feed = tk.Frame(right,bg=PANEL)
        feed.pack(fill="x",padx=18,pady=(19,10))
        label(feed,"▍",fg=SIGNAL,size=16).pack(side="left")
        label(feed,"文件动态",size=16,fg=INK,bold=True).pack(side="left")
        self.scope = tk.BooleanVar()
        self.scope_btn = label(feed,"全部卡带  ↓",fg=MINT,size=12,cursor="hand2",takefocus=1)
        self.scope_btn.pack(side="right")
        for key in ("<Button-1>","<space>"):
            self.scope_btn.bind(key,lambda e:self.scope.set(not self.scope.get()))
        self.scope.trace_add("write", lambda *_:self.list_history())
        label(right,"点击文件查看 Git 已提交版本",size=12,fg=DIM).pack(anchor="w",padx=18,pady=(0,10))
        self.history = Rows(right,lambda i:self.inspect(None),history=True)
        self.history.pack(fill="both",expand=True)

        self.main = main = tk.Frame(root,bg=BG,padx=20,pady=18)
        main.pack(fill="both",expand=True)
        bar = tk.Frame(main,bg=BG)
        bar.pack(fill="x",pady=(0,16))
        self.export_btn = Action(bar,"导出游戏",self.open_export,116,"\ue74e",True)
        self.export_btn.pack(side="right")
        self.play_btn = Action(bar,"试玩",self.play_game,98,"\ue768")
        self.play_btn.pack(side="right",padx=8)
        label(bar,textvariable=self.caption,fg=INK,face="Consolas",size=26,bold=True,bg=BG).pack(anchor="w")
        label(bar,textvariable=self.subtitle,fg=DIM,size=12,bg=BG).pack(anchor="w",pady=(3,0))

        self.tabs = Tabs(main, "\ue7f4\ue943\ue9d9\ue8b7")
        self.tabs.pack(fill="both",expand=True)
        stage = tk.Frame(self.tabs,bg=EDGE,padx=1,pady=1)
        code = tk.Frame(self.tabs,bg=PANEL)
        perf = ttk.Frame(self.tabs)
        for frame, title in ((stage, "成果预览"), (code, "文件内容"), (perf, "性能报告")):
            self.tabs.add(frame, text=title)
        self.assets = AssetView(self.tabs)
        self.tabs.add(self.assets, text="资源占用")
        info = tk.Frame(stage,bg=PANEL,padx=12,pady=9)
        info.pack(side="bottom",fill="x")
        self.expand_btn = label(info,"\ue740",size=16,fg=SOFT,face="Segoe MDL2 Assets",cursor="hand2")
        self.expand_btn.pack(side="right")
        self.expand_btn.bind("<Button-1>", lambda e:self.expand())
        Action(info,"预览提交",self.capture,100,"\ue91b",bg=PANEL,height=29).pack(side="left")
        self.mirror_btn = Action(info,"旁观窗口",self.toggle_mirror,100,"\ue7f4",bg=PANEL,height=29)
        self.mirror_btn.pack(side="left",padx=8)
        label(info,textvariable=self.origin,fg=DIM,size=12).pack(side="left",fill="x",expand=True)
        self.screen = tk.Canvas(bezel(stage),width=1,height=1,bg=DEEP,highlightthickness=0)
        self.screen.pack(fill="both", expand=True, padx=18, pady=15)
        self.screen.bind("<Configure>", lambda e:self.draw())
        self.screen.bind("<Unmap>", lambda e:self.mirror.close())
        self.screen.bind("<Map>", lambda e:self.draw())
        self.screen.bind("<Double-Button-1>",lambda e:self.expand())
        self.code = tk.Text(code,bg=PANEL,fg=INK,font=("Consolas",-15),relief="flat",padx=15,pady=12,
                            height=6,width=30,state="disabled",wrap="none",spacing1=3)
        for axis, key, view in (("horizontal", "x", self.code.xview), ("vertical", "y", self.code.yview)):
            scroll = ttk.Scrollbar(code,orient=axis,command=view)
            scroll.pack(side="bottom" if axis=="horizontal" else "right",fill="x" if axis=="horizontal" else "y")
            self.code.configure(**{key+"scrollcommand":scroll.set})
        self.code.pack(fill="both",expand=True)
        self.perf_ui(perf)
        self.schedule(1)

    def expand(self):
        self.large = not self.large
        if self.large:
            self.left.pack_forget()
            self.right.pack_forget()
        else:
            self.left.pack(side="left",fill="y",before=self.main)
            self.right.pack(side="right",fill="y",before=self.main)
        self.expand_btn.configure(text="\ue73f" if self.large else "\ue740")

    def paint_switch(self):
        c = self.switch
        c.delete("all")
        on = self.follow.get()
        plate(c,0,1,34,18,MINT if on else DARK,DEEP,STEEL)
        x = 24 if on else 10
        plate(c,x-7,3,14,14,DARK if on else SOFT,LIGHT,DEEP)

    def list_history(self):
        local = self.scope.get()
        self.scope_btn.configure(text="当前卡带  ↑" if local else "全部卡带  ↓")
        self.history.populate([(stamp,e) for stamp,e in self.events+self.recent
                               if not local or e.project==self.project],reset=True)

    def perf_ui(self, parent):
        bar = ttk.Frame(parent)
        bar.pack(fill="x", pady=(0, 8))
        Action(bar,"打开报告",self.report,113,"\ue8e5",height=34).pack(side="right")
        self.timings = []
        self.graph = tk.Canvas(parent,height=130,width=1,bg=PANEL,highlightthickness=0)
        self.graph.bind("<Configure>",lambda e:plot_timings(self.graph,self.timings))
        self.summary = tk.StringVar(value="打开本地性能报告，查看耗时与内存")
        ttk.Label(bar, textvariable=self.summary, style="Dim.TLabel").pack(side="left")
        cols = ("卡带", "P95 ms", "P99 ms", "最慢 ms", "超预算帧", "峰值 MiB")
        self.table = ttk.Treeview(parent, columns=cols, show="headings", height=5)
        for idx, name in enumerate(cols):
            self.table.heading(name, text=name)
            self.table.column(name, width=126 if not idx else 70, minwidth=50, anchor="w" if not idx else "center")
        self.table.tag_configure("warn", foreground="#ffbe75")
        self.table.tag_configure("alt", background="#191e2a")
        scroll = ttk.Scrollbar(parent, command=self.table.yview)
        self.table_scroll = scroll
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)

    def set_rows(self, rows, warnings=()):
        if any(not isinstance(name, str) or type(p95) not in (int, float)
               or not 0 <= p95 < math.inf for name, p95, *_ in rows):
            raise ValueError("卡带名或 P95 耗时无效")
        self.table.delete(*self.table.get_children())
        self.timings=rows
        self.graph.pack(fill="x",pady=(0,12),before=self.table_scroll)
        plot_timings(self.graph,rows)
        for idx,row in enumerate(rows):
            tags = ("warn",) if row[0] in warnings else ("alt",) if idx%2 else ()
            self.table.insert("", "end", values=row, tags=tags)

    def report(self, path=None):
        name = path or filedialog.askopenfilename(initialdir=OUT, filetypes=[("性能报告", "*.json")])
        if not name:
            return
        try:
            path = Path(name)
            if path.suffix.lower() != ".json" or (ROOT / "package") in path.resolve().parents:
                raise ValueError("请打开已生成的独立测试报告")
            with path.open("rb") as stream:
                data = json.loads(stream.read(2*1024**2))
            if "window_ms" in data:
                profile = data["window_ms"]
                rows = [(label, *(profile[key][p] for p in ("p95", "p99", "max")), "—", "—")
                        for key, label in (("frame","窗口整帧"),("step","运行引擎"),
                                           ("submit","提交绘制"),("swap","交换缓冲"))]
                self.table.heading("卡带", text="窗口阶段")
                self.set_rows(rows)
                self.summary.set(f"{data['title']}    /    {profile['samples']} 帧    ·    包含等待，非 GPU 独立计时")
                self.status.set(path.name)
                return
            self.table.heading("卡带", text="卡带")
            warnings = set(data["warnings"]) | set(data.get("regressions", []))
            rows = [(c["cart"], c["total"]["p95"], c["total"].get("p99","—"), c["total"]["max"],
                     c.get("over_budget","—"), c.get("working_set_peak_mib") or "—") for c in data["carts"]]
            self.set_rows(rows, warnings)
            self.summary.set(f"{len(rows)} 张卡带   ·   {len(warnings)} 提示   ·   {len(data.get('errors', {}))} 失败   ·   不含 GPU")
            self.status.set(path.name)
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as err:
            self.status.set("无法读取报告    " + str(err)[:70])

    def schedule(self, delay=INTERVAL):
        if self.timer:
            self.root.after_cancel(self.timer)
        self.timer = None if self.closed or self.paused else self.root.after(delay, self.refresh)

    def submit(self, task, done):
        if self.busy:
            self.status.set("正在读取上一次结果，请稍后重试")
            return
        self.busy = True
        future = self.pool.submit(task)

        def complete():
            if self.closed:
                return
            if not future.done():
                self.root.after(60, complete)
                return
            self.busy = False
            try:
                done(future.result())
            except Exception as err:
                self.status.set("本次读取已跳过    " + str(err)[:78])
            finally:
                if not self.busy:
                    self.schedule()
        self.root.after(60, complete)

    def refresh(self):
        self.timer = None
        if self.busy or self.paused:
            return
        self.submit(lambda: catalog(self.roots), self.receive)

    def receive(self, items):
        if self.paused:
            return
        first = self.watch.stable is None
        events = self.watch.poll(items)
        if first or events:
            self.paths = sorted({p for p, _ in self.watch.stable})
            self.list_projects()
        if first:
            for key in sorted(items, key=items.get, reverse=True)[:50]:
                stamp = datetime.fromtimestamp(items[key][0]/1e9).strftime("%m-%d %H:%M")
                self.recent.append((stamp, Change(*key, "已有", items[key])))
        if first or events:
            self.events = [(now(), e) for e in reversed(events)] + self.events
            self.events = self.events[:200]
            self.list_history()
        target = self.project
        if first:
            target = self.pending_initial or (max(items, key=items.get)[0] if items else None)
            if target not in self.paths:
                target = self.paths[0] if self.paths else None
        elif events and self.follow.get():
            target = next((e.project for e in reversed(events) if e.project in self.paths), target)
        if target != self.project:
            self.select(target)
        if first:
            self.status.set("只读模式    /    仅跟踪文件变化，不自动运行卡带")
        if events:
            self.status.set(f"{now()}    已确认 {len(events)} 个文件变化")
        self.live.set("●   观察中     " + now())
        if self.project and events and target == self.project:
            self.subtitle.set(self.describe())
            self.assets.update_files(self.entries())
        if self.mirroring:
            self.draw()
        if first and self.preview_initial:
            if self.project and self.project == self.pending_initial:
                self.capture()
            else:
                self.status.set("未找到指定卡带，未执行预览")

    def entries(self):
        return {name: stamp for (p, name), stamp in (self.watch.stable or {}).items() if p == self.project}

    def list_projects(self):
        self.filtered = [p for p in self.paths if self.filter.get().lower() in p.name.lower()]
        self.projects.populate([(p,p.parent==self.roots[-1]) for p in self.filtered],reset=True)
        self.count.configure(text=str(len(self.filtered)))
        self.highlight()

    def highlight(self):
        if self.project in self.filtered:
            self.projects.selection_set(self.filtered.index(self.project))

    def describe(self):
        entries = self.entries()
        scripts = sum(name.suffix==".lua" for name in entries)
        return f"Git 提交版    ·    {scripts} 个脚本   ·   {len(entries)-scripts} 个资源"

    def choose(self, idx):
        self.follow.set(False)
        self.select(self.filtered[idx])

    def select(self, project):
        self.project = project
        self.highlight()
        self.caption.set(project.name)
        self.assets.update_files(self.entries())
        self.subtitle.set(self.describe())
        if self.scope.get():
            self.list_history()
        self.show(None, "试玩与导出读取最新 Git 提交")
        self.text("点击右侧文件动态查看最新提交版本")
        self.schedule(20)

    def open_editor(self):
        args = [sys.executable]
        if not getattr(sys, "frozen", False):
            args.append(str(Path(__file__).resolve()))
        args.append("--edit")
        if self.project:
            args.extend(["--cart", str(self.project)])
        try:
            subprocess.Popen(args, cwd=ROOT, env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
            self.status.set("已打开编辑模式    ·    该窗口读写当前源码，请避免同时修改同一张卡带")
        except OSError as err:
            self.status.set(str(err))

    def launch(self, task, ready):
        if not self.project:
            self.status.set("请先从左侧选择一张卡带")
            return
        if self.launching:
            return
        project = self.project
        self.launching = True
        self.follow.set(False)
        self.status.set(f"正在读取 {project.name} 最新提交 …")
        future = self.pool.submit(task, project)

        def finish():
            if not future.done():
                self.root.after(60, finish)
                return
            self.launching = False
            try:
                ready(project, future.result())
            except Exception as err:
                self.status.set(str(err)[:90])
                messagebox.showerror("无法打开提交版本", f"{err}\n\n使用未提交的卡带，请点右上角「编辑模式」。",
                                     parent=self.root)
        self.root.after(60, finish)

    def play_game(self):
        if self.trial:
            self.status.set("已有独立试玩窗口，关闭它后可开始下一次试玩")
            return

        def started(project, result):
            process, work, revision = result
            self.trial = process
            self.play_btn.rename("试玩中", "\ue768")
            self.status.set(f"独立试玩    /    {project.name}    ·    Git {revision}    ·    临时存档")

            def check():
                if process.poll() is None:
                    self.root.after(350, check)
                    return
                self.trial = None
                self.play_btn.rename("试玩", "\ue768")
                work.cleanup()
                self.status.set("试玩已结束，临时副本已清理" if not process.returncode else
                                f"试玩启动失败，播放器退出码 {process.returncode}")
            check()
        self.launch(lambda project: play(self.repo, project, self.runtime), started)

    def open_export(self):
        if self.export_dialog and self.export_dialog.root.winfo_exists():
            self.export_dialog.root.lift()
            return

        def prepare(project):
            work = tempfile.TemporaryDirectory(prefix="phos-export-")
            try:
                return work, *snapshot(self.repo, project, Path(work.name))
            except Exception:
                work.cleanup()
                raise

        def show_dialog(project, args):
            self.status.set(f"导出    /    {project.name}    ·    Git {args[2]}")
            self.export_dialog = SnapshotExport(self.root, *args, self.runtime)
        self.launch(prepare, show_dialog)

    def toggle_mirror(self):
        self.mirroring = not self.mirroring
        self.mirror_btn.rename("停止旁观" if self.mirroring else "旁观窗口","\ue71a" if self.mirroring else "\ue7f4")
        if self.mirroring:
            self.tabs.select(0)
        else:
            self.mirror.close()
        self.draw()

    def capture(self):
        if not self.project or self.busy:
            self.status.set("请先选择卡带并等待本轮扫描完成")
            return
        if self.mirroring:
            self.toggle_mirror()
        project = self.project
        if not (self.runtime / "phosphor_player.exe").is_file():
            self.status.set("缺少隔离播放器。请先运行 python tools/package_builder.py")
            return
        self.status.set("读取最新 Git 提交，在临时目录离线运行 60 帧 …")
        def ready(result):
            if project == self.project:
                image, title, revision = result
                self.show(image, f"Git  {revision}    /    {title}    ·    第 60 帧    ·    {now()}")
                self.tabs.select(0)
                self.status.set("预览结束    ·    临时副本和存档已清理")
        self.submit(lambda: preview(self.repo, project, self.runtime), ready)

    def text(self, content):
        self.code.configure(state="normal")
        self.code.delete("1.0", "end")
        self.code.insert("1.0", content)
        if ".lua " in content.partition("\n")[0]:
            for tag,color in (("comment","#8095ab"),("literal","#f8c788"),("key","#b098f6"),("api",MINT)):
                self.code.tag_configure(tag, foreground=color)
            tokens = (r"(?P<comment>--[^\n]*)|(?P<literal>\"[^\"\n]*\"|'[^'\n]*')|"
                      r"(?P<key>\b(?:and|break|do|else|elseif|end|false|for|function|if|in|local|nil|not|or|repeat|return|then|true|until|while)\b)|"
                      r"(?P<api>\bphos(?:\.\w+)*)")
            for n,line in enumerate(content[:65536].splitlines()[2:], 3):
                for m in re.finditer(tokens,line):
                    self.code.tag_add(m.lastgroup,f"{n}.{m.start()}",f"{n}.{m.end()}")
        self.code.configure(state="disabled")

    def inspect(self, event):
        selection = self.history.curselection()
        events = self.history.rows
        if not selection or selection[0] >= len(events) or self.busy:
            return
        _, change = events[selection[0]]
        self.follow.set(False)
        if change.project != self.project:
            self.select(change.project)
        if self.mirroring:
            self.toggle_mirror()
        def display(result):
            if self.project != change.project:
                return
            revision, blobs = result
            data = blobs[change.name]
            label = f"Git  {revision}    /    {change.name.as_posix()}    ·    已提交版本"
            if change.name.suffix.lower() in (".png", ".jpg", ".jpeg"):
                self.tabs.select(0)
                self.show(load_image(data), label)
            elif change.name.suffix.lower() not in (".wav", ".ogg"):
                self.tabs.select(1)
                self.text(label + "\n\n" + data[:512*1024].decode("utf-8-sig", "replace"))
            self.status.set(label)
        self.submit(lambda: committed(self.repo, change.project, change.name), display)

    def show(self, image, label):
        self.image = image
        self.label = label
        self.origin.set(label)
        self.draw()

    def draw(self):
        c = self.screen
        w, h = c.winfo_width(), c.winfo_height()
        c.delete("all")
        c.scene = self.photo = None
        if self.mirroring and c.winfo_ismapped() and not self.paused:
            if self.mirror.connect(c):
                self.mirror.position(c)
                self.origin.set("实时旁观    /    " + self.mirror.name + "    ·    与左侧所选项目无关")
                return
            self.origin.set("等待本仓库中已打开的游戏窗口，不会自动启动游戏")
            c.create_text(w/2, h/2, fill=INK, text="正在等待游戏窗口", font=("Microsoft YaHei UI", 14))
            return
        self.origin.set(getattr(self, "label", ""))
        if self.image is None:
            if min(w,h)>1:
                idle_art(c,w,h,UI,self.project is not None)
            return
        ratio = min(w/self.image.width, h/self.image.height)
        size = tuple(max(1, round(n*ratio)) for n in self.image.size)
        method = Image.Resampling.NEAREST if ratio >= 1 else Image.Resampling.LANCZOS
        self.photo = ImageTk.PhotoImage(self.image.resize(size, method))
        c.create_image(w/2, h/2, image=self.photo)

    def toggle(self):
        self.paused = not self.paused
        self.pause_btn.rename("继续观察" if self.paused else "暂停观察","\ue768" if self.paused else "\ue769")
        self.light.configure(fg=DIM if self.paused else MINT)
        self.live.set("已暂停" if self.paused else "●  只读观察")
        self.mirror.close()
        self.draw()
        self.schedule(1)

    def close(self):
        if self.launching or self.trial:
            self.status.set("正在准备快照或试玩中，请先关闭试玩窗口")
            return
        if self.export_dialog and self.export_dialog.root.winfo_exists():
            self.export_dialog.root.lift()
            return
        self.closed = True
        self.mirror.close()
        self.schedule()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cart", type=Path, help="卡带源码目录")
    parser.add_argument("--preview", action="store_true", help="配合 --cart，预览该卡带最新提交")
    parser.add_argument("--edit", action="store_true", help="打开编辑模式，试玩与导出当前源码")
    args = parser.parse_args()
    if args.preview and (not args.cart or args.edit):
        parser.error("--preview 需要 --cart，且不可与 --edit 同用")
    initial = args.cart.resolve() if args.cart else None
    root = tk.Tk()
    if not CARTS.is_dir() or not EXAMPLES.is_dir():
        root.withdraw()
        messagebox.showerror("PHOSPHOR Builder", "请在源码仓库的 build 目录中使用此程序")
        root.destroy()
        return
    if args.edit:
        Studio(root, initial=initial)
    else:
        os.chdir(tempfile.gettempdir())
        view = Builder(root, initial=initial)
        view.preview_initial = args.preview
    root.mainloop()


if __name__ == "__main__":
    main()
