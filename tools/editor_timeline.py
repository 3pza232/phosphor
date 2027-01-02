"""单次跟随会话的时间线。只保留差异文本与 SDK 记录引用，不缓存图片或窗口。"""

from time import strftime
import tkinter as tk
from tkinter import font, ttk

from editor_follow import ARTIFACT, HISTORY_LIMIT, TEXT_BUDGET, ScriptChange
from editor_colors import colors as palette
from editor_ui import Action, UI, ScrollRows, fit_tail, label


class ActivityList(ttk.Treeview):
    """开发记录中的 Git 行独立更新。只刷新 SDK 事件时保留文件行和滚动位置。"""

    def __init__(self, parent):
        super().__init__(parent, columns=("time", "op", "path"), show="headings", style="Report.Treeview")
        for key, name, width in (
            ("time", "时间", 130),
            ("op", "操作", 130),
            ("path", "文件或工具结果", 400),
        ):
            self.heading(key, text=name, anchor="w")
            self.column(key, width=width, anchor="w", stretch=key == "path")
        self.tag_configure("frame", foreground=palette.MINT)
        self.tag_configure("failed", foreground=palette.FAIL)
        self.git_rows = {}
        self.log_rows = []
        self.artifacts = {}
        self.last_log = None

    def reset(self):
        self.delete(*self.get_children())
        self.artifacts.clear()
        self.git_rows.clear()
        self.log_rows.clear()
        self.last_log = None

    def sync(self, changes, operations, events):
        # Git 可能有数千项，不能每次写文件都经 Tk 重建。
        status = {path.as_posix(): code for path, code in changes.items()}
        for name in self.git_rows.keys() - status.keys():
            self.delete(self.git_rows.pop(name)[0])
        for name, code in status.items():
            row, previous = self.git_rows.get(name, (None, None))
            if code == previous:
                continue
            values = ("Git", code, name)
            if row is None:
                row = self.insert("", "end", values=values)
            else:
                self.item(row, values=values)
            self.git_rows[name] = row, code

        log = operations, events, bool(status)
        if self.last_log == log:
            return
        self.last_log = log
        if self.log_rows:
            self.delete(*self.log_rows)
            self.log_rows.clear()
        self.artifacts.clear()

        def add(*values):
            row = self.insert("", len(self.log_rows), values=values)
            self.log_rows.append(row)
            return row

        for stamp, op, desc, *extra in operations:
            row = add(stamp, "SDK   验收" if op == "SDK   scenario" else op, desc)
            if extra and ARTIFACT.fullmatch(extra[0]):
                self.artifacts[row] = extra[0], stamp, desc, op
                self.item(row, tags=("failed" if "失败" in desc else "frame",))
        for stamp, event in events:
            add(stamp, event.action, event.name.as_posix())
        if not self.log_rows and not status:
            add("—", "等待变化", "跟踪文件、Git 与共享 SDK 操作")


class Timeline(ScrollRows):
    def __init__(self, parent, header, browse, toggle):
        self.panel = tk.Frame(parent, bg=palette.PANEL)
        bar = tk.Frame(self.panel, bg=palette.PANEL)
        bar.pack(fill="x", padx=16, pady=(16, 10))
        label(bar, "本次跟随", size=15, bold=True, fg=palette.INK).pack(side="left")
        self.indicator = label(bar, size=12)
        self.indicator.pack(side="right")
        super().__init__(self.panel, browse)
        self.pitch = 54
        self.configure(height=self.pitch)
        self.pack(fill="x")
        tk.Frame(self.panel, bg=palette.EDGE, height=1).pack(fill="x")
        self.button = Action(header, "固定视图", toggle, 132, bg=palette.PANEL, height=34)
        self.face = font.Font(self, family=UI, size=-13)
        self.pinned = False
        self.unread = 0
        self.bind("<Double-1>", self.click)

    def populate(self, rows, selected=-1, reset=False):
        self.configure(height=self.pitch * max(1, min(len(rows), 4)))
        super().populate(rows, selected, reset)

    def start(self, before):
        self.panel.pack(fill="x", before=before)
        self.button.pack(side="left")
        self.set_pin(False)

    def clear(self):
        self.button.pack_forget()
        self.panel.pack_forget()
        self.populate([], reset=True)
        self.pinned = False
        self.unread = 0

    def set_pin(self, pinned):
        self.pinned = pinned
        if not pinned:
            self.unread = 0
            if self.rows:
                self.selection_set(0)
        self.indicator.configure(text="固定视图" if pinned else "自动切换", fg=palette.DIM if pinned else palette.MINT)
        self.button.primary = pinned
        suffix = f"  +{self.unread}" if self.unread else ""
        self.button.rename("回到最新" + suffix if pinned else "固定视图", "")

    def push(self, events):
        stamp = strftime("%H:%M:%S")
        batch = [(stamp, event) for event in events]
        rows = []
        remaining = TEXT_BUDGET
        for row in (batch + self.rows)[:HISTORY_LIMIT]:
            if isinstance(row[1], ScriptChange):
                remaining -= len(row[1].text.encode("utf8"))
                if remaining < 0:
                    break
            rows.append(row)
        selected = 0
        if self.pinned:
            self.unread += len(batch)
            selected = self.selected + len(batch) if self.selected >= 0 else -1
            if self.top:
                self.top += len(batch)
            self.set_pin(True)
        self.populate(rows, selected if selected < len(rows) else -1, reset=not self.pinned)

    def click(self, event):
        self.focus_set()
        self.pick(self.top + event.y // self.pitch)

    def paint(self):
        self.delete("all")
        w = self.winfo_width()
        if w < 40:
            return
        if not self.rows:
            self.create_text(16, 25, anchor="w", text="等待脚本变更或 SDK 活动", fill=palette.DIM, font=self.face)
            return
        for i in range(self.top, min(len(self.rows), self.top + self.count)):
            stamp, event = self.rows[i]
            y = (i - self.top) * self.pitch
            if isinstance(event, ScriptChange):
                name, title, color = "脚本变更", event.path.as_posix(), palette.INFO
            else:
                name = {"play": "SDK 试玩", "scenario": "验收回看", "preview": "预览截图"}[event.kind]
                title, color = event.description, palette.MINT
            if i == self.selected or i == self.hover:
                self.create_rectangle(0, y, w, y + self.pitch, fill=palette.ACTIVE if i == self.selected else palette.SURFACE, width=0)
            if i:
                self.create_line(19, y, 19, y + 12, fill=palette.BORDER)
            if i + 1 < len(self.rows):
                self.create_line(19, y + 20, 19, y + self.pitch, fill=palette.BORDER)
            self.create_oval(16, y + 13, 22, y + 19, fill=color, width=0)
            self.create_text(34, y + 16, anchor="w", text=name, fill=color, font=(UI, -12))
            self.create_text(w - 16, y + 16, anchor="e", text=stamp, fill=palette.DIM, font=("Consolas", -12))
            title = fit_tail(self.face, " ".join(title.split()), w - 48)
            self.create_text(34, y + 36, anchor="w", text=title, fill=palette.INK, font=self.face)
        if len(self.rows) > self.count:
            y = self.winfo_height() * self.top / len(self.rows)
            h = self.winfo_height() * self.count / len(self.rows)
            self.create_rectangle(w - 4, y, w, y + h, fill=palette.BORDER, width=0)
