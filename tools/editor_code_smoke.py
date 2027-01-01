"""工作区编辑、补全、主题、冲突恢复及快捷键的 Windows 桌面验收。"""

import codecs
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from unittest.mock import patch

from editor import Editor, OUT
from editor_colors import colors
from editor_lsp import executable
from editor_settings import DEFAULTS, load, store
import editor_files


def check(view, project):
    root = view.root
    errors = []
    root.report_callback_exception = lambda kind, err, tb: errors.append(str(err))

    def wait(until):
        deadline = time.monotonic() + 12
        while True:
            root.update()
            assert not errors, errors
            if until():
                return
            assert time.monotonic() < deadline, view.status.get()
            time.sleep(.02)

    wait(lambda: view.tree.exists("main.lua"))
    view.tree.selection_set("main.lua")
    code = view.code_view
    body = code.body
    path = project / "main.lua"
    wait(lambda: body.winfo_ismapped() and code.path == path)
    root.focus_force()
    body.focus_force()
    root.update()
    assert body["state"] == "normal" and not code.dirty
    assert body.tag_ranges("key")
    original = path.read_bytes()
    assert body.get("1.0", "end-1c") == "local score = 7\n"
    body.mark_set("insert", "end-1c")
    body.insert("insert", "phos.screen.pr")
    root.update()
    code.request()
    assert "print" in code.names, code.names
    body.event_generate("<Escape>")
    assert not code.names
    body.delete("2.0", "end-1c")
    body.insert("insert", "phos.screen.")
    root.update()
    code.request()
    assert len(code.names) > 2
    body.event_generate("<Down>")
    assert code.selected == 1
    body.event_generate("<Up>")
    assert code.selected == 0
    body.event_generate("<Escape>")
    view.apply_settings(dict(view.options, next="Ctrl+J", previous="Ctrl+K", delay=0))
    root.update()
    body.focus_force()
    body.event_generate("<KeyPress-p>")
    body.event_generate("<KeyPress-Control_L>")
    wait(lambda: "print" in code.names)
    body.event_generate("<KeyRelease-p>")
    # Windows Tk 无法用 event_generate 生成 Control_R（返回未知键码）。
    right = tk.Event()
    right.keysym = "Control_R"
    right.state = 4
    code.keydown(right)
    assert code.names and code.selected == 0
    body.event_generate("<KeyPress-Control_L>")
    for _ in range(2):
        body.event_generate("<Control-j>")
        assert code.selected == 1
        body.event_generate("<Control-k>")
        assert code.selected == 0
    body.event_generate("<KeyRelease-Control_L>")
    assert code.names and body.get("2.0", "end-1c") == "phos.screen.p"
    code.move(code.names.index("print") - code.selected)
    body.event_generate("<Tab>")
    root.update()
    assert body.get("2.0", "end-1c") == "phos.screen.print"
    assert path.read_bytes() == original
    body.event_generate("<Control-s>")
    root.update()
    assert not code.dirty and path.read_bytes() == original + b"phos.screen.print"
    body.insert("insert", "()")
    root.update()
    body.edit_undo()
    assert not code.dirty
    body.edit_redo()
    assert code.dirty
    view.show_source("暂时切换到只读报告")
    assert view.code_draft.winfo_manager() and view.source_view.body["state"] == "disabled"
    view.show_code()
    root.update()
    assert body.get("2.0", "end-1c") == "phos.screen.print()"
    with patch("tkinter.messagebox.askyesnocancel", return_value=None):
        view.home()
    assert view.project == project and code.dirty
    if executable():
        body.insert("end-1c", "\nlocal hero={strength=12}\nhero.str")
        body.mark_set("insert", "end-1c")
        root.update()
        wait(lambda: "已连接" in code.client.status)
        started = time.perf_counter()
        code.request()
        wait(lambda: "strength" in code.names)
        print(f"LuaLS 成员补全通过 {(time.perf_counter()-started)*1000:.1f} ms")
        code.dismiss()
    old = body["selectbackground"]
    view.apply_settings(dict(view.options, theme="light", size=18, save="Ctrl+D", lsp=False))
    root.update()
    assert body["selectbackground"] == colors.SELECT != old and code.dirty
    assert body.tag_cget("key", "foreground") == colors.KEY
    assert load(view.preference_path)["save"] == "Ctrl+D"
    body.focus_force()
    body.event_generate("<Control-d>")
    root.update()
    assert not code.dirty and path.read_bytes().startswith(codecs.BOM_UTF8)
    view.apply_settings(dict(view.options, theme="dark"))
    assert body["selectbackground"] == old
    win = view.settings()
    root.update()
    assert win.winfo_ismapped()
    win.grab_release()
    win.destroy()
    view.tree.see("main.lua")
    root.update()
    x, y, w, h = view.tree.bbox("main.lua")
    with patch("os.startfile") as launch:
        for stamp in (1000, 1100):
            view.tree.event_generate("<ButtonPress-1>", x=x+36, y=y+h//2, time=stamp)
            view.tree.event_generate("<ButtonRelease-1>", x=x+36, y=y+h//2, time=stamp+10)
            root.update()
        launch.assert_called_once_with(path)
    body.insert("end-1c", "\n-- 修改")
    path.write_bytes(b"return 42")
    with patch("tkinter.messagebox.showerror") as error:
        assert not code.save() and code.dirty
        assert path.read_bytes() == b"return 42"
        error.assert_called_once()
    with patch("tkinter.messagebox.askyesno", return_value=True):
        code.reload()
    assert not code.dirty and body.get("1.0", "end-1c") == "return 42"
    # 模拟检查与系统替换之间又有一次独立写入。
    replace = editor_files.replace_windows

    def concurrent(target, staged, backup):
        target.write_bytes(b"return 43")
        replace(target, staged, backup)

    body.insert("end-1c", "0")
    with patch("editor_files.replace_windows", concurrent), patch("tkinter.messagebox.showerror"):
        assert not code.save() and code.dirty
    assert path.read_bytes() == b"return 420"
    assert [p.read_bytes() for p in (project / ".phosphor/recovery").iterdir()] == [b"return 43"]
    # 长文件末尾必须既能高亮，也能命中文档词汇。保持真实 Tk 输入和滚动。
    code.stop_service()
    code.configure_editor(dict(view.options, lsp=False))
    large = b"-- padding\n" * 44000 + b"local lastDocumentSymbol = 3\nlastDoc"
    assert code.open_file(project, path, large, reload=True)
    body.mark_set("insert", "end-1c")
    body.see("insert")
    wait(lambda: "key" in body.tag_names("44001.1"))
    started = time.perf_counter()
    code.request()
    assert "lastDocumentSymbol" in code.names
    print(f"Document completion ({len(large)} bytes): {(time.perf_counter()-started)*1000:.1f} ms")
    code.dismiss()
    body.insert("insert", "u")
    # 超长单行的末尾连续输入期间，旧的索引、着色计时器不能切回前一份文档。
    assert code.open_file(project, path, b" " * 120000 + b"phos.screen.", reload=True)
    body.mark_set("insert", "end-1c")
    body.see("insert")
    body.focus_force()
    root.update()
    for letter in "pri":
        body.event_generate(f"<KeyPress-{letter}>")
        body.event_generate(f"<KeyRelease-{letter}>")
    wait(lambda: "print" in code.names)
    body.event_generate("<Tab>")
    assert body.get("end-6c", "end-1c") == "print"
    with patch("tkinter.messagebox.askyesnocancel", return_value=False):
        view.home()
    root.update()
    view.listing.selection_set(str(project))
    x, y, _, h = view.listing.bbox(str(project), "name")
    view.listing.event_generate("<Button-3>", x=x+12, y=y+h//2)
    root.update()
    menu = root.grab_current()
    assert menu and menu.winfo_ismapped()
    menu.event_generate("<Down>")
    menu.event_generate("<Escape>")
    root.update()
    assert root.grab_current() is None
    assert not errors, errors


def main():
    out = OUT / "editor"
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as folder:
        base = Path(folder).resolve()
        prefs = base / "legacy.json"
        prefs.write_text('{"delay": 160, "next": "Ctrl+J"}')
        assert load(prefs) == dict(DEFAULTS, next="Ctrl+J")
        store(prefs, dict(DEFAULTS, delay=160))
        assert load(prefs)["delay"] == 160
        project = base / "workspace"
        project.mkdir()
        (project / "manifest.lua").write_text('return {id="workspace", name="Workspace", entry="main.lua"}')
        (project / "main.lua").write_bytes(codecs.BOM_UTF8 + b"local score = 7\r\n")
        root = tk.Tk()
        app = Editor(root, project, base / "test.db")
        try:
            check(app, project)
        finally:
            with patch("tkinter.messagebox.askyesnocancel", return_value=False):
                app.close()
    print("工作区文件、补全、主题、键位与并发保存通过")


if __name__ == "__main__":
    main()
