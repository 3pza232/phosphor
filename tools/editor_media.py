"""资源预览只操作内存副本。声音播放不持有开发者的源文件。"""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import time
import tkinter as tk
from tkinter import ttk
import wave
import winsound

from PIL import ImageTk, Image

from editor_colors import colors as palette
from editor_ui import UI, project_title
from editor_watch import load_image


def waveform(data):
    with wave.open(BytesIO(data)) as wav:
        n, rate, channels, b = (
            wav.getnframes(),
            wav.getframerate(),
            wav.getnchannels(),
            wav.getsampwidth(),
        )
        if not n or not rate or b not in (1, 2, 3, 4):
            raise ValueError("请使用 PCM WAV")
        raw = wav.readframes(n)
        if len(raw) != n * b * channels:
            raise ValueError("WAV 数据不完整")
    scale = 1 << (8 * b - 1)

    def value(idx):
        if b == 1:
            return abs(raw[idx] - 128) / 128
        return abs(int.from_bytes(raw[idx : idx + b], "little", signed=True)) / scale

    bars = []
    for i in range(180):
        start, stop = i * n // 180, (i + 1) * n // 180
        step = max(1, (stop - start) // 100)
        bars.append(
            max(
                value((frame * channels + ch) * b)
                for frame in range(start, max(start + 1, stop), step)
                for ch in range(min(2, channels))
            )
        )
    return bars, n / rate, rate, channels


class Media(ttk.Frame):
    def __init__(self, parent, status):
        super().__init__(parent)
        self.status = status
        self.timer = self.audio = self.image = self.photo = None
        self.running = False
        self.index = 0
        self.info = tk.StringVar(value="从左侧文件树选择精灵图或 WAV 音频")
        project_title(self, self.info, bold=False, bg=palette.BG, fg=palette.DIM).pack(
            fill="x", padx=16, pady=14)
        self.controls = ttk.Frame(self, padding=(16, 0))
        self.gridbar = ttk.Frame(self, padding=(16, 0))
        self.values = []
        for name, value in (("帧宽", 32), ("帧高", 32), ("FPS", 10)):
            var = tk.StringVar(value=str(value))
            self.values.append(var)
            ttk.Label(self.gridbar, text=name).pack(side="left", padx=(0, 5))
            field = ttk.Spinbox(
                self.gridbar,
                textvariable=var,
                from_=1,
                to=60 if name == "FPS" else 8192,
                width=5,
                command=self.reset,
            )
            field.pack(side="left", padx=(0, 12))
            field.bind("<Return>", lambda _: self.reset())
            field.bind("<FocusOut>", lambda _: self.reset())
        ttk.Button(self.gridbar, text="上一帧", width=6, command=lambda: self.step(-1)).pack(side="left")
        ttk.Button(self.gridbar, text="下一帧", width=6, command=lambda: self.step(1)).pack(side="left", padx=(8, 0))
        self.position = tk.StringVar()
        self.play_button = ttk.Button(self.controls, text="播放", command=self.play, style="Go.TButton")
        self.play_button.pack(side="left")
        ttk.Button(self.controls, text="停止", command=self.stop).pack(side="left", padx=8)
        ttk.Label(self.controls, textvariable=self.position, font=("Consolas", -14)).pack(side="right")
        self.canvas = tk.Canvas(self, bg=palette.PANEL, highlightthickness=0, width=1, height=1)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.draw())
        self.bind("<Unmap>", lambda e: self.stop())
        self.draw()

    def clear(self):
        self.stop()
        if self.audio:
            self.audio.cleanup()
        self.audio = self.image = self.photo = None
        self.controls.pack_forget()
        self.gridbar.pack_forget()
        self.info.set("从左侧文件树选择精灵图或 WAV 音频")
        self.position.set("")
        self.draw()

    def open(self, name, data):
        self.clear()
        self.index = 0
        if name.suffix.lower() == ".wav":
            self.bars, self.duration, rate, channels = waveform(data)
            self.audio = TemporaryDirectory(prefix="phos-wave-")
            self.clip = Path(self.audio.name) / "sample.wav"
            self.clip.write_bytes(data)
            self.info.set(
                f"{name.name}     /     PCM   ·   {rate} Hz   ·   {channels} 声道   ·   {self.duration:.2f} 秒"
            )
            self.elapsed = 0
        else:
            self.image = load_image(data)
            w, h = self.image.size
            self.info.set(f"{name.name}     /     {w} × {h}    ·    从左到右逐行切帧")
            self.values[0].set(w)
            self.values[1].set(h)
            self.gridbar.pack(side="bottom", anchor="w", pady=(8, 12), before=self.canvas)
        self.controls.pack(side="bottom", fill="x", pady=(12, 0 if self.image else 12), before=self.canvas)
        self.draw()

    def stop(self):
        if self.timer:
            self.after_cancel(self.timer)
            self.timer = None
        if self.audio and self.running and os.getenv("PHOS_TEST_AUDIO") != "null":
            winsound.PlaySound(None, 0)
        self.running = False

    def play(self):
        self.stop()
        if self.audio:
            try:
                if os.getenv("PHOS_TEST_AUDIO") != "null":
                    winsound.PlaySound(
                        str(self.clip),
                        winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
                    )
            except RuntimeError as error:
                self.status(str(error))
                return
            self.started = time.monotonic()
            self.running = True
            self.tick()
        elif self.image and self.draw():
            self.timer = self.after(round(1000 / self.fps), self.tick)

    def tick(self):
        self.timer = None
        if self.audio:
            self.elapsed = min(self.duration, time.monotonic() - self.started)
            self.draw()
            if self.elapsed < self.duration:
                self.timer = self.after(50, self.tick)
        elif self.image:
            self.index = (self.index + 1) % self.count
            if self.draw():
                self.timer = self.after(round(1000 / self.fps), self.tick)

    def reset(self):
        self.stop()
        self.index = 0
        self.draw()

    def step(self, delta):
        self.stop()
        if self.draw():
            self.index = (self.index + delta) % self.count
            self.draw()

    def draw(self):
        c = self.canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if self.audio:
            self.position.set(f"{self.elapsed:.2f}  /  {self.duration:.2f} s")
            for i, peak in enumerate(self.bars):
                x = 18 + i * (w - 36) / len(self.bars)
                a = max(1, (h * 0.34) * peak)
                col = palette.MINT if i / len(self.bars) < self.elapsed / self.duration else palette.SCROLL
                c.create_rectangle(
                    x,
                    h / 2 - a,
                    x + max(1, (w - 36) / len(self.bars) - 1),
                    h / 2 + a,
                    fill=col,
                    width=0,
                )
        elif self.image:
            try:
                fw, fh, self.fps = map(lambda v: int(v.get()), self.values)
                iw, ih = self.image.size
                if min(fw, fh) < 1 or iw % fw or ih % fh or not 1 <= self.fps <= 60:
                    raise ValueError()
            except ValueError:
                self.position.set("检查帧尺寸和帧率")
                return False
            cols = iw // fw
            self.count = cols * (ih // fh)
            self.index %= self.count
            row, col = divmod(self.index, cols)
            self.position.set(f"{self.index + 1} / {self.count}")
            sprite = self.image.crop((col * fw, row * fh, (col + 1) * fw, (row + 1) * fh))
            scale = min(max(1, w - 40) / fw, max(1, h - 40) / fh, 16)
            size = (max(1, round(fw * scale)), max(1, round(fh * scale)))
            sprite = sprite.resize(size, Image.Resampling.NEAREST)
            if sprite.mode == "RGBA":
                if getattr(self, "checker_size", None) != (size, palette.mode):
                    self.checker_size = (size, palette.mode)
                    self.checker = Image.new("RGB", size, palette.SURFACE)
                    for y in range(0, size[1], 10):
                        for x in range(y % 20, size[0], 20):
                            self.checker.paste(palette.EDGE, (x, y, x + 10, y + 10))
                board = self.checker.copy()
                board.paste(sprite, mask=sprite.getchannel("A"))
                sprite = board
            self.photo = ImageTk.PhotoImage(sprite, master=c)
            c.create_image(w / 2, h / 2, image=self.photo)
            return True
        else:
            c.create_text(
                w / 2,
                h / 2,
                text="精灵帧动画    /    音频预览",
                font=(UI, -16),
                fill=palette.DIM,
            )
        return False
