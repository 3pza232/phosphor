"""独立工作台。默认只读观察，可用 --edit 显式启动原来的编辑器。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import os
from pathlib import Path
import tempfile
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from builder_watch import Change, Watch, catalog, committed, load_image, preview
from builder_mirror import Mirror
from studio import BUILD, CARTS, DIM, EXAMPLES, INK, MINT, PANEL, ROOT, SURFACE, Studio, listing, theme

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


class Builder:
    def __init__(self, root, roots=(CARTS, EXAMPLES), initial=None, repo=ROOT, runtime=RUNTIME):
        self.root, self.roots = root, roots
        self.project, self.pending_initial = None, initial
        self.preview_initial = False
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
        root.geometry("1160x760")
        root.minsize(920, 620)
        theme(root)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<F5>", lambda event: self.capture())
        header = ttk.Frame(root, padding=(20, 14))
        header.pack(fill="x")
        ttk.Label(header, text="▤ PHOSPHOR", style="Logo.TLabel").pack(side="left")
        ttk.Label(header, text="   /   BUILDER", style="Dim.TLabel").pack(side="left")
        self.pause_btn = ttk.Button(header, text="暂停观察", command=self.toggle)
        self.pause_btn.pack(side="right")
        ttk.Label(header, textvariable=self.live, foreground=MINT).pack(side="right", padx=16)
        footer = ttk.Frame(root, padding=(20, 12))
        footer.pack(side="bottom", fill="x")
        ttk.Label(footer, text="本机文件   /   每 2 秒检查", style="Dim.TLabel").pack(side="right")
        ttk.Label(footer, textvariable=self.status, style="Dim.TLabel").pack(side="left")
        left = ttk.Frame(root, width=245, padding=(20, 0, 10, 0))
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        ttk.Checkbutton(left, text="跟随最近变更的卡带", variable=self.follow).pack(anchor="w", pady=(2, 12))
        line = ttk.Frame(left)
        line.pack(fill="x", pady=(0, 10))
        ttk.Label(line, text="筛选  ", style="Dim.TLabel").pack(side="left")
        ttk.Entry(line, textvariable=self.filter).pack(fill="x")
        self.projects = listing(left, 19, self.choose)
        self.filter.trace_add("write", lambda *_: self.list_projects())
        main = ttk.Frame(root, padding=(10, 0, 20, 0))
        main.pack(side="left", fill="both", expand=True)
        bar = ttk.Frame(main)
        bar.pack(fill="x")
        ttk.Button(bar, text="预览最新提交", style="Go.TButton", command=self.capture).pack(side="right")
        self.mirror_btn = ttk.Button(bar, text="旁观游戏窗口", command=self.toggle_mirror)
        self.mirror_btn.pack(side="right", padx=8)
        ttk.Label(bar, textvariable=self.caption, style="Title.TLabel").pack(side="left")
        ttk.Label(main, textvariable=self.subtitle, style="Dim.TLabel").pack(anchor="w", pady=(3, 8))
        self.tabs = ttk.Notebook(main)
        self.tabs.pack(fill="both", expand=True)
        stage = ttk.Frame(self.tabs)
        code = ttk.Frame(self.tabs)
        perf = ttk.Frame(self.tabs, padding=10)
        for frame, title in ((stage, "成果预览"), (code, "文件内容"), (perf, "性能报告")):
            self.tabs.add(frame, text=title)
        ttk.Label(stage, textvariable=self.origin, foreground=DIM).pack(side="bottom", anchor="w", pady=(6, 0))
        self.screen = tk.Canvas(stage, bg=PANEL, highlightthickness=0)
        self.screen.pack(fill="both", expand=True)
        self.screen.bind("<Configure>", lambda e: self.draw())
        self.screen.bind("<Unmap>", lambda e: self.mirror.close())
        self.screen.bind("<Map>", lambda e: self.draw())
        self.code = tk.Text(code, bg=PANEL, fg=INK, font=("Consolas", 11), relief="flat", padx=14,
                            pady=12, height=6, width=40, state="disabled", wrap="none")
        self.code.pack(fill="both", expand=True)
        self.perf_ui(perf)
        line = ttk.Frame(main)
        line.pack(fill="x", pady=(12, 6))
        ttk.Label(line, text="文件动态", foreground=MINT).pack(side="left")
        ttk.Label(line, text="点击查看 Git 已提交版本    ·    包含所有写入者", style="Dim.TLabel").pack(side="right")
        self.history = tk.Listbox(main, height=6, bg=PANEL, fg=INK, bd=8, relief="flat",
                                  font=("Consolas", 10), highlightthickness=0, exportselection=False,
                                  selectbackground="#254860", selectforeground=MINT, activestyle="none")
        self.history.pack(fill="x")
        self.history.insert("end", "正在整理最近保存的文件")
        self.history.bind("<<ListboxSelect>>", self.inspect)
        self.schedule(1)

    def perf_ui(self, parent):
        bar = ttk.Frame(parent)
        bar.pack(fill="x", pady=(0, 8))
        ttk.Button(bar, text="打开报告", command=self.report).pack(side="right")
        self.summary = tk.StringVar(value="选择 perf_budget.py 生成的 JSON。这里不会启动测试。")
        ttk.Label(bar, textvariable=self.summary, style="Dim.TLabel").pack(side="left")
        style = ttk.Style(self.root)
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=INK, rowheight=26)
        style.configure("Treeview.Heading", background=SURFACE, foreground=INK)
        cols = ("卡带", "P95 ms", "P99 ms", "最慢 ms", "超预算帧", "峰值 MiB")
        self.table = ttk.Treeview(parent, columns=cols, show="headings", height=5)
        for idx, name in enumerate(cols):
            self.table.heading(name, text=name)
            self.table.column(name, width=150 if not idx else 85, anchor="w" if not idx else "center")
        self.table.tag_configure("warn", foreground="#ffbe75")
        scroll = ttk.Scrollbar(parent, command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)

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
                self.table.delete(*self.table.get_children())
                self.table.heading("卡带", text="窗口阶段")
                for row in rows:
                    self.table.insert("", "end", values=row)
                self.summary.set(f"{data['title']}    /    {profile['samples']} 帧    ·    包含等待，非 GPU 独立计时")
                self.status.set(path.name)
                return
            self.table.heading("卡带", text="卡带")
            warnings = set(data["warnings"]) | set(data.get("regressions", []))
            rows = [(c["cart"], c["total"]["p95"], c["total"].get("p99","—"), c["total"]["max"],
                     c.get("over_budget","—"), c.get("working_set_peak_mib") or "—") for c in data["carts"]]
            self.table.delete(*self.table.get_children())
            for row in rows:
                self.table.insert("", "end", values=row, tags=("warn",) if row[0] in warnings else ())
            self.summary.set(f"逻辑与绘制   /   {len(rows)} 张卡带    {len(warnings)} 项提示    "
                             f"{len(data.get('errors', {}))} 项失败    ·    不含 GPU 呈现")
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
            self.history.delete(0, "end")
            for stamp, event in self.events + self.recent:
                self.history.insert("end", f"{stamp:<12}   {event.action}    {event.project.name:<19} {event.name.as_posix()}")
                if event.action == "已有":
                    self.history.itemconfigure("end", foreground=DIM)
                else:
                    self.history.itemconfigure("end", foreground=MINT)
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
            self.status.set("已建立只读索引    ·    不打开工作树内的源码，不启动游戏")
        if events:
            self.status.set(f"{now()}    已确认 {len(events)} 个文件变化")
        self.live.set("●  只读观察    " + now())
        if self.project:
            self.subtitle.set(f"{len(self.entries())} 个源文件与资源    /    工作区仅观察文件变化")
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
        self.projects.delete(0, "end")
        for p in self.filtered:
            self.projects.insert("end", ("◇ " if p.parent == self.roots[-1] else "  ") + p.name)
        self.highlight()

    def highlight(self):
        self.projects.selection_clear(0, "end")
        if self.project in self.filtered:
            idx = self.filtered.index(self.project)
            self.projects.selection_set(idx)
            self.projects.see(idx)

    def choose(self, idx):
        self.follow.set(False)
        self.select(self.filtered[idx])

    def select(self, project):
        self.project = project
        self.highlight()
        self.caption.set(project.name)
        self.subtitle.set(f"{len(self.entries())} 个源文件与资源")
        self.show(None, "实时窗口显示当前运行画面    ·    提交预览使用隔离副本")
        self.text("点击下方文件动态查看最新提交版本")
        self.schedule(20)

    def toggle_mirror(self):
        self.mirroring = not self.mirroring
        self.mirror_btn.configure(text="停止旁观" if self.mirroring else "旁观游戏窗口")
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
        self.code.configure(state="disabled")

    def inspect(self, event):
        selection = self.history.curselection()
        events = self.events + self.recent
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
            c.create_text(w/2, h/2-16, fill=INK, text="查看运行画面或已提交的成果", font=("Microsoft YaHei UI", 14, "bold"))
            c.create_text(w/2, h/2+20, fill=DIM, text="旁观现有游戏窗口，或从最新 Git 提交生成隔离快照")
            return
        ratio = min(w/self.image.width, h/self.image.height)
        size = tuple(max(1, round(n*ratio)) for n in self.image.size)
        method = Image.Resampling.NEAREST if ratio >= 1 else Image.Resampling.LANCZOS
        self.photo = ImageTk.PhotoImage(self.image.resize(size, method))
        c.create_image(w/2, h/2, image=self.photo)

    def toggle(self):
        self.paused = not self.paused
        self.pause_btn.configure(text="继续观察" if self.paused else "暂停观察")
        self.live.set("已暂停" if self.paused else "●  只读观察")
        self.mirror.close()
        self.draw()
        self.schedule(1)

    def close(self):
        self.closed = True
        self.mirror.close()
        self.schedule()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cart", type=Path, help="卡带源码目录")
    parser.add_argument("--preview", action="store_true", help="配合 --cart，预览该卡带最新提交")
    parser.add_argument("--edit", action="store_true", help="打开可写的原工作台")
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
