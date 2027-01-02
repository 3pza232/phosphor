"""编辑器配色与导出目标图标。"""

import tkinter as tk

from PIL import Image, ImageDraw, ImageTk


VOID, DARK, STEEL, LIGHT = "#0b0e16", "#242f38", "#42505a", "#78878a"
BRASS, PAPER, SIGNAL, LED = "#c2ad80", "#f7e5bd", "#62e3bd", "#72e8c6"


def rounded(parent, w, h, fill, edge):
    """小尺寸控件在 3 倍分辨率绘制，避免 Tk 圆角的锯齿。"""
    image = Image.new("RGBA", (w * 3, h * 3))
    ImageDraw.Draw(image).rounded_rectangle((1, 1, w * 3 - 2, h * 3 - 2), 19, fill, edge, 3)
    return ImageTk.PhotoImage(image.resize((w, h), Image.Resampling.LANCZOS), master=parent)


def indicator(parent, radio, fill, edge, mark=None):
    """复选框和单选框沿用原生 ttk 控件，图形右侧预留 8 px。"""
    image = Image.new("RGBA", (72, 48))
    pen = ImageDraw.Draw(image)
    if radio:
        pen.ellipse((2, 2, 45, 45), fill, edge, 4)
        if mark:
            pen.ellipse((15, 15, 32, 32), mark)
    else:
        pen.rounded_rectangle((2, 2, 45, 45), 9, fill, edge, 4)
        if mark:
            pen.line([(11, 24), (20, 33), (36, 15)], mark, 6, joint="curve")
    return ImageTk.PhotoImage(image.resize((24, 16), Image.Resampling.LANCZOS), master=parent)


def pixel_icon(parent, kind, scale=2):
    """共享小图标，透明边距留给文件名。"""
    image = Image.new("RGBA", (10, 8))
    pen = ImageDraw.Draw(image)
    if kind == "folder":
        pen.rectangle((0, 1, 3, 2), "#7791b1")
        pen.rectangle((0, 2, 7, 6), "#7791b1")
        pen.rectangle((0, 3, 7, 6), "#aac5e1")
    elif kind == ".map":
        for i in range(9):
            x, y = i % 3 * 3, i // 3 * 3
            pen.rectangle((x, y, x + 1, y + 1), "#ffc784" if i in (0, 3, 4, 5, 8) else "#825d40")
    elif kind == ".lua":
        pen.ellipse((0, 1, 6, 7), "#88a8ff")
        pen.ellipse((3, 2, 5, 4), "#324371")
        pen.rectangle((6, 0, 7, 1), "#bfceff")
    elif kind == "brand":
        pen.rectangle((0, 0, 6, 1), LED)
        pen.rectangle((0, 2, 1, 7), SIGNAL)
        pen.rectangle((6, 1, 7, 4), SIGNAL)
        pen.rectangle((3, 4, 6, 5), "#48c5b6")
        pen.rectangle((3, 7, 4, 7), "#6c9ef6")
    else:
        pen.rectangle((1, 0, 6, 7), "#8996af")
        for y in (2, 4):
            pen.line((2, y, 5, y), VOID)
    return ImageTk.PhotoImage(image.resize((10 * scale, 8 * scale), Image.Resampling.NEAREST), master=parent)


def landscape(parent, scale):
    """待机画面。只在创建窗口时生成，实际预览和旁观画面不叠加装饰。"""
    image = Image.new("RGBA", (96, 32))
    pen = ImageDraw.Draw(image)
    for x, y in ((7, 15), (22, 4), (31, 12), (44, 3), (70, 6), (81, 12), (90, 8)):
        pen.point((x, y), "#9caaf8")
    for x, y in ((15, 9), (76, 3)):
        pen.line((x - 1, y, x + 1, y), LED)
        pen.line((x, y - 1, x, y + 1), LED)
    pen.ellipse((47, 4, 65, 22), "#ffd99a")
    for y in range(13, 22, 3):
        pen.line((46, y, 66, y), "#e89589")
    pen.polygon([(7, 26), (35, 8), (46, 17), (50, 14), (65, 23), (73, 16), (87, 26)], "#5664a3")
    pen.polygon([(22, 17), (35, 8), (41, 13), (36, 11), (34, 14), (32, 12)], "#abbafa")
    pen.polygon([(4, 26), (19, 15), (32, 23), (41, 18), (57, 26), (70, 21), (79, 15), (92, 26)], "#275476")
    for x, h in ((9, 6), (17, 11), (23, 8), (72, 6), (80, 10), (87, 5)):
        pen.polygon([(x - 3, 26), (x, 26 - h), (x + 3, 26)], "#369c98")
    for y, x, end in ((26, 1, 94), (28, 15, 63), (28, 67, 83), (30, 32, 53), (30, 56, 60)):
        pen.line((x, y, end, y), LED if y == 26 else "#327a88")
    return ImageTk.PhotoImage(image.resize((96 * scale, 32 * scale), Image.Resampling.NEAREST), master=parent)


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
    elif kind == "mini":
        plate(c, 0, 7, 32, 18, STEEL, LIGHT, VOID)
        box(c, 3, 10, 26, 12, DARK)
        box(c, 5, 15, 9, 3, LED)
        box(c, 8, 12, 3, 9, LED)
        box(c, 19, 16, 3, 3, PAPER)
        box(c, 24, 13, 3, 3, SIGNAL)
    else:
        plate(c, 6, 0, 20, 32, STEEL, LIGHT, VOID)
        box(c, 8, 4, 16, 22, "#101c2b")
        for i in range(4):
            box(c, 12 + 2 * i, 9 + 2 * i, 2, 14 - 4 * i, LED)
        box(c, 14, 28, 4, 2, PAPER)
    return c
