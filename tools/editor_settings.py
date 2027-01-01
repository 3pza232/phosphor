"""用户级偏好、按键录入和项目操作菜单。"""

import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from editor_colors import colors as c
from editor_ui import label, UI


ACTIONS = {
    "save": ("保存当前文件", "Ctrl+S"), "preview": ("预览", "F5"),
    "play": ("独立试玩", "F6"), "export": ("导出游戏", "Ctrl+E"),
    "expand": ("展开视图", "F11"), "complete": ("请求补全", "Ctrl+Space"),
    "accept": ("确认补全", "Tab"), "previous": ("上一项", "Up"),
    "next": ("下一项", "Down"), "dismiss": ("关闭补全", "Escape"),
}
DEFAULTS = dict(theme="dark", size=15, indent=2, delay=30, auto=True, lsp=True, server="",
                **{key: default for key, (_, default) in ACTIONS.items()})
SPECIAL = {"tab": "Tab", "up": "Up", "down": "Down", "escape": "Escape", "return": "Return",
           "space": "Space", "prior": "PageUp", "next": "PageDown"}


def keystroke(event):
    key = event.keysym.lower()
    if key not in SPECIAL and not re.fullmatch(r"([a-z0-9]|f[1-9]|f1[0-2])", key):
        return ""
    ctrl = bool(event.state & 4)
    shift = bool(event.state & 1)
    return ("Ctrl+" if ctrl else "") + ("Shift+" if shift else "") + SPECIAL.get(key, key.upper())


def validate(data):
    for name, low, high in (("size", 11, 28), ("indent", 1, 8), ("delay", 0, 1000)):
        if type(data[name]) is not int or not low <= data[name] <= high:
            raise ValueError(f"请填写 {low} 到 {high} 之间的整数")
    if (data["theme"] not in ("light", "dark") or not isinstance(data["server"], str)
            or any(type(data[key]) is not bool for key in ("auto", "lsp"))):
        raise ValueError("无效偏好")
    used = set()
    for name in ACTIONS:
        key = data[name]
        valid = re.fullmatch(r"(?:Ctrl\+)?(?:Shift\+)?(?:F[1-9]|F1[0-2])|Ctrl\+(?:Shift\+)?[A-Z0-9]|Ctrl\+Space", key)
        if name in ("accept", "previous", "next", "dismiss"):
            valid = valid or key in SPECIAL.values() and key != "Space"
        if not valid or key in {"Ctrl+C", "Ctrl+X", "Ctrl+V", "Ctrl+A", "Ctrl+Z", "Ctrl+Y", "Ctrl+F", "F7", "Shift+F7"}:
            raise ValueError(f"{ACTIONS[name][0]} 的按键无效或已保留，请使用 F1–F12 或 Ctrl 组合键")
        if key in used:
            raise ValueError(f"{key} 重复，请为每个操作指定不同的快捷键")
        used.add(key)


def load(path):
    try:
        user = json.loads(path.read_text(encoding="utf8"))
        data = {key: user.get(key, value) for key, value in DEFAULTS.items()}
        # 早期设置会把未改动的 160 ms 也存入文件。新版显式保存该值时仍尊重用户选择。
        if "schema" not in user and data["delay"] == 160:
            data["delay"] = DEFAULTS["delay"]
        validate(data)
        return data
    except (ValueError, OSError, TypeError, AttributeError):
        return DEFAULTS.copy()


def store(path, data):
    validate(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as file:
        tmp = Path(file.name)
        file.write(json.dumps({"schema": 1, **data}, ensure_ascii=False, indent=2).encode())
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def settings(parent, values, apply):
    win = tk.Toplevel(parent)
    win.withdraw()
    win.title("PHOSPHOR    /    编辑器设置")
    win.configure(bg=c.BG)
    win.transient(parent)
    win.resizable(False, False)
    bar = tk.Frame(win, bg=c.PANEL, padx=24, pady=15)
    bar.pack(fill="x")
    label(bar, "编辑器设置", fg=c.INK, size=18, bold=True).pack(side="left")
    label(bar, "本机偏好  /  所有项目", fg=c.DIM).pack(side="right")
    pane = ttk.Frame(win, padding=(24, 16))
    pane.pack(fill="both")
    fields = {k: (tk.BooleanVar if type(v) is bool else tk.StringVar)(win, value=v) for k, v in values.items()}
    main = ttk.Frame(pane)
    main.grid(row=0, column=0, sticky="nw", padx=(0, 30))
    keys = ttk.Frame(pane)
    keys.grid(row=0, column=1, sticky="ne")
    label(main, "外观与代码", fg=c.MINT, bg=c.BG, bold=True).grid(row=0, column=0, sticky="w")
    for col, (mode, name) in enumerate((("dark", "黑夜"), ("light", "白天"))):
        ttk.Radiobutton(main, text=name, variable=fields["theme"], value=mode).grid(
            row=1, column=col, sticky="w", pady=12)
    for i, (key, title, low, high, step) in enumerate((
        ("size", "字号 · 像素", 11, 28, 1), ("indent", "缩进 · 空格", 1, 8, 1),
        ("delay", "补全延迟 · 毫秒", 0, 1000, 10)), 2):
        ttk.Label(main, text=title).grid(row=i, column=0, sticky="w", padx=(0, 18))
        ttk.Spinbox(main, textvariable=fields[key], width=8, from_=low, to=high,
                    increment=step).grid(row=i, column=1, sticky="e", pady=3)
    for i, (key, title) in enumerate((("auto", "输入时自动提示"), ("lsp", "启用 Lua Language Server")), 5):
        ttk.Checkbutton(main, text=title, variable=fields[key]).grid(
            row=i, column=0, columnspan=2, sticky="w", pady=7)
    ttk.Label(main, text="LuaLS 可执行文件 · 留空自动查找", style="Dim.TLabel").grid(
        row=7, column=0, columnspan=2, sticky="w", pady=(10, 5))
    ttk.Entry(main, textvariable=fields["server"], width=30).grid(row=8, column=0, columnspan=2, sticky="ew")

    def choose():
        path = filedialog.askopenfilename(parent=win, filetypes=[("Lua Language Server", "*.exe")])
        if path:
            fields["server"].set(path)

    ttk.Button(main, text="选择程序…", command=choose).grid(row=9, column=0, sticky="w", pady=8)
    ttk.Button(main, text="自动查找", command=lambda: fields["server"].set("")).grid(row=9, column=1, sticky="e")
    label(keys, "快捷键", bg=c.BG, fg=c.MINT, bold=True).grid(row=0, column=0, sticky="w")
    ttk.Label(keys, text="点选后按新键", style="Dim.TLabel").grid(row=0, column=1, pady=(0, 5))
    for i, (key, (name, _)) in enumerate(ACTIONS.items(), 1):
        ttk.Label(keys, text=name).grid(row=i, column=0, sticky="w", padx=(0, 16))
        entry = ttk.Entry(keys, width=15, state="readonly", textvariable=fields[key], justify="center")
        entry.grid(row=i, column=1, pady=2)

        def record(event, var=fields[key]):
            if combo := keystroke(event):
                var.set(combo)
            return "break"

        entry.bind("<KeyPress>", record)
        entry.bind("<Button-1>", lambda event: event.widget.focus_set())

    def accept():
        try:
            data = {k: int(v.get()) if type(DEFAULTS[k]) is int else v.get() for k, v in fields.items()}
            validate(data)
            if data["server"] and (not Path(data["server"]).is_absolute() or
                                   not Path(data["server"]).is_file() or not data["server"].lower().endswith(".exe")):
                raise ValueError("请选择有效的 LuaLS 可执行文件，或清空路径")
            apply(data)
        except (ValueError, OSError) as error:
            messagebox.showerror("无法应用设置", str(error), parent=win)
            return
        win.destroy()

    foot = ttk.Frame(win, padding=(24, 0, 24, 18))
    foot.pack(fill="x")
    ttk.Button(foot, text="恢复默认值", command=lambda: [v.set(DEFAULTS[k]) for k, v in fields.items()]).pack(side="left")
    ttk.Button(foot, text="应用设置", command=accept, style="Go.TButton").pack(side="right")
    ttk.Button(foot, text="取消", command=win.destroy).pack(side="right", padx=9)
    win.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - win.winfo_reqwidth()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - win.winfo_reqheight()) // 2
    win.geometry(f"+{max(0,x)}+{max(0,y)}")
    win.deiconify()
    win.grab_set()
    return win


def popup(parent, x, y, commands):
    """Windows 原生菜单忽略 Tk 的选中色。用本机字体绘制，支持方向键、回车和 Esc。"""
    win = tk.Toplevel(parent, bg=c.EDGE, padx=1, pady=1)
    win.withdraw()
    win.overrideredirect(True)
    frame = tk.Frame(win, bg=c.PANEL, padx=5, pady=5)
    frame.pack()
    rows = []
    active = -1

    def close(event=None):
        if win.winfo_exists():
            win.grab_release()
            win.destroy()

    def select(index):
        nonlocal active
        active = index % len(rows)
        for i, (row, _) in enumerate(rows):
            row.configure(bg=c.ACTIVE if i == active else c.PANEL)

    def invoke(event=None):
        if active >= 0:
            action = rows[active][1]
            close()
            action()

    for item in commands:
        if not item:
            tk.Frame(frame, bg=c.EDGE, height=1).pack(fill="x", padx=9, pady=5)
            continue
        caption, command, tone = item
        row = tk.Label(frame, text=caption, font=(UI, -13), width=17, anchor="w",
                       padx=14, pady=8, bg=c.PANEL, fg=tone, cursor="hand2")
        row.pack(fill="x")
        row.bind("<Enter>", lambda _, i=len(rows): select(i))
        row.bind("<ButtonRelease-1>", invoke)
        rows.append((row, command))
    win.bind("<Escape>", close)
    win.bind("<Return>", invoke)
    win.bind("<Up>", lambda _: select(active-1 if active >= 0 else -1))
    win.bind("<Down>", lambda _: select(active+1))
    win.bind("<ButtonPress>", lambda e: close() if e.widget == win else None)
    win.bind("<FocusOut>", close)
    win.update_idletasks()
    x = min(x, win.winfo_screenwidth() - win.winfo_reqwidth() - 6)
    y = min(y, win.winfo_screenheight() - win.winfo_reqheight() - 6)
    win.geometry(f"+{max(0,x)}+{max(0,y)}")
    win.deiconify()
    win.grab_set()
    win.focus_force()
    return win
