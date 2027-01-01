"""PHOSPHOR Editor。项目登记与工具独立，自动观察读取文件元数据、Git 状态与 SDK 事件记录。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import math
import os
from pathlib import Path
import tempfile
import time
import wave
import sys
import tkinter as tk
from tkinter import filedialog, font, messagebox, simpledialog, ttk

from PIL import Image, ImageTk

from editor_watch import Change, Watch, Library, catalog, shared_read, play, preview, snapshot, load_image
from editor_mirror import Mirror
from editor_export import BUILD, ROOT, ExportPanel
from editor_map import MapEditor
from editor_code import CodeView, TEXT, LIMIT
from editor_colors import switch
import editor_settings as preferences
from editor_media import Media
from editor_trace import TraceView
from editor_timeline import ActivityList, Timeline
from editor_art import landscape, pixel_icon
from editor_follow import Follow, ScriptChange
from editor_colors import colors as palette
from editor_ui import (
    UI,
    Action,
    AssetView,
    SourceView,
    Rows,
    ProjectTree,
    Tabs,
    fit_tail,
    project_title,
    label,
    plot_timings,
    theme,
)
from project_sdk import create_project, project_root, call, player_token
from product_paths import WORK, INSTALLED, DEVKIT, CONTENT

OUT = WORK
RUNTIME = Path(sys._MEIPASS) / "runtime" if getattr(sys, "frozen", False) and not INSTALLED else BUILD
ICON = Path(__file__).parent / "art/phosphor-editor.ico"
DATABASE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "PHOSPHOR/projects.sqlite"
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
        win.title("PHOSPHOR Editor    /    导出游戏")
        win.protocol("WM_DELETE_WINDOW", self.close)
        # 预留 Web 试玩广告的商店链接、字体选项和格式提示。
        win.minsize(750, 580)
        win.configure(bg=palette.BG)
        win.geometry(
            f"820x590+{max(0, parent.winfo_rootx() + (parent.winfo_width() - 820) // 2)}"
            f"+{max(0, parent.winfo_rooty() + (parent.winfo_height() - 590) // 2)}"
        )
        header = tk.Frame(win, bg=palette.PANEL, padx=22, pady=16)
        header.pack(fill="x")
        label(header, "\ue74e", face="Segoe MDL2 Assets", size=18, fg=palette.MINT).pack(side="left", padx=(0, 10))
        label(header, "导出游戏", size=18, fg=palette.INK, bold=True).pack(side="left")
        label(header, revision, size=13).pack(side="right")
        self.caption = tk.StringVar(value=project.name)
        project_title(header, self.caption, size=14, fg=palette.DIM).pack(side="left", padx=15, fill="x", expand=True)
        self.message = tk.StringVar(value="使用打开此窗口时的项目副本，导出期间可以继续开发")
        footer = tk.Frame(win, bg=palette.PANEL, padx=22, pady=10)
        footer.pack(side="bottom", fill="x")
        label(footer, textvariable=self.message, fg=palette.SOFT, width=1).pack(fill="x")
        form = ttk.Frame(win, padding=(22, 13))
        form.pack(fill="both", expand=True)
        self.make_export(form)
        win.grab_set()

    def ready(self):
        return self.job is None

    def close(self):
        if self.job:
            self.message.set("导出完成后可关闭窗口")
            return
        self.signing.clear()
        self.worker.shutdown(wait=False)
        self.work.cleanup()
        self.root.destroy()


class Editor:
    def __init__(self, root, initial=None, database=DATABASE, runtime=RUNTIME):
        self.root, self.runtime = root, runtime
        self.preference_path = Path(database).with_name("editor-settings.json")
        self.options = preferences.load(self.preference_path)
        palette.apply(self.options["theme"])
        self.library = Library(database)
        self.paths = self.library.paths()
        self.project = None
        self.states = {}
        self.git_cache = {}
        self.source = tk.StringVar(value="当前工作区")
        self.trial = self.export_dialog = None
        self.launching = False
        self.mirror = Mirror(BUILD, CONTENT if INSTALLED else None)
        self.mirroring = False
        self.follow = self.player_target = None
        self.next_catalog = 0
        self.watch = Watch()
        self.pool = ThreadPoolExecutor(max_workers=1, initializer=lower_priority)
        self.busy = self.paused = self.closed = False
        self.image = self.photo = self.timer = None
        self.events = []
        self.status = tk.StringVar(value="自动观察只读")
        self.caption = tk.StringVar()
        self.subtitle = tk.StringVar()
        self.origin = tk.StringVar()
        self.live = tk.StringVar(value="●  正在观察")
        self.large = False
        root.title("PHOSPHOR Editor")
        root.iconbitmap(default=str(ICON))
        root.geometry(
            f"{min(1380, root.winfo_screenwidth() - 64)}x{min(840, root.winfo_screenheight() - 96)}"
        )
        root.minsize(1040, 620)
        theme(root)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<KeyPress>", self.shortcut)
        for key, command in (("<Control-z>", self.undo), ("<Control-y>", self.redo)):
            root.bind(key, command)
        header = tk.Frame(root, bg=palette.PANEL, padx=20, pady=12)
        header.pack(fill="x")
        self.logo = pixel_icon(header, "brand", 4)
        self.standby = landscape(root, 3)
        label(header, image=self.logo).pack(side="left", padx=(0, 3))
        label(header, "PHOSPHOR", face="Segoe UI", fg=palette.INK, size=17, bold=True).pack(side="left")
        label(header, "EDITOR", face="Segoe UI", fg=palette.DIM, size=12, bold=True).pack(side="left", padx=(6, 20))
        self.back = Action(header, "项目总览", self.home, 113, "\ue72b", bg=palette.PANEL, height=34)
        self.follow_btn = Action(header, "跟随 Agent", self.toggle_follow, 128, "\ue7f4", bg=palette.PANEL, height=34)
        self.pause_btn = Action(header, "暂停观察", self.toggle, 110, "\ue769", bg=palette.PANEL, height=34)
        Action(header, "设置", self.settings, 84, "\ue713", bg=palette.PANEL, height=34).pack(side="right", padx=(8, 0))
        self.pause_btn.pack(side="right")
        self.light = label(header, textvariable=self.live, fg=palette.MINT)
        self.light.pack(side="right", padx=18)
        tk.Frame(root, bg=palette.EDGE, height=1).pack(fill="x")
        footer = tk.Frame(root, bg=palette.PANEL, padx=18, pady=8)
        footer.pack(side="bottom", fill="x")
        self.shortcuts = label(footer, size=12, fg=palette.DIM)
        self.shortcuts.pack(side="right")
        project_title(footer, self.status, fg=palette.SOFT, size=12, bold=False).pack(
            side="left", fill="x", expand=True, padx=(0, 20)
        )
        self.home_page = ttk.Frame(root)
        self.build_home()
        self.detail = ttk.Frame(root)
        self.left = left = tk.Frame(self.detail, bg=palette.PANEL, width=256)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        self.tree_title = title = tk.Frame(left, bg=palette.PANEL)
        self.timeline = Timeline(left, header, self.browse_event, self.toggle_pin)
        title.pack(fill="x", padx=15, pady=15)
        label(title, "项目文件", size=15, bold=True, fg=palette.INK).pack(side="left")
        label(title, "打开目录 ↗", fg=palette.MINT, cursor="hand2").pack(side="right")
        title.winfo_children()[-1].bind("<Button-1>", lambda _: os.startfile(self.project))
        self.tree = ProjectTree(left)
        scroll = ttk.Scrollbar(left, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True, padx=(6, 0))
        self.tree.bind("<<TreeviewSelect>>", self.inspect)
        self.tree.bind("<Return>", self.inspect)
        self.tree.bind("<Double-1>", self.open_external)
        self.tree.bind("<Button-3>", self.file_menu)
        self.tree.bind("<Button-1>", self.reselect, add="+")
        self.main = main = tk.Frame(self.detail, bg=palette.BG, padx=20, pady=16)
        main.pack(fill="both", expand=True)
        bar = tk.Frame(main, bg=palette.BG)
        bar.pack(fill="x", pady=(0, 10))
        self.export_btn = Action(bar, "导出游戏", self.open_export, 113, "\ue898", True)
        self.export_btn.pack(side="right")
        self.play_btn = Action(bar, "试玩", self.play_game, 86, "\ue768")
        self.play_btn.pack(side="right", padx=7)
        Action(bar, "检查", self.check, 86, "\ue73e").pack(side="right")
        ttk.Combobox(
            bar, values=("当前工作区", "Git 已提交"), state="readonly", width=12, textvariable=self.source
        ).pack(side="right", padx=10)
        project_title(bar, self.caption, fg=palette.INK, face="Segoe UI", size=23, bg=palette.BG).pack(fill="x")
        label(bar, textvariable=self.subtitle, fg=palette.DIM, size=12, bg=palette.BG).pack(anchor="w", pady=(3, 0))
        self.tabs = Tabs(main, "\ue7f4\ue943\ue9d9\ue8b7\ue91b\ue9f9", self.pin_view)
        self.tabs.pack(fill="both", expand=True)
        stage = tk.Frame(self.tabs, bg=palette.EDGE, padx=1, pady=1)
        self.files_page = tk.Frame(self.tabs, bg=palette.BG)
        self.source_view = SourceView(self.files_page, self.pin_view)
        self.source_view.pack(fill="both", expand=True)
        stub = self.runtime / "devkit/phos.lua"
        self.code_view = CodeView(self.files_page, self.pin_view, self.status.set, lambda: self.schedule(1),
                                  self.options, stub if stub.is_file() else DEVKIT / "phos.lua", self.shortcut)
        self.code_draft = Action(self.files_page, "返回未保存的文本", self.show_code, 172, "\ue72b")
        self.draft = Action(self.files_page, "返回未保存的地图", self.show_draft, 172, "\ue72b")
        perf = ttk.Frame(self.tabs)
        self.tabs.add(stage, text="游戏预览")
        self.tabs.add(self.files_page, text="文件内容")
        self.tabs.add(perf, text="性能报告", tool=True)
        self.assets = AssetView(self.tabs)
        self.tabs.add(self.assets, text="资源占用", tool=True)
        self.media = Media(self.tabs, self.status.set)
        self.editor = None
        self.activity_page = activity = ttk.Frame(self.tabs)
        actions = ttk.Frame(activity)
        actions.pack(fill="x", pady=(0, 12))
        Action(actions, "复制 MCP 配置", self.copy_mcp, 144, "\ue8c8").pack(side="right")
        label(actions, "双击高亮记录查看预览截图或逐步验收结果", bg=palette.BG, fg=palette.DIM).pack(side="left")
        self.activity = ActivityList(activity)
        self.tabs.add(self.media, text="媒体", tool=True)
        scroller = ttk.Scrollbar(activity, command=self.activity.yview)
        self.activity.configure(yscrollcommand=scroller.set)
        scroller.pack(side="right", fill="y")
        self.activity.pack(fill="both", expand=True)
        self.trace = TraceView(activity, self.pin_view)
        self.activity.bind("<Double-1>", lambda e: self.show_artifact(self.activity.identify_row(e.y)))
        self.activity.bind("<Return>", lambda e: self.show_artifact(self.activity.focus()))
        self.tabs.add(activity, text="开发记录")
        info = tk.Frame(stage, bg=palette.PANEL, padx=12, pady=9)
        info.pack(side="bottom", fill="x")
        self.expand_btn = label(info, "\ue740", size=16, fg=palette.SOFT, face="Segoe MDL2 Assets", cursor="hand2")
        self.expand_btn.pack(side="right")
        self.expand_btn.bind("<Button-1>", lambda e: self.expand())
        Action(info, "预览画面", self.capture, 100, "\ue91b", bg=palette.PANEL, height=29).pack(side="left")
        self.mirror_btn = Action(info, "旁观窗口", self.toggle_mirror, 100, "\ue7f4", bg=palette.PANEL, height=29)
        self.mirror_btn.pack(side="left", padx=8)
        label(info, textvariable=self.origin, fg=palette.DIM, size=12).pack(side="left", fill="x", expand=True)
        self.screen = tk.Canvas(stage, width=1, height=1, bg=palette.DEEP, highlightthickness=0)
        self.screen.pack(fill="both", expand=True)
        self.screen.bind("<Configure>", lambda e: self.draw())
        self.screen.bind("<Unmap>", lambda e: self.mirror.close())
        self.screen.bind("<Map>", lambda e: self.draw())
        self.screen.bind("<Double-Button-1>", lambda e: self.expand())
        self.screen.tag_bind("preview", "<Button-1>", lambda _: self.capture())
        for widget in (self.trace.rows, self.trace.layer, self.trace.text, self.activity):
            for gesture in ("<ButtonPress-1>", "<KeyPress>", "<MouseWheel>"):
                widget.bind(gesture, self.pin_view, add="+")
        self.perf_ui(perf)
        self.home()
        if initial:
            self.register(initial)
        self.schedule(1)

    def settings(self):
        return preferences.settings(self.root, self.options, self.apply_settings)

    def apply_settings(self, data):
        preferences.store(self.preference_path, data)
        self.options = data
        switch(self.root, data["theme"])
        theme(self.root)
        self.code_view.configure_editor(data)
        if self.editor:
            self.editor.shortcut_hint(data["save"])
        self.update_shortcuts()
        self.draw()
        self.status.set("编辑器设置已保存")

    def update_shortcuts(self):
        o = self.options
        self.shortcuts.configure(text=(
            f"{o['save']} 保存    ·    {o['preview']} 预览    ·    {o['play']} 试玩    ·    "
            f"{o['export']} 导出    ·    {o['expand']} 展开" if self.project else
            "Ctrl+F 搜索    ·    Enter 进入    ·    右键管理"))

    def shortcut(self, event):
        key = preferences.keystroke(event)
        if key == "Escape" and self.large:
            self.expand()
            return "break"
        if not self.project:
            return
        if key == self.options["save"]:
            if self.map_active():
                self.editor.save()
            elif self.tabs.select() == str(self.files_page) and self.code_view.winfo_manager():
                self.code_view.save()
            return "break"
        for action, callback in (("preview", self.capture), ("play", self.play_game),
                                 ("export", self.open_export), ("expand", self.expand)):
            if key == self.options[action]:
                callback()
                return "break"

    def undo(self, event):
        if self.map_active():
            self.editor.undo()

    def redo(self, event):
        if self.map_active():
            self.editor.redo()

    def expand(self):
        if not self.project:
            return
        self.large = not self.large
        if self.large:
            self.left.pack_forget()
        else:
            self.left.pack(side="left", fill="y", before=self.main)
        self.expand_btn.configure(text="\ue73f" if self.large else "\ue740")

    def copy_mcp(self):
        if INSTALLED:
            from installed_tools import mcp_config
            try:
                spec = mcp_config(self.project)
            except (ValueError, OSError) as error:
                self.status.set(str(error))
                return
        else:
            entry = self.project / "dev/phos.py"
            if not entry.is_file():
                self.status.set("缺少项目启动器 dev/phos.py")
                return
            spec = {"command": "python", "args": [str(entry), "mcp"]}
        config = {"mcpServers": {"phosphor": spec}}
        self.root.clipboard_clear()
        self.root.clipboard_append(json.dumps(config, ensure_ascii=False, indent=2))
        self.status.set("已复制本项目的 stdio MCP 配置")

    def build_home(self):
        self.right = right = tk.Frame(self.home_page, bg=palette.PANEL, width=288)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)
        label(right, "文件动态", size=16, fg=palette.INK, bold=True).pack(anchor="w", padx=18, pady=(20, 6))
        label(right, "全部项目   /   双击定位文件", size=12, fg=palette.DIM).pack(
            anchor="w", padx=18, pady=(0, 12)
        )
        self.history = Rows(right, self.jump)
        self.history.pack(fill="both", expand=True)
        home = ttk.Frame(self.home_page, padding=(28, 24))
        home.pack(fill="both", expand=True)
        self.home_title = title = ttk.Frame(home)
        label(title, "项目总览", size=23, bg=palette.BG, fg=palette.INK, bold=True).pack(side="left", padx=(0, 12))
        self.count = label(title, size=13, bg=palette.BG, fg=palette.DIM)
        self.count.pack(side="left")
        Action(title, "新建项目", self.create, 116, "\ue710", True).pack(side="right")
        Action(title, "导入项目", self.import_project, 116, "\ue8e5").pack(side="right", padx=8)
        self.query = tk.StringVar()
        search = tk.Frame(title, bg=palette.PANEL, highlightbackground=palette.EDGE, highlightthickness=1)
        search.pack(side="right", padx=(8, 12), fill="y")
        label(search, "\ue721", face="Segoe MDL2 Assets", fg=palette.DIM).pack(side="left", padx=9)
        self.search = tk.Entry(search, textvariable=self.query, width=14, font=(UI, -13),
                               bg=palette.PANEL, fg=palette.INK, insertbackground=palette.MINT, relief="flat", highlightthickness=0)
        self.search.pack(side="left")
        self.placeholder = label(self.search, "搜索名称或路径", fg=palette.DIM, size=13, cursor="xterm")
        self.placeholder.bind("<Button-1>", lambda _: self.search.focus_set())
        self.search.bind("<FocusIn>", lambda _: self.placeholder.place_forget())
        self.search.bind("<FocusOut>", lambda _: self.search_hint())
        self.search.bind("<Escape>", lambda _: self.query.set(""))
        self.search.bind("<Return>", lambda _: self.open_selected())
        self.clear_query = label(search, "\ue711", face="Segoe MDL2 Assets", fg=palette.DIM, cursor="hand2", size=11)
        self.clear_query.bind("<Button-1>", lambda _: self.query.set(""))
        self.clear_query.pack(side="right", padx=8)
        self.root.bind("<Control-f>", self.focus_search)
        self.query.trace_add("write", lambda *_: self.filter_home())
        self.listing = ttk.Treeview(
            home,
            style="Projects.Treeview",
            columns=("name", "path", "git", "updated"),
            show="headings",
            selectmode="browse",
        )
        for key, text, width in (
            ("name", "项目", 158),
            ("path", "位置", 270),
            ("git", "版本控制", 138),
            ("updated", "最近修改", 130),
        ):
            self.listing.heading(key, text=text, anchor="w")
            self.listing.column(key, width=width, minwidth=60, stretch=key == "path", anchor="w")
        self.listing.tag_configure("odd", background=palette.ALT)
        self.listing.tag_configure("missing", foreground=palette.FAIL)
        self.listing.bind("<<TreeviewSelect>>", self.describe_selection)
        self.listing.bind("<Double-1>", self.open_row)
        self.listing.bind("<Return>", lambda _: self.open_selected())
        self.listing.bind("<Button-3>", self.context)
        self.path_face = font.Font(self.root, family=UI, size=-14)
        self.listing.bind("<Configure>", lambda _: self.root.after_idle(self.fit_paths))
        self.listing.bind("<ButtonRelease-1>", lambda _: self.root.after_idle(self.fit_paths))
        self.empty = tk.Frame(home, bg=palette.PANEL)
        center = tk.Frame(self.empty, bg=palette.PANEL)
        center.place(relx=0.5, rely=0.47, anchor="center")
        self.home_icon = self.standby
        label(center, image=self.home_icon).pack()
        label(center, "开始一个游戏项目", fg=palette.INK, bold=True, size=20).pack(pady=(10, 6))
        label(center, "选择任意目录创建项目，或导入已有的 Lua 卡带", size=14, fg=palette.DIM).pack()
        group = tk.Frame(center, bg=palette.PANEL)
        group.pack(pady=24)
        Action(group, "新建项目", self.create, 124, "\ue710", True, bg=palette.PANEL).pack(side="left")
        Action(group, "导入项目", self.import_project, 124, "\ue8e5", bg=palette.PANEL).pack(side="left", padx=9)
        Action(group, "打开示例", lambda: self.import_project(True), 124, "\ue8b7", bg=palette.PANEL).pack(
            side="left"
        )
        self.home_scroll = ttk.Scrollbar(home, command=self.listing.yview)
        self.listing.configure(yscrollcommand=self.home_scroll.set)
        self.home_actions = bottom = tk.Frame(home, bg=palette.PANEL, padx=16, pady=15)
        Action(bottom, "进入并跟随", lambda: self.open_selected(follow=True), 138, "\ue7f4", True, bg=palette.PANEL).pack(side="right")
        Action(bottom, "进入项目", self.open_selected, 110, "\ue72a", bg=palette.PANEL).pack(side="right", padx=8)
        self.thumb = landscape(bottom, 1)
        label(bottom, image=self.thumb).pack(side="left", padx=(0, 14))
        self.selected_name = tk.StringVar()
        project_title(bottom, self.selected_name, size=16, fg=palette.INK).pack(fill="x")
        self.home_summary = label(bottom, size=12, fg=palette.DIM)
        self.home_summary.pack(fill="x", pady=(4, 0))
        self.file_counts = {}
        self.latest = {}
        self.no_results = label(self.listing, "没有匹配的项目，按 Esc 清空搜索", fg=palette.DIM)

    def focus_search(self, event):
        if not self.project and self.paths:
            self.search.focus_set()
            self.search.selection_range(0, "end")

    def search_hint(self):
        self.clear_query.configure(fg=palette.DIM if self.query.get() else palette.PANEL)
        if not self.query.get() and self.root.focus_get() != self.search:
            self.placeholder.place(x=0, rely=0.5, anchor="w")
        else:
            self.placeholder.place_forget()

    def describe_selection(self, event=None):
        selected = self.listing.selection()
        if not selected:
            return
        project = Path(selected[0])
        self.selected_name.set(project.name)
        files, scripts = self.file_counts.get(project, (0, 0))
        detail = f"{files} 个文件    ·    {scripts} 个 Lua 脚本"
        self.home_summary.configure(text=detail if files else self.states.get(project, ("读取中", {}))[0])

    def fit_paths(self):
        width = self.listing.column("path", "width") - 24
        name_width = self.listing.column("name", "width") - 24
        for row in self.listing.get_children():
            self.listing.set(row, "name", "  " + fit_tail(self.path_face, Path(row).name, name_width, middle=True))
            self.listing.set(row, "path", "  " + fit_tail(self.path_face, row, width))

    def refresh_home(self):
        if not self.paths:
            self.home_title.pack_forget()
            self.home_actions.pack_forget()
            self.listing.pack_forget()
            self.home_scroll.pack_forget()
            self.empty.pack(fill="both", expand=True)
            return
        self.empty.pack_forget()
        self.home_title.pack(fill="x", pady=(0, 22))
        self.latest.clear()
        self.file_counts.clear()
        for (project, name), (stamp, _) in (self.watch.stable or {}).items():
            self.latest[project] = max(stamp, self.latest.get(project, 0))
            counts = self.file_counts.setdefault(project, [0, 0])
            counts[0] += 1
            counts[1] += name.suffix.lower() == ".lua"
        self.filter_home()

    def filter_home(self):
        if not self.paths:
            return
        self.search_hint()
        query = self.query.get().strip().casefold()
        paths = [p for p in self.paths if query in str(p).casefold()]
        self.count.configure(text=f"{len(paths)} / {len(self.paths)}" if query else f"{len(paths)} 个项目")
        self.home_scroll.pack(side="right", fill="y")
        self.listing.pack(fill="both", expand=True)
        if paths:
            self.no_results.place_forget()
            self.home_actions.pack(side="bottom", before=self.home_scroll, fill="x", pady=(16, 0))
        else:
            self.home_actions.pack_forget()
            self.no_results.place(relx=0.5, rely=0.5, anchor="center")
        visible = set(paths)
        for row in self.listing.get_children():
            if Path(row) not in visible:
                self.listing.delete(row)
        for idx, path in enumerate(paths):
            updated = self.latest.get(path, 0)
            date = datetime.fromtimestamp(updated / 1e9).strftime("%m-%d  %H:%M") if updated else "—"
            state = self.states.get(path, ("读取中", {}))[0]
            values = ("  " + path.name, "  " + str(path), "  " + state, date)
            tags = ("missing",) if state == "路径失效" else ("odd",) if idx % 2 else ()
            if self.listing.exists(str(path)):
                self.listing.item(str(path), values=values, tags=tags)
                self.listing.move(str(path), "", idx)
            else:
                self.listing.insert("", idx, iid=str(path), values=values, tags=tags)

        self.fit_paths()
        if paths and not self.listing.selection():
            self.listing.selection_set(str(paths[0]))
            self.listing.focus(str(paths[0]))
        self.describe_selection()

    def context(self, event):
        row = self.listing.identify_row(event.y)
        if not row:
            return
        path = Path(row)
        self.listing.selection_set(row)
        items = [("进入项目", self.open_selected, palette.INK)]
        if path.is_dir():
            items.append(("打开目录", lambda: os.startfile(path), palette.SOFT))
        items.extend([None, ("从总览移除", lambda: self.remove(path, False), palette.SOFT),
                      ("删除项目…", lambda: self.remove(path, True), palette.FAIL)])
        return preferences.popup(self.root, event.x_root, event.y_root, items)

    def remove(self, path, delete):
        try:
            if delete:
                if (
                    path not in self.paths
                    or project_root(path) != path
                    or path == Path.home()
                    or path == ROOT
                    or ROOT in path.parents
                    or ROOT.is_relative_to(path)
                    or any(other != path and other.is_relative_to(path) for other in self.paths)
                ):
                    raise ValueError("此目录受保护，只允许从总览移除")
                confirm = simpledialog.askstring(
                    "删除项目",
                    f"将整个目录移入系统回收站，包含 Git 历史和所有文件。\n{path}\n输入项目名 {path.name} 确认",
                )
                if confirm != path.name:
                    return
                from send2trash import send2trash

                send2trash(str(path))
            elif not messagebox.askyesno("移除项目", f"从总览移除 {path.name}？磁盘文件会保留。"):
                return
            self.library.remove(path)
            self.paths = self.library.paths()
            self.events = [e for e in self.events if e[1].project != path]
            self.update_history()
            self.refresh_home()
            self.schedule(1)
        except (OSError, ValueError, ImportError) as error:
            messagebox.showerror("操作未完成", str(error))

    def open_row(self, event):
        row = self.listing.identify_row(event.y)
        if row and self.listing.identify_region(event.x, event.y) == "cell":
            self.enter(Path(row))
            return "break"

    def open_selected(self, *, follow=False):
        if self.listing.selection():
            self.enter(Path(self.listing.selection()[0]))
            if follow and self.project:
                self.toggle_follow()

    def import_project(self, example=False):
        folder = filedialog.askdirectory(
            title="选择含 manifest.lua 的项目",
            mustexist=True,
            initialdir=DEVKIT / "examples" if example else Path.home(),
        )
        if folder:
            self.register(folder)

    def register(self, path):
        try:
            project = project_root(path)
            self.library.add(project)
            if self.query.get():
                self.query.set("")
            self.paths = self.library.paths()
            self.enter(project)
        except (ValueError, OSError) as error:
            messagebox.showerror("导入失败", str(error))

    def create(self):
        parent = filedialog.askdirectory(title="选择项目存放目录", initialdir=Path.home(), mustexist=True)
        if not parent:
            return
        name = simpledialog.askstring("新建项目", "项目 ID（小写英文开头，可含数字与连字符）")
        if name:
            self.launch(
                lambda _: create_project(parent, name), lambda _, path: self.register(path), creating=True
            )

    def home(self):
        if self.launching or self.trial:
            self.status.set("请等待当前操作完成或先关闭试玩窗口")
            return
        if not self.code_view.confirm() or (self.editor and not self.editor.confirm()):
            return
        self.code_view.reset()
        self.stop_follow()
        if self.mirroring:
            self.toggle_mirror()
        self.media.clear()
        self.trace.close()
        if self.editor:
            self.editor.destroy()
            self.editor = None
        self.project = None
        self.tree.reset()
        self.activity.reset()
        self.image = self.photo = None
        self.screen.delete("all")
        self.show_source("")
        self.detail.pack_forget()
        self.back.pack_forget()
        self.follow_btn.pack_forget()
        self.update_shortcuts()
        self.home_page.pack(fill="both", expand=True)
        self.paths = self.library.paths()
        self.refresh_home()
        self.root.title("PHOSPHOR Editor    /    项目总览")
        self.status.set("自动观察只读")

    def enter(self, project):
        if project not in self.paths or not (project / "manifest.lua").is_file():
            self.status.set("项目不可用，请检查路径或从总览移除")
            return
        self.stop_follow()
        self.home_page.pack_forget()
        if self.large:
            self.expand()
        self.detail.pack(fill="both", expand=True)
        self.back.pack(side="left")
        self.follow_btn.pack(side="left", padx=8)
        self.project = project
        self.update_shortcuts()
        self.source.set("当前工作区")
        self.caption.set(project.name)
        self.root.title(f"{project.name}    /    PHOSPHOR Editor")
        self.tabs.select(0)
        self.tree.reset()
        self.update_detail()
        self.show(None, "按需运行，使用独立的存档与副本")
        self.show_source("选择文件查看内容")
        self.status.set(str(project))
        self.schedule(1)

    def jump(self, index):
        _, change = self.history.rows[index]
        self.enter(change.project)
        if self.project == change.project and self.tree.exists(change.name.as_posix()):
            self.tree.selection_set(change.name.as_posix())
            self.tree.see(change.name.as_posix())

    def perf_ui(self, parent):
        bar = ttk.Frame(parent)
        bar.pack(fill="x", pady=(0, 8))
        Action(bar, "打开报告", self.report, 113, "\ue8e5", height=34).pack(side="right")
        self.timings = []
        self.graph = tk.Canvas(parent, height=130, width=1, bg=palette.PANEL, highlightthickness=0)
        self.graph.bind("<Configure>", lambda e: plot_timings(self.graph, self.timings))
        self.summary = tk.StringVar(value="打开本地性能报告，查看耗时与内存")
        ttk.Label(bar, textvariable=self.summary, style="Dim.TLabel").pack(side="left")
        cols = ("卡带", "P95 ms", "P99 ms", "最慢 ms", "超预算帧", "峰值 MiB")
        self.table = ttk.Treeview(parent, columns=cols, show="headings", height=5)
        for idx, name in enumerate(cols):
            self.table.heading(name, text=name)
            self.table.column(
                name, width=126 if not idx else 70, minwidth=50, anchor="w" if not idx else "center"
            )
        self.table.tag_configure("warn", foreground=palette.WARN)
        self.table.tag_configure("alt", background=palette.PANEL)
        scroll = ttk.Scrollbar(parent, command=self.table.yview)
        self.table_scroll = scroll
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)

    def set_rows(self, rows, warnings=()):
        if any(
            not isinstance(name, str) or type(p95) not in (int, float) or not 0 <= p95 < math.inf
            for name, p95, *_ in rows
        ):
            raise ValueError("卡带名或 P95 耗时无效")
        self.table.delete(*self.table.get_children())
        self.timings = rows
        self.graph.pack(fill="x", pady=(0, 12), before=self.table_scroll)
        plot_timings(self.graph, rows)
        for idx, row in enumerate(rows):
            tags = ("warn",) if row[0] in warnings else ("alt",) if idx % 2 else ()
            self.table.insert("", "end", values=row, tags=tags)

    def report(self, path=None):
        name = path or filedialog.askopenfilename(initialdir=OUT, filetypes=[("性能报告", "*.json")])
        if not name:
            return
        try:
            path = Path(name)
            if path.suffix.lower() != ".json" or CONTENT in path.resolve().parents:
                raise ValueError("请打开已生成的独立测试报告")
            with path.open("rb") as stream:
                data = json.loads(stream.read(2 * 1024**2))
            if "window_ms" in data:
                profile = data["window_ms"]
                rows = [
                    (label, *(profile[key][p] for p in ("p95", "p99", "max")), "—", "—")
                    for key, label in (
                        ("frame", "窗口整帧"),
                        ("step", "运行引擎"),
                        ("submit", "提交绘制"),
                        ("swap", "交换缓冲"),
                    )
                ]
                self.table.heading("卡带", text="窗口阶段")
                self.set_rows(rows)
                self.summary.set(
                    f"{data['title']}    /    {profile['samples']} 帧    ·    包含等待，非 GPU 独立计时"
                )
                self.status.set(path.name)
                return
            self.table.heading("卡带", text="卡带")
            warnings = set(data["warnings"]) | set(data.get("regressions", []))
            rows = [
                (
                    c["cart"],
                    c["total"]["p95"],
                    c["total"].get("p99", "—"),
                    c["total"]["max"],
                    c.get("over_budget", "—"),
                    c.get("working_set_peak_mib") or "—",
                )
                for c in data["carts"]
            ]
            self.set_rows(rows, warnings)
            self.summary.set(
                f"{len(rows)} 张卡带   ·   {len(warnings)} 提示   ·   {len(data.get('errors', {}))} 失败   ·   不含 GPU"
            )
            self.status.set(path.name)
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as err:
            self.status.set("无法读取报告    " + str(err)[:70])

    def schedule(self, delay=None):
        if delay is None:
            delay = 600 if self.follow else INTERVAL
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
        paths, follow = list(self.paths), self.follow
        full = not follow or time.monotonic() >= self.next_catalog

        def scan():
            # 仅当前项目加快扫描，项目库和 Git 维持普通刷新周期。
            data = catalog(paths, self.git_cache) if full else None
            return data, follow.scan(data) if follow else None

        def done(result):
            if paths != self.paths or self.paused:
                return
            data, events = result
            if data is not None:
                self.next_catalog = time.monotonic() + INTERVAL / 1000
                self.receive(data)
            if follow and follow is self.follow and follow.project == self.project:
                if events:
                    if not self.can_follow():
                        self.pin_view()
                    self.timeline.push(events)
                    if not self.timeline.pinned:
                        self.follow_event(events[0])
                elif self.player_target:
                    self.draw()

        self.submit(scan, done)

    def receive(self, data):
        if self.paused:
            return
        items, states, operations = data
        first = self.watch.stable is None
        previous = self.states
        self.states = states
        if not first:
            # 首次导入的文件是项目基线，避免把整棵树误报为 Agent 新增。
            added = set(states) - previous.keys()
            self.watch.stable.update({key: v for key, v in items.items() if key[0] in added})
            # 短暂不可读时保留上一次快照，不把整个项目误报为删除。
            unavailable = {p for p in states if (p, Path("manifest.lua")) not in items}
            if unavailable:
                items.update({k: v for k, v in self.watch.stable.items() if k[0] in unavailable})
        new = self.watch.poll(items)
        self.events = (
            [(now(), event) for event in reversed(new) if event.project in self.paths] + self.events
        )[:200]
        old_operations = getattr(self, "operations", {})
        self.operations = operations
        if first or new or previous != states:
            self.update_history()
            if not self.project:
                self.refresh_home()
        project = self.project
        if project:
            # SDK 日志更新不需要重建文件树和资源统计。其他项目变化也不打断当前浏览。
            if first or previous.get(project) != states.get(project) or any(e.project == project for e in new):
                self.update_detail()
            elif operations.get(project) != old_operations.get(project):
                self.update_activity(states.get(project, ("", {}))[1])
        self.live.set("●  正在观察")
        if self.mirroring:
            self.draw()

    def update_history(self):
        git_changes = [
            ("Git", Change(p, name, code, (0, 0)))
            for p in self.paths
            for name, code in self.states.get(p, ("", {}))[1].items()
        ]
        self.history.populate((self.events + git_changes)[:250], reset=True)

    def entries(self):
        return {name: stamp for (p, name), stamp in (self.watch.stable or {}).items() if p == self.project}

    def update_detail(self):
        entries = self.entries()
        state, changes = self.states.get(self.project, ("读取中", {}))
        if INSTALLED:
            from installed_tools import versions
            try:
                state += "    ·    " + versions(self.project)[0]
            except (OSError, ValueError, KeyError) as error:
                state += "    ·    " + str(error)
        self.subtitle.set(f"{state}   ·   {len(entries)} 个文件")
        self.assets.update_files(entries)
        self.tree.sync(entries, changes)
        self.update_activity(changes)

    def update_activity(self, changes):
        ops = getattr(self, "operations", {}).get(self.project, [])
        events = [(stamp, e) for stamp, e in self.events if e.project == self.project]
        self.activity.sync(changes, ops, events)

    def show_artifact(self, row):
        if not self.project or row not in self.activity.artifacts:
            return
        self.pin_view()
        folder, stamp, desc, op = self.activity.artifacts[row]
        self.detach_player()
        self.open_record(folder, stamp, desc, op, automatic=False)

    def open_record(self, folder, stamp, desc, op, *, automatic):
        directory = self.project / ".phosphor" / folder
        if op == "SDK   scenario":
            try:
                self.trace.open(directory, stamp, automatic=automatic)
                self.tabs.select(self.activity_page)
                self.status.set("历史验收    ·    上下键切换步骤")
            except (OSError, ValueError, RuntimeError):
                self.status.set("验收记录已清理或不可读")
            return
        path = directory / "frame.png"
        try:
            if path.resolve(strict=True) != path:
                raise ValueError("无法读取重定向的截图")
            image = load_image(shared_read(path, 8 * 1024**2))
        except (RuntimeError, ValueError, OSError, Image.DecompressionBombError):
            self.status.set("这次预览的截图已清理或不可读")
            return
        if self.mirroring:
            self.toggle_mirror()
        self.show(image, f"SDK 历史截图    /    {stamp}    ·    {desc}")
        self.tabs.select(0)
        self.status.set("已打开历史截图    ·    没有重新运行游戏")

    def launch(self, task, ready, creating=False):
        if self.export_dialog and self.export_dialog.root.winfo_exists():
            self.export_dialog.root.lift()
            return
        if self.launching:
            self.status.set("请等待当前操作完成")
            return
        project = self.project
        if not project and not creating:
            return
        self.pin_view()
        if INSTALLED and not creating:
            from installed_tools import versions
            try:
                label, mismatch = versions(project)
            except (OSError, ValueError, KeyError) as error:
                label, mismatch = str(error), True
            if mismatch and not messagebox.askyesno("SDK 不一致", label + "\n仍使用本机安装版继续？"):
                return
        if not creating and self.source.get() == "当前工作区" and not self.code_view.confirm(snapshot=True):
            return
        if not creating and self.source.get() == "当前工作区" and self.map_dirty():
            if not self.editor.confirm():
                return
            if not self.map_dirty():
                self.draft.pack_forget()
        self.detach_player()
        self.launching = True
        self.status.set(
            "正在初始化 Git 项目 …" if creating else f"正在读取 {project.name}   /   {self.source.get()} …"
        )
        future = self.pool.submit(task, project)

        def finish():
            if not future.done():
                self.root.after(60, finish)
                return
            self.launching = False
            try:
                ready(project, future.result())
            except Exception as error:
                self.status.set(str(error)[:90])
                messagebox.showerror("操作未完成", str(error)[:1800], parent=self.root)

        self.root.after(60, finish)

    def check(self):
        use_git = self.source.get() == "Git 已提交"

        def lint(project):
            with tempfile.TemporaryDirectory(prefix="phos-check-") as temp:
                cart, _ = snapshot(use_git, project, Path(temp))
                return json.loads(
                    call(
                        [self.runtime / "phosphor-cli.exe", "--check-cart", ".", "--json"],
                        cart,
                        allow_error=True,
                    )
                )

        def done(project, report):
            self.status.set(
                f"{project.name}    /    {report['errors']} 错误   ·   {report['warnings']} 警告"
            )
            if report["issues"]:
                self.show_source(
                    "检查结果\n\n"
                    + "\n".join(f"{r['where']}  {r['line']}   {r['message']}" for r in report["issues"])
                )
                self.tabs.select(1)

        self.launch(lint, done)

    def play_game(self):
        if self.trial:
            self.status.set("已有独立试玩窗口，关闭它后可开始下一次试玩")
            return

        def started(project, result):
            process, work, revision = result
            self.trial = process
            self.play_btn.rename("试玩中", "\ue768")
            self.status.set(f"独立试玩    /    {project.name}    ·    {revision}    ·    临时存档")

            def check():
                if process.poll() is None:
                    self.root.after(350, check)
                    return
                self.trial = None
                self.play_btn.rename("试玩", "\ue768")
                work.cleanup()
                self.status.set(
                    "试玩已结束，临时副本已清理"
                    if not process.returncode
                    else f"试玩启动失败，播放器退出码 {process.returncode}"
                )

            check()

        use_git = self.source.get() == "Git 已提交"
        self.launch(lambda project: play(use_git, project, self.runtime), started)

    def open_export(self):
        if self.export_dialog and self.export_dialog.root.winfo_exists():
            self.export_dialog.root.lift()
            return

        use_git = self.source.get() == "Git 已提交"

        def prepare(project):
            work = tempfile.TemporaryDirectory(prefix="phos-export-")
            try:
                return work, *snapshot(use_git, project, Path(work.name))
            except Exception:
                work.cleanup()
                raise

        def show_dialog(project, args):
            self.status.set(f"导出    /    {project.name}    ·    {args[2]}")
            self.export_dialog = SnapshotExport(self.root, *args, self.runtime)
            self.export_dialog.original = project

        self.launch(prepare, show_dialog)

    def detach_player(self):
        if self.player_target:
            self.player_target = None
            self.mirror.close()
            self.draw()

    def pin_view(self, event=None):
        if self.follow and not self.timeline.pinned:
            self.trace.stop_replay()
            self.timeline.set_pin(True)
            self.status.set("视图已固定    ·    新活动仍会出现在左侧")

    def toggle_pin(self):
        if not self.timeline.pinned:
            self.pin_view()
        elif not self.can_follow():
            self.status.set("请先完成当前操作并保存草稿")
        else:
            self.timeline.set_pin(False)
            if self.timeline.rows:
                self.follow_event(self.timeline.rows[0][1])
            else:
                self.status.set("已恢复自动跟随")

    def browse_event(self, index):
        self.pin_view()
        self.follow_event(self.timeline.rows[index][1], automatic=False)

    def stop_follow(self):
        self.follow = None
        self.timeline.clear()
        self.trace.stop_replay()
        self.detach_player()
        self.follow_btn.rename("跟随 Agent", "\ue7f4")

    def toggle_follow(self):
        if self.follow:
            self.stop_follow()
            self.status.set("已停止跟随    ·    保留当前视图")
        elif self.project:
            if self.paused:
                self.toggle()
            if self.mirroring:
                self.toggle_mirror()
            self.follow = Follow(self.project)
            self.timeline.start(self.tree_title)
            self.follow_btn.rename("停止跟随", "\ue711")
            self.status.set("只读跟随当前项目    ·    等待 Lua 修改或 SDK 试玩")
        self.schedule(1)
        self.draw()

    def can_follow(self):
        return not (
            self.launching or self.trial or self.map_dirty() or self.code_view.dirty
            or (self.export_dialog and self.export_dialog.root.winfo_exists())
        )

    def follow_event(self, event, *, automatic=True):
        self.trace.stop_replay()
        self.detach_player()
        if isinstance(event, ScriptChange):
            self.show_source(event.text, diff=True)
            self.tabs.select(1)
            if self.tree.exists(event.path.as_posix()):
                self.tree.see(event.path.as_posix())
            self.status.set(f"工作区变更    ·    同批 {event.count} 个脚本    ·    {event.path.as_posix()}")
        elif event.kind == "play":
            self.player_target = event.target
            self.tabs.select(0)
            self.status.set("SDK 试玩    ·    只读旁观，不转发输入")
            self.draw()
        else:
            self.open_record(event.target, event.stamp, event.description,
                             "SDK   " + event.kind, automatic=automatic)

    def toggle_mirror(self):
        if self.follow:
            self.stop_follow()
        self.mirroring = not self.mirroring
        self.mirror_btn.rename(
            "停止旁观" if self.mirroring else "旁观窗口", "\ue71a" if self.mirroring else "\ue7f4"
        )
        if self.mirroring:
            self.tabs.select(0)
        else:
            self.mirror.close()
        self.draw()

    def capture(self):
        if self.mirroring:
            self.toggle_mirror()
        self.detach_player()
        use_git = self.source.get() == "Git 已提交"

        def ready(project, result):
            image, title, revision = result
            self.show(image, f"{revision}    /    {title}    ·    第 60 帧    ·    {now()}")
            self.tabs.select(0)
            self.status.set("预览结束    ·    临时副本和存档已清理")

        self.launch(lambda project: preview(use_git, project, self.runtime), ready)

    def map_active(self):
        return bool(self.editor and self.editor.winfo_manager() and self.tabs.select() == str(self.files_page))

    def map_dirty(self):
        return bool(self.editor and self.editor.rows != self.editor.saved)

    def file_panel(self, panel):
        for widget in (self.source_view, self.code_view, self.editor, self.draft, self.code_draft):
            if widget is not None:
                widget.pack_forget()
        if panel != self.editor and self.map_dirty():
            self.draft.pack(anchor="w", pady=(0, 6))
        if panel != self.code_view and self.code_view.dirty:
            self.code_draft.pack(anchor="w", pady=(0, 6))
        panel.pack(fill="both", expand=True)

    def show_source(self, text, *, diff=False):
        self.file_panel(self.source_view)
        self.source_view.show(text, diff=diff)

    def show_draft(self):
        self.pin_view()
        self.file_panel(self.editor)
        self.tabs.select(self.files_page)

    def show_code(self):
        self.pin_view()
        self.file_panel(self.code_view)
        self.tabs.select(self.files_page)
        self.code_view.body.focus_set()

    def reselect(self, event):
        row = self.tree.identify_row(event.y)
        if row and self.tree.selection() == (row,) and not self.tree.get_children(row):
            self.inspect(event)

    def tree_file(self, row):
        if not row or not self.project:
            return None
        path = self.project / row
        if self.project in path.parents and path.resolve() == path and path.is_file():
            return path
        return None

    def open_external(self, event=None):
        row = self.tree.identify_row(event.y) if event else self.tree.focus()
        path = self.tree_file(row)
        if path:
            try:
                os.startfile(path)
                self.status.set("已交给系统默认应用    ·    " + row)
            except OSError as error:
                self.status.set(f"无法用默认应用打开 {row}    ·    {error}")
            return "break"

    def file_menu(self, event):
        row = self.tree.identify_row(event.y)
        path = self.tree_file(row)
        if not path:
            return
        self.tree.selection_set(row)
        self.tree.focus(row)
        return preferences.popup(self.root, event.x_root, event.y_root, [
            ("用默认应用打开", self.open_external, palette.INK),
            ("打开所在目录", lambda: os.startfile(path.parent), palette.SOFT),
        ])

    def show_map(self, path):
        # 地图只在首次打开对应文件时创建，切回同一份草稿不重读磁盘。
        if self.editor is None:
            self.editor = MapEditor(self.files_page, self.status.set, lambda: self.schedule(1))
            self.editor.project = self.project
            self.editor.shortcut_hint(self.options["save"])
        if not (self.map_dirty() and self.editor.path == path) and not self.editor.open(path):
            return False
        self.show_draft()
        return True

    def inspect(self, event):
        selection = self.tree.selection()
        if not selection or not self.project:
            return
        self.pin_view()
        name = Path(selection[0])
        path = self.tree_file(selection[0])
        if not path:
            return
        try:
            suffix = path.suffix.lower()
            if suffix in (".png", ".jpg", ".jpeg", ".wav"):
                self.media.open(name, shared_read(path, 64 * 1024**2))
                self.tabs.select(self.media)
            elif suffix == ".map":
                if not self.show_map(path):
                    return
            else:
                data = shared_read(path, LIMIT)
                if suffix in TEXT or path.name == ".gitignore":
                    if not self.code_view.open_file(self.project, path, data):
                        return
                    self.show_code()
                else:
                    self.show_source(f"{name.as_posix()}    /    只读预览    ·    双击使用系统应用\n\n"
                                     + data.decode("utf-8-sig", "replace"))
                    self.tabs.select(1)
            self.status.set(str(path))
        except (OSError, ValueError, EOFError, wave.Error, Image.DecompressionBombError) as error:
            self.status.set(str(error)[:110])

    def show(self, image, label):
        self.image = image
        self.label = label
        self.origin.set(label)
        self.draw()

    def draw(self):
        c = self.screen
        w, h = c.winfo_width(), c.winfo_height()
        c.delete("all")
        self.photo = None
        if (self.mirroring or self.player_target) and c.winfo_ismapped() and not self.paused:
            if self.mirror.connect(c, self.player_target):
                self.mirror.position(c)
            if self.mirror.thumb:
                scope = "实时旁观    /    当前项目 SDK" if self.player_target else "手动旁观    /    未限定项目"
                self.origin.set(f"{scope}    ·    {self.mirror.name}")
                return
            if self.player_target:
                pid = int(self.player_target.split(":")[1])
                if player_token(pid) != self.player_target:
                    self.player_target = None
                    self.status.set("原试玩窗口已失效    ·    不会启动或切换到其他游戏")
                    self.show(None, "SDK 试玩已结束或无法确认原进程")
                    return
                self.origin.set("当前项目    /    SDK 试玩窗口尚未就绪或已退出")
                c.create_text(w / 2, h / 2, fill=palette.DIM, text="等待当前项目的试玩画面", font=(UI, -15))
                return
            self.origin.set("等待本仓库中已打开的游戏窗口，不会自动启动游戏")
            c.create_text(w / 2, h / 2, fill=palette.INK, text="正在等待游戏窗口", font=("Microsoft YaHei UI", 14))
            return
        self.origin.set(getattr(self, "label", ""))
        if self.image is None:
            if min(w, h) > 1:
                y = h / 2
                if h >= 200:
                    c.create_image(w / 2, y - 42, image=self.standby)
                    y += 34
                title = "正在跟随当前项目" if self.follow else "预览游戏"
                hint = "等待 Lua 修改、SDK 预览或试玩" if self.follow else f"{self.options['preview']} 生成预览    ·    {self.options['play']} 独立试玩"
                c.create_text(w / 2, y, text=title, font=(UI, -18, "bold"), fill=palette.INK)
                c.create_text(w / 2, y + 32, text=hint, font=(UI, -13), fill=palette.DIM)
                if not self.follow:
                    c.addtag_all("preview")
            return
        ratio = min(w / self.image.width, h / self.image.height)
        size = tuple(max(1, round(n * ratio)) for n in self.image.size)
        method = Image.Resampling.NEAREST if ratio >= 1 else Image.Resampling.LANCZOS
        self.photo = ImageTk.PhotoImage(self.image.resize(size, method))
        c.create_image(w / 2, h / 2, image=self.photo)

    def toggle(self):
        self.stop_follow()
        self.paused = not self.paused
        self.pause_btn.rename(
            "继续观察" if self.paused else "暂停观察", "\ue768" if self.paused else "\ue769"
        )
        self.light.configure(fg=palette.DIM if self.paused else palette.MINT)
        self.live.set("已暂停" if self.paused else "●  正在观察")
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
        if not self.code_view.confirm() or (self.editor and not self.editor.confirm()):
            return
        self.code_view.reset()
        self.media.clear()
        self.library.db.close()
        self.closed = True
        self.mirror.close()
        self.schedule()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cart", "--project", type=Path, help="导入并打开项目目录")
    parser.add_argument("--preview", action="store_true", help="打开后预览")
    parser.add_argument("--new", metavar="ID", help="在 --project 指定的父目录建项")
    parser.add_argument("--preview-out", type=Path, help="预览当前工作区到 PNG 后退出")
    args = parser.parse_args()
    root = tk.Tk()
    if args.new:
        try:
            args.cart = create_project(args.cart or Path.home(), args.new)
        except Exception as error:
            messagebox.showerror("新建失败", str(error))
            raise SystemExit(2) from error
    editor = Editor(root, initial=args.cart)
    if args.preview_out:
        root.update()
        if not editor.project:
            raise SystemExit(2)
        image, _, _ = preview(False, editor.project, editor.runtime)
        with args.preview_out.open("xb") as out:
            image.save(out, format="PNG")
        editor.close()
        return
    if args.preview and editor.project:
        editor.capture()
    root.mainloop()


if __name__ == "__main__":
    main()
