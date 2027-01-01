"""编辑器语义色。运行时切换同时更新现有控件和后续自绘使用的颜色。"""

import tkinter as tk
from tkinter import ttk

# 每个色值在主题内对应唯一角色，切换往返不会混淆标签和背景。
PAIRS = {
    "BG": ("#101518", "#eef2f1"), "PANEL": ("#181f24", "#ffffff"),
    "SURFACE": ("#232e34", "#e4ebe9"), "DEEP": ("#101619", "#f5f8f7"),
    "INK": ("#eef5f4", "#182d30"), "SOFT": ("#cedbdc", "#334c4e"),
    "DIM": ("#9baeb2", "#596e71"), "EDGE": ("#314046", "#d3dfdc"),
    "MINT": ("#80debe", "#086c58"), "SIGNAL": ("#74d6b7", "#126e59"),
    "PRIMARY": ("#09271f", "#f7fffd"), "HOT": ("#99e7cc", "#095945"),
    "SELECT": ("#2e534c", "#c4e7da"), "ACTIVE": ("#203935", "#dcefe9"),
    "ALT": ("#1b2429", "#f6f9f8"), "HOVER": ("#324248", "#d8e6e2"),
    "BORDER": ("#3d4d54", "#c5d2d0"), "SCROLL": ("#405056", "#b8c9c6"),
    "WARN": ("#efbf83", "#93530b"), "FAIL": ("#f7a39d", "#af352f"),
    "LITERAL": ("#eec48d", "#8d501e"), "KEY": ("#c9acf8", "#7344ac"),
    "COMMENT": ("#8daba9", "#567572"), "INFO": ("#96c8ee", "#245c8a"),
    "MINUS": ("#402b31", "#fbe6e3"), "PLUS": ("#193c31", "#e0f5e7"),
    "HUNK": ("#22363f", "#e1edf5")
}


class Palette:
    def __init__(self):
        self.apply("dark")

    def apply(self, mode):
        self.mode = mode
        for name, pair in PAIRS.items():
            setattr(self, name, pair[mode == "light"])


colors = Palette()


def switch(root, mode):
    if mode == colors.mode:
        return
    old = vars(colors).copy()
    colors.apply(mode)
    remap = {old[k]: getattr(colors, k) for k in PAIRS}

    def update(widget):
        if isinstance(widget, tk.Text):
            for tag in widget.tag_names():
                for option in ("foreground", "background"):
                    color = widget.tag_cget(tag, option)
                    if color in remap:
                        widget.tag_configure(tag, **{option: remap[color]})
        if isinstance(widget, ttk.Treeview):
            for tag in widget.tk.call(str(widget), "tag", "names"):
                for option in ("foreground", "background"):
                    value = str(widget.tag_configure(tag, option))
                    if value in remap:
                        widget.tag_configure(tag, **{option: remap[value]})
        if isinstance(widget, tk.Canvas):
            for item in widget.find_all():
                kind = widget.type(item)
                if kind in ("text", "rectangle", "line", "oval", "polygon", "arc"):
                    for option in ("fill", "outline") if kind not in ("text", "line") else ("fill",):
                        color = widget.itemcget(item, option)
                        if color in remap:
                            widget.itemconfigure(item, **{option: remap[color]})
            if hasattr(widget, "skins"):
                widget.paint()
        options = widget.keys()
        for key in ("background", "foreground", "insertbackground", "highlightbackground", "highlightcolor",
                    "selectbackground", "selectforeground", "inactiveselectbackground"):
            if key in options and (value := str(widget[key])) in remap:
                widget.configure(**{key: remap[value]})
        for child in widget.winfo_children():
            update(child)

    update(root)
