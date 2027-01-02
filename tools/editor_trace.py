"""查看 SDK 验收历史。仅打开本项目下选定批次的报告和截图。"""

import json
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from editor_colors import colors as palette
from editor_ui import Combo, MONO, UI, label
from editor_watch import load_image, shared_read
from project_scenario import LIMITS, checks_for



def read_local(path):
    if path.resolve(strict=True) != path:
        raise ValueError("无法读取重定向的验收记录")
    return shared_read(path, 8 * 1024**2)


def read_trace(folder):
    data = json.loads(read_local(folder / "state.json"))
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("steps"), list)
        or not 1 <= len(data["steps"]) <= LIMITS["steps"]
    ):
        raise ValueError("无效的验收记录")
    if type(data.get("seed")) is not int:
        raise ValueError("缺少随机种子")
    last = 0
    for item in data["steps"]:
        if (
            not isinstance(item, dict)
            or type(item.get("frame")) is not int
            or not last < item["frame"] <= LIMITS["frames"]
            or not isinstance(item.get("expect"), dict)
            or not isinstance(item.get("keys"), list)
            or not all(isinstance(k, str) for k in item["keys"])
            or "debug" not in item
        ):
            raise ValueError("无效的步骤")
        try:
            item["checks"], item["errors"] = checks_for(item)
        except (TypeError, KeyError) as error:
            raise ValueError("验收记录格式错误") from error
        last = item["frame"]
    return data


class TraceView(ttk.Frame):
    def __init__(self, parent, pin):
        super().__init__(parent)
        self.photo = self.image = None
        self.steps = []
        self.timer = None
        self.bind("<Unmap>", self.stop_replay)
        top = ttk.Frame(self, padding=(16, 10))
        top.pack(fill="x")
        def back():
            pin()
            self.close()

        self.back = ttk.Button(top, text="←  开发记录", command=back)
        self.back.pack(side="left")
        self.summary = label(top, size=14, bold=True, bg=palette.BG)
        self.summary.pack(side="left", padx=16)
        self.meta = label(top, bg=palette.BG, fg=palette.DIM)
        self.meta.pack(side="right")
        left = ttk.Frame(self)
        left.pack(side="left", fill="y", padx=(0, 16))
        self.rows = ttk.Treeview(
            left, columns=("frame", "keys", "result"), show="headings", selectmode="browse"
        )
        for key, text, width in (("frame", "帧", 62), ("keys", "持续按键", 144), ("result", "检查", 94)):
            self.rows.column(key, width=width, anchor="center")
            self.rows.heading(key, text=text)
        self.rows.tag_configure("fail", foreground=palette.FAIL)
        scroll = ttk.Scrollbar(left, command=self.rows.yview)
        scroll.pack(side="right", fill="y")
        self.rows.configure(yscrollcommand=scroll.set)
        self.rows.pack(side="left", fill="both", expand=True)
        self.rows.bind("<<TreeviewSelect>>", self.select)
        self.rows.bind("<ButtonPress>", self.stop_replay)
        self.rows.bind("<KeyPress>", self.stop_replay)
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=(0, 16), pady=(0, 10))
        self.caption = label(bar, bg=palette.BG, fg=palette.INK, bold=True)
        self.caption.configure(width=1)
        self.caption.pack(side="left", fill="x", expand=True)
        self.layer = Combo(
            bar, values=("实际画面", "参考画面", "差异高亮"), width=10, state="readonly"
        )
        self.layer.bind("<<ComboboxSelected>>", self.select)
        self.layer.bind("<ButtonPress>", self.stop_replay)
        self.canvas = tk.Canvas(self, bg=palette.DEEP, width=1, height=1, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=(0, 16))
        self.canvas.bind("<Configure>", lambda _: self.draw())
        bottom = ttk.Frame(self)
        bottom.pack(side="bottom", before=self.canvas, fill="x", padx=(0, 16), pady=(10, 12))
        self.text = tk.Text(
            bottom,
            height=5,
            width=1,
            bg=palette.PANEL,
            fg=palette.INK,
            font=(MONO, -13),
            padx=12,
            pady=8,
            wrap="word",
            borderwidth=0,
            highlightthickness=0,
            state="disabled",
        )
        bar = ttk.Scrollbar(bottom, command=self.text.yview)
        bar.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=bar.set)
        self.text.pack(fill="x", expand=True)
        self.text.tag_configure("fail", foreground=palette.FAIL)
        self.text.tag_configure("pass", foreground=palette.MINT)
        self.text.tag_configure("debug", foreground=palette.DIM)

    def close(self):
        self.stop_replay()
        self.place_forget()
        self.image = self.photo = None
        self.steps = []
        self.rows.delete(*self.rows.get_children())
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")

    def open(self, folder, stamp, *, automatic=False):
        data = read_trace(folder)
        self.close()
        self.folder = folder
        self.steps = data["steps"]
        checks = sum(s["checks"] for s in self.steps)
        failures = sum(len(s["errors"]) for s in self.steps)
        first = None
        for i, step in enumerate(self.steps):
            count = len(step["errors"])
            if count and first is None:
                first = i
            result = f"{count} 失败" if count else f"{step['checks']} 通过" if step["checks"] else "—"
            self.rows.insert(
                "",
                "end",
                iid=str(i),
                values=(step["frame"], " + ".join(step["keys"]) or "松开全部", result),
                tags=("fail",) if count else (),
            )
        self.summary.configure(
            text=f"验收回看    {checks - failures} / {checks} 通过" if checks else "仅回放    ·    0 项检查",
            fg=palette.FAIL if failures else palette.MINT if checks else palette.DIM,
        )
        details = [stamp, data.get("lang"), f"种子 {data['seed']}", f"{self.steps[-1]['frame']} 帧"]
        self.meta.configure(text="    ·    ".join(str(part) for part in details if part))
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        # 无窗口验收通常在一次扫描内完成。只串看已经保存的帧，遇到失败直接定位。
        captured = [i for i, step in enumerate(self.steps) if "screenshot" in step]
        if automatic and first is None and captured:
            self.replay(captured)
            return
        self.show_step(first if first is not None else len(self.steps) - 1)
        if not automatic:
            self.rows.focus_set()

    def show_step(self, number):
        index = str(number)
        self.rows.selection_set(index)
        self.rows.focus(index)
        self.rows.see(index)

    def stop_replay(self, event=None):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None

    def replay(self, captured):
        self.timer = None
        self.show_step(captured[0])
        if len(captured) > 1:
            self.timer = self.after(850, self.replay, captured[1:])

    def select(self, event):
        if not self.rows.selection():
            return
        index = int(self.rows.selection()[0])
        step = self.steps[index]
        frame = step["frame"]
        start = self.steps[index - 1]["frame"] + 1 if index else 1
        keys = " + ".join(step["keys"]) or "松开全部"
        span = str(frame) if frame == start else f"{start} – {frame}"
        self.caption.configure(text=f"步骤 {index + 1}    /    第 {span} 帧    ·    {keys}")
        if event.widget is self.rows:
            self.layer.current(0)
        if "visual" in step:
            self.layer.pack(side="right", before=self.caption)
        else:
            self.layer.pack_forget()
            self.layer.current(0)
        self.image = None
        self.message = "此步骤未请求截图"
        if "screenshot" in step:
            # 只使用经过校验的帧号，忽略报告中原机器的绝对路径。
            try:
                suffix = ("png", "ref.png", "diff.png")[self.layer.current()]
                self.image = load_image(read_local(self.folder / f"state.json.{frame}.{suffix}"))
            except (OSError, RuntimeError, ValueError, Image.DecompressionBombError):
                self.message = "截图已清理或不可读"
        self.draw()
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")

        def fmt(value):
            return json.dumps(value, ensure_ascii=False)

        errors = {item["path"]: item for item in step["errors"]}
        for path, error in errors.items():
            actual = "缺少字段" if error.get("missing") else fmt(error["actual"])
            self.text.insert("end", f"{path}    期望 {fmt(error['expected'])}    实际 {actual}\n", "fail")
        passed = [f"{k} = {fmt(v)}" for k, v in step["expect"].items() if k not in errors]
        if passed:
            self.text.insert("end", "通过    " + "    ·    ".join(passed) + "\n", "pass")
        if "visual" in step:
            v = step["visual"]
            self.text.insert(
                "end",
                f"参考图 {v.get('baseline')}    差异 {v['changed']} 像素    上限 {v['max_pixels']}    范围 {v.get('bbox')}\n",
                "debug",
            )
        timing = step.get("step_ms")
        if isinstance(timing, dict):
            self.text.insert(
                "end", f"逻辑步    P95 {timing.get('p95')} ms    峰值 {timing.get('peak')} ms\n", "debug"
            )
        self.text.insert("end", "观察状态    " + fmt(step["debug"]), "debug")
        self.text.configure(state="disabled")

    def draw(self):
        c = self.canvas
        c.delete("all")
        self.photo = None
        if not self.steps:
            return
        w, h = c.winfo_width(), c.winfo_height()
        if self.image is None:
            c.create_text(w / 2, h / 2, text=getattr(self, "message", ""), fill=palette.DIM, font=(UI, -14))
            return
        scale = min(w / self.image.width, h / self.image.height)
        size = tuple(max(1, round(n * scale)) for n in self.image.size)
        image = self.image.resize(
            size, Image.Resampling.NEAREST if scale >= 1 else Image.Resampling.LANCZOS
        )
        self.photo = ImageTk.PhotoImage(image, master=c)
        c.create_image(w / 2, h / 2, image=self.photo)
