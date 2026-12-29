"""编辑器配色与导出目标图标。"""

import tkinter as tk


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
