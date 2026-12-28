"""编辑器中的预览屏与目标平台图标。仅在界面发生变化时绘制，不读取卡带或主题文件。"""

import tkinter as tk


# 预览屏沿用 Foundry 的金属边框。
VOID, DARK, STEEL, LIGHT = "#090f15", "#242f38", "#42505a", "#78878a"
BRASS, PAPER, SIGNAL, LED = "#c2ad80", "#f7e5bd", "#8bd5c2", "#81deca"


def box(c, x, y, w, h, color):
    c.create_rectangle(x, y, x + w, y + h, fill=color, width=0)


def plate(c, x, y, w, h, fill, hi, lo):
    box(c, x, y, w, h, fill)
    box(c, x, y, w, 1, hi)
    box(c, x, y, 1, h, hi)
    box(c, x, y + h - 1, w, 1, lo)
    box(c, x + w - 1, y, 1, h, lo)


def screw(c, x, y):
    for dx, dy, w, h, tone in (
        (-4, -3, 8, 8, LIGHT),
        (-4, -4, 8, 8, VOID),
        (-5, -2, 10, 4, VOID),
        (-3, -3, 6, 6, STEEL),
        (-3, -3, 6, 2, "#9ca498"),
        (-2, -1, 4, 2, VOID),
    ):
        box(c, x + dx, y + dy, w, h, tone)


def format_icon(parent, kind):
    """导出卡片的四色像素图标。"""
    c = tk.Canvas(parent, width=32, height=32, highlightthickness=0)
    if kind == "exe":
        plate(c, 0, 3, 32, 23, STEEL, LIGHT, VOID)
        box(c, 3, 6, 26, 16, "#16212c")
        box(c, 10, 26, 12, 3, LIGHT)
        box(c, 6, 29, 20, 2, STEEL)
        for i in range(4):
            box(c, 9 + 8 * (i % 2), 8 + 7 * (i // 2), 6, 5, LED)
    elif kind == "zip":
        plate(c, 3, 5, 26, 25, "#bb7540", "#ffce81", VOID)
        box(c, 2, 3, 28, 6, "#ffbc69")
        box(c, 13, 3, 6, 17, DARK)
        for i in range(5):
            box(c, 13 + 3 * (i % 2), 4 + i * 3, 3, 2, PAPER)
        plate(c, 12, 18, 8, 7, BRASS, PAPER, DARK)
        box(c, 14, 21, 4, 2, DARK)
    elif kind == "html":
        plate(c, 0, 3, 32, 26, "#87c1df", "#cceeff", VOID)
        box(c, 2, 10, 28, 17, "#172738")
        for i in range(3):
            box(c, 4 + i * 4, 6, 2, 2, DARK)
            for dy in (-1, 1):
                box(c, 5 + i * 2, 17 + dy * i * 2, 2, 2, LED)
                box(c, 25 - i * 2, 17 + dy * i * 2, 2, 2, LED)
        for i in range(5):
            box(c, 17 - i, 13 + i * 2, 2, 2, SIGNAL)
    else:
        plate(c, 6, 0, 20, 32, STEEL, LIGHT, VOID)
        box(c, 8, 4, 16, 22, "#101c2b")
        for i in range(4):
            box(c, 12 + 2 * i, 9 + 2 * i, 2, 14 - 4 * i, LED)
        box(c, 14, 28, 4, 2, PAPER)
    return c


def bezel(parent):
    """屏幕在金属边框内独立布局，窗口旁观和截图不包含装饰。"""
    c = tk.Canvas(parent, bg=DARK, highlightthickness=0, width=1, height=1)
    c.pack(fill="both", expand=True)

    def draw(event):
        w, h = event.width, event.height
        c.delete("all")
        if min(w, h) < 50:
            return
        plate(c, 0, 0, w, h, STEEL, LIGHT, VOID)
        plate(c, 2, 2, w - 4, h - 4, "#34404a", "#596971", "#151d23")
        plate(c, 13, 10, w - 26, h - 20, DARK, VOID, "#7e8a87")
        plate(c, 15, 12, w - 30, h - 24, VOID, "#0c131b", "#53616b")
        for x in (7, w - 8):
            for y in (8, h - 10):
                screw(c, x, y)
            for y in range(h // 2 - 32, h // 2 + 33, 6):
                plate(c, x - 4, y, 9, 4, VOID, DARK, "#67757b")
        for x in (24, w - 60):
            box(c, x, 4, 34, 2, BRASS)
            box(c, x, h - 7, 34, 2, "#606d73")
        for i, col in enumerate((SIGNAL, BRASS, LED)):
            box(c, w // 2 - 12 + i * 9, 4, 5, 2, col)

    c.bind("<Configure>", draw)
    return c
