"""工作区文本编辑。文档、撤销栈和补全请求不会与只读差异视图共用。"""

import codecs
from queue import Empty
import re
import tkinter as tk
from tkinter import font, messagebox

from editor_colors import colors as c
from editor_files import save_file
from editor_lsp import LuaClient, api_index, document_words, executable, suggestions
from editor_settings import keystroke, popup
from editor_ui import Action, SourceView, label, MONO, fit_tail, focused_widget, project_title
from editor_watch import shared_read

LIMIT = 512 * 1024
LONG_LINE = 4096
TEXT = {".lua", ".json", ".txt", ".md", ".csv", ".tsv", ".ini", ".cfg", ".toml",
        ".xml", ".yaml", ".yml", ".js", ".css", ".html", ".py", ".glsl", ".vert", ".frag", ".gitignore"}


class CodeView(SourceView):
    def __init__(self, parent, pin, status, refresh, settings, stub, shortcut):
        super().__init__(parent, pin, editable=True)
        self.status, self.refresh = status, refresh
        self.stub = stub
        self.shortcut = shortcut
        self.indexed = api_index(stub)
        self.words = {}
        self.body.tag_configure("segment", underline=False)
        self.segmented = False
        self.segment_limit = LONG_LINE
        self.index_job = self.viewport = None
        self.path = self.project = self.client = None
        self.version = 0
        self.highlight_job = self.input_job = self.trigger = self.poll = None
        self.original = self.baseline = None
        self.names = []
        self.popup = tk.Frame(self.body, bg=c.BORDER, padx=1, pady=1)
        self.choices = tk.Listbox(self.popup, bg=c.SURFACE, fg=c.INK, selectbackground=c.SELECT,
                                  selectforeground=c.INK, activestyle="none", exportselection=False,
                                  highlightthickness=0, relief="flat", bd=5, width=36)
        self.choices.pack(fill="both")
        self.signature = label(self.popup, fg=c.MINT, face=MONO, size=12, width=1)
        self.signature.configure(padx=10, pady=7)
        self.signature_face = font.Font(self.signature, font=self.signature["font"])
        self.signature.pack(fill="x")
        self.choices.bind("<Button-1>", self.pick)
        self.bar = bar = tk.Frame(self, bg=c.PANEL, padx=16, pady=10)
        bar.pack(before=self.content, fill="x")
        self.save_btn = Action(bar, "保存", self.save, 88, "\ue74e", bg=c.PANEL, height=30)
        self.save_btn.pack(side="right")
        Action(bar, "重读", self.reload, 84, "\ue72c", bg=c.PANEL, height=30).pack(side="right", padx=8)
        self.filename = tk.StringVar(bar)
        self.caption = project_title(bar, self.filename, fg=c.INK)
        self.caption.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.info = label(bar, fg=c.DIM, size=12)
        self.info.pack(side="right", padx=5)
        self.gutter.configure(width=56)
        self.gutter.pack(side="left", fill="y", before=self.body)
        body = self.body
        body.configure(undo=True, maxundo=500, insertwidth=2, exportselection=False)
        body.bind("<<Modified>>", self.changed)
        body.bind("<KeyPress>", self.keydown, add="+")
        body.bind("<Button-3>", self.context_menu)
        for pattern in ("<FocusOut>", "<ButtonPress>", "<MouseWheel>", "<Unmap>", "<Configure>"):
            body.bind(pattern, lambda _: self.dismiss(), add="+")
        self.configure_editor(settings)

    def context_menu(self, event):
        self.dismiss()
        body = self.body
        commands = []
        if body.tag_ranges("sel"):
            commands.extend([("复制    Ctrl+C", lambda: body.event_generate("<<Copy>>"), c.INK),
                             ("剪切    Ctrl+X", lambda: body.event_generate("<<Cut>>"), c.INK)])
        commands.extend([("粘贴    Ctrl+V", lambda: body.event_generate("<<Paste>>"), c.INK),
                         ("全选    Ctrl+A", lambda: body.tag_add("sel", "1.0", "end-1c"), c.INK),
                         None, ("保存    " + self.options["save"], self.save, c.MINT)])
        body.focus_set()
        popup(self.winfo_toplevel(), event.x_root, event.y_root, commands)
        return "break"

    def configure_editor(self, options):
        restart = self.client is None or any(self.options[k] != options[k] for k in ("server", "lsp"))
        self.dismiss()
        if restart:
            self.stop_service()
        self.options = options
        self.face = font.Font(self, family="Consolas", size=-options["size"])
        self.body.configure(font=self.face, tabs=(self.face.measure(" " * options["indent"]),))
        self.choices.configure(font=self.face)
        if restart:
            self.start_service()

    def start_service(self):
        if not self.lua:
            return
        server = executable(self.options["server"]) if self.options["lsp"] else None
        if server:
            self.client = LuaClient(server, self.project, self.stub)
            self.client.open(self.version, self.path, self.body.get("1.0", "end-1c"))
            self.after(250, self.service_status, self.client)
        self.describe()

    def service_status(self, client):
        if self.client is client:
            if client.status not in self.info['text']:
                self.describe()
            if not client.closed.is_set():
                self.after(1000, self.service_status, client)

    def stop_service(self):
        self.dismiss()
        if self.client:
            self.client.close()
            self.client = None

    @property
    def lua(self):
        return self.path and self.path.suffix.lower() == ".lua"

    @property
    def dirty(self):
        return bool(self.path and self.body.get("1.0", "end-1c") != self.baseline)

    def describe(self, dirty=None):
        if not self.path:
            return
        name = self.path.relative_to(self.project).as_posix()
        if dirty is None:
            dirty = self.dirty
        self.filename.set(("●  " if dirty else "") + name)
        self.caption.configure(fg=c.WARN if dirty else c.INK)
        mode = self.client.status if self.client else "本地补全" if self.lua else "文本"
        newline = "CRLF" if self.newline == "\r\n" else "LF"
        self.info.configure(text=f"{mode}    ·    UTF-8    {newline}")

    def confirm(self, snapshot=False):
        if not self.dirty:
            return True
        prompt = f"保存 {self.path.name} 的修改吗？\n"
        prompt += "选择否将使用磁盘版本，并保留草稿。" if snapshot else "选择否将放弃当前草稿。"
        choice = messagebox.askyesnocancel("文件尚未保存", prompt, parent=self.winfo_toplevel())
        return self.save() if choice else choice is False

    def reset(self):
        self.stop_service()
        self.clear_jobs()
        self.path = None
        self.body.configure(state="normal")
        self.body.delete("1.0", "end")
        self.body.edit_reset()
        self.body.edit_modified(False)
        self.original = self.baseline = None

    def open_file(self, project, path, data, *, reload=False):
        if not reload and self.path == path and (self.dirty or data == self.original):
            return True
        text = data.decode("utf-8-sig")
        if "\x00" in text:
            raise ValueError("二进制文件请双击使用系统应用打开")
        newline = "\r\n" if "\r\n" in text else "\n"
        text = text.replace("\r\n", "\n")
        if "\r" in text:
            raise ValueError("暂不支持单独的 CR 换行")
        mixed = text.replace("\n", newline).encode() != data.removeprefix(codecs.BOM_UTF8)
        if not reload and not self.confirm():
            return False
        reuse = self.client and self.project == project and path.suffix.lower() == ".lua"
        if not reuse:
            self.stop_service()
        self.dismiss()
        self.clear_jobs()
        self.words = document_words(text) if path.suffix.lower() == ".lua" else {}
        self.project, self.path = project, path
        self.mixed = mixed
        self.newline, self.original, self.baseline = newline, data, text
        body = self.body
        body.configure(state="normal")
        body.delete("1.0", "end")
        body.insert("1.0", text)
        self.segment_text(text)
        body.mark_set("insert", "1.0")
        body.edit_reset()
        body.edit_modified(False)
        body.xview_moveto(0)
        body.yview_moveto(0)
        if reuse:
            self.client.open(self.version, self.path, text)
        else:
            self.start_service()
        self.describe()
        self.syntax()
        return True

    def reload(self):
        try:
            if self.path.resolve() != self.path:
                raise ValueError("文件路径已经改变")
            if self.dirty and not messagebox.askyesno("重新读取", "放弃草稿并读取磁盘上的最新内容？"):
                return
            data = shared_read(self.path, LIMIT)
            self.open_file(self.project, self.path, data, reload=True)
        except (OSError, ValueError) as error:
            messagebox.showerror("无法重读", str(error))

    def save(self):
        if not self.dirty:
            return True
        if self.mixed and not messagebox.askyesno("换行符混用", "保存时将统一为 CRLF，继续吗？"):
            return False
        text = self.body.get("1.0", "end-1c")
        try:
            data = text.replace("\n", self.newline).encode("utf8")
            if self.original.startswith(codecs.BOM_UTF8):
                data = codecs.BOM_UTF8 + data
            if len(data) > LIMIT or b"\0" in data:
                raise ValueError("仅支持不含空字节、最大 512 KiB 的文本")
            save_file(self.project, self.path, self.original, data)
        except (OSError, ValueError) as error:
            messagebox.showerror("未能正常保存", str(error), parent=self.winfo_toplevel())
            return False
        self.mixed = False
        self.original, self.baseline = data, text
        self.body.edit_separator()
        self.dismiss()
        self.describe()
        self.status("已保存    " + self.path.relative_to(self.project).as_posix())
        self.refresh()
        return True

    def changed(self, event):
        if not self.body.edit_modified():
            return
        self.body.edit_modified(False)
        if self.path:
            # 普通输入已在按下时清理旧请求，保留即将为本次编辑启动的计时器。
            if not self.input_job:
                self.dismiss()
            # 贴入超长行时要赶在第一次重绘前分段。
            if int(self.body.index("insert lineend").split(".")[1]) > self.segment_limit:
                self.segment_text(self.body.get("1.0", "end-1c"))
            self.clear_jobs()
            self.index_job = self.after(100, self.index_text)
            self.highlight_job = self.after(45, self.syntax)

    def clear_jobs(self):
        for job in (self.index_job, self.highlight_job):
            if job:
                self.after_cancel(job)
        self.index_job = self.highlight_job = self.viewport = None

    def segment_text(self, text):
        # Win32 Tk 测量超长连续字形可能阻塞重绘。用无可见变化的标签切分绘制，
        # 保留原始文本、横向滚动、撤销记录和 LuaLS 的行列坐标。
        if self.segmented:
            self.body.tag_remove("segment", "1.0", "end")
        self.segmented = False
        self.segment_limit = LONG_LINE
        if len(text) <= LONG_LINE:
            return
        for n, line in enumerate(text.split("\n"), 1):
            if len(line) <= LONG_LINE:
                continue
            spans = [f"{n}.{x}" for x in range(0, len(line), 1024)]
            if len(spans) % 2:
                spans.append(f"{n}.end")
            self.body.tag_add("segment", *spans)
            self.segmented = True
            self.segment_limit = max(self.segment_limit, len(line) + 1024)

    def index_text(self):
        self.index_job = None
        text = self.body.get("1.0", "end-1c")
        self.segment_text(text)
        if self.lua:
            self.words = document_words(text)
        self.describe(text != self.baseline)

    def scrolled(self, first, last):
        super().scrolled(first, last)
        if self.lua and not self.highlight_job:
            self.highlight_job = self.after_idle(self.syntax)

    def syntax(self):
        self.highlight_job = None
        if not self.lua:
            return
        body = self.body
        start = max(1, int(body.index("@0,0").split(".")[0]) - 10)
        stop = int(body.index(f"@0,{body.winfo_height()}").split(".")[0]) + 11
        if self.viewport == (start, stop):
            return
        self.viewport = start, stop
        first, last = f"{start}.0", f"{stop}.0"
        for tag in self.tokens.groupindex:
            body.tag_remove(tag, first, last)
        ranges = {}
        for n, line in enumerate(body.get(first, last).split("\n"), start):
            for match in self.tokens.finditer(line):
                ranges.setdefault(match.lastgroup, []).extend((f"{n}.{match.start()}", f"{n}.{match.end()}"))
        for key, spans in ranges.items():
            body.tag_add(key, *spans)

    def dismiss(self):
        self.version += 1
        self.names = []
        self.popup.place_forget()
        for job in (self.input_job, self.trigger, self.poll):
            if job:
                self.after_cancel(job)
        self.input_job = self.trigger = self.poll = None

    def keydown(self, event):
        if event.keysym in ("Control_L", "Control_R", "Shift_L", "Shift_R", "Alt_L", "Alt_R"):
            return
        combo = keystroke(event)
        if self.lua and combo == self.options["complete"]:
            self.request()
            return "break"
        if self.names:
            for key, action in (("accept", self.accept), ("previous", lambda: self.move(-1)),
                                ("next", lambda: self.move(1)), ("dismiss", self.dismiss)):
                if combo == self.options[key]:
                    action()
                    return "break"
        if combo == self.options["dismiss"] and (self.input_job or self.trigger or self.poll):
            self.dismiss()
            return "break"
        self.dismiss()
        if combo in (self.options[k] for k in ("save", "play", "preview", "expand", "export")):
            return self.shortcut(event)
        if combo == "Tab":
            if self.body.tag_ranges("sel"):
                self.body.delete("sel.first", "sel.last")
            self.body.insert("insert", " " * self.options["indent"])
            return "break"

        if (self.lua and self.options["auto"] and not event.state & 4 and
                (re.fullmatch(r"[a-zA-Z0-9_.:]", event.char or event.keysym)
                 or event.keysym in ("period", "colon", "underscore"))):
            # Tk 的 Text 类绑定会在本回调返回后插入字符，无需等待松键。
            self.input_job = self.after_idle(self.schedule_completion)

    def schedule_completion(self):
        self.input_job = None
        if self.lua and focused_widget(self.body) == self.body:
            self.trigger = self.after(self.options["delay"], self.request)

    def request(self, retries=2):
        self.dismiss()
        if not self.lua:
            return
        body = self.body
        before = body.get("insert linestart" if self.client else "insert -512 chars", "insert").split("\n")[-1]
        # 限定光标前的表达式长度，避免在很长的行上反复回溯。
        expr = re.search(r"[a-zA-Z_]\w*(?:[.:]\w*)*$", before[-512:])
        token = expr[0] if expr else ""
        self.prefix = re.split("[.:]", token)[-1]
        self.anchor = body.index("insert")
        self.results = suggestions(self.indexed, token, self.words)
        self.present()
        if self.client and not self.client.closed.is_set():
            self.retries = retries
            self.client.complete(self.version, self.path, body.get("1.0", "end-1c"), int(self.anchor.split(".")[0])-1,
                                 len(before.encode("utf-16-le")) // 2)
            self.poll = self.after(12, self.receive, 78)

    def receive(self, left):
        self.poll = None
        if self.body.index("insert") != self.anchor or not self.client:
            self.dismiss()
            return
        while True:
            try:
                version, names = self.client.results.get_nowait()
            except Empty:
                break
            if version == self.version:
                # LuaLS 可能已完成握手，但仍在加载工作区配置。
                if not names and not self.results and self.retries:
                    self.trigger = self.after(380, self.request, self.retries - 1)
                    return
                self.results.update({k: v for k, v in names.items()
                                     if k.lower().startswith(self.prefix.lower()) and k != self.prefix})
                self.present()
                return
        if left and not self.client.closed.is_set():
            self.poll = self.after(12 if left > 74 else 40, self.receive, left-1)

    def present(self):
        rect = self.body.bbox("insert")
        if not self.results or not rect:
            return
        selected = self.names[self.selected] if self.names else None
        self.names = sorted(self.results, key=str.lower)[:100]
        self.choices.delete(0, "end")
        self.choices.insert(0, *("  " + name for name in self.names))
        x, y, _, h = rect
        available = self.body.winfo_height()
        below = available - y - h
        rows = max(1, (max(y, below) - 48) // (self.face.metrics("linespace") + 1))
        self.choices.configure(height=min(7, len(self.names), rows))
        self.popup.update_idletasks()
        width = min(self.body.winfo_width(), 390)
        height = self.popup.winfo_reqheight()
        self.popup.place(x=max(0, min(x, self.body.winfo_width()-width)),
                         y=y+h if height <= below else max(0, y-height), width=width)
        self.selected = self.names.index(selected) if selected in self.names else 0
        self.move(0)

    def move(self, step):
        self.selected = (self.selected + step) % len(self.names)
        self.choices.selection_clear(0, "end")
        self.choices.selection_set(self.selected)
        self.choices.see(self.selected)
        detail = str(self.results[self.names[self.selected]]).split("\n")[0]
        text = f"{self.selected+1}/{len(self.names)}   {detail}"
        self.signature.configure(text=fit_tail(self.signature_face, text,
                                              min(390, self.body.winfo_width()) - 24, middle=True))

    def pick(self, event):
        if event.y < 5 or event.y >= self.choices.winfo_height() - 5:
            return "break"
        self.selected = self.choices.nearest(event.y)
        self.accept()
        return "break"

    def accept(self):
        if self.names and self.body.index("insert") == self.anchor:
            self.body.edit_separator()
            self.body.replace(f"insert-{len(self.prefix)}c", "insert", self.names[self.selected])
            self.body.edit_separator()
            self.body.see("insert")
        self.dismiss()
        self.body.focus_set()
