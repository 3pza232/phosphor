"""真实 Tk 窗口操作、模板项目与字符地图往返。仅使用隔离目录。"""

from contextlib import ExitStack
import os
import subprocess
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch
import zipfile

from PIL import Image

from editor import Editor, OUT
from editor_map import load_rows, map_path
from editor_ui import FormBody

WORK = OUT / "editor"


def wait(app):
    end = time.monotonic() + 90
    while app.launching or (app.export_dialog and app.export_dialog.job):
        app.root.update()
        assert time.monotonic() < end
        time.sleep(0.03)
    app.root.update()


def fill_form(root, values):
    """在真正的模态窗口内检查禁用、输入和提交。即使断言失败也释放抓取。"""
    win = root.grab_current()
    try:
        body = next(child.body for child in win.winfo_children() if isinstance(child, FormBody))
        fields = [body.grid_slaves(row=i, column=1)[0] for i in range(1, len(values) + 1)]
        button = next(w for frame in win.winfo_children() for w in frame.winfo_children()
                      if isinstance(w, ttk.Button) and w["text"] != "取消")
        fields[0].delete(0, "end")
        assert button.instate(["disabled"])
        for field, value in zip(fields, values):
            field.delete(0, "end")
            field.insert(0, value)
        assert button.instate(["!disabled"])
        button.invoke()
    finally:
        if win.winfo_exists():
            win.destroy()


def verify(tmp):
    carts, examples = tmp / "carts", tmp / "examples"
    carts.mkdir()
    examples.mkdir()
    root = tk.Tk()
    errors = []
    root.report_callback_exception = lambda kind, err, tb: errors.append(str(err))
    with ExitStack() as cleanup, patch(
        "tkinter.messagebox.showerror",
        side_effect=lambda title, text, **kw: errors.append(text),
    ):
        app = Editor(root, database=tmp / "test.db")
        # 断言失败时也先释放 Windows 文件句柄，避免清理异常掩盖原始失败。
        cleanup.callback(app.library.db.close)
        root.update()
        root.after(0, fill_form, root, ["demomap"])
        with patch("tkinter.filedialog.askdirectory", return_value=str(carts)):
            app.create()
        wait(app)
        path = carts / "demomap"
        assert app.project == path and (path / ".git").is_dir(), errors
        file = path / "sample.png"
        Image.new("RGBA", (20, 30), (210, 100, 20, 240)).save(file)
        m = app.media
        app.tabs.select(m)
        root.update()
        m.open(file, file.read_bytes())
        m.values[0].set("10")
        m.values[1].set("10")
        m.step(1)
        assert m.count == 6 and m.index == 1 and m.photo
        m.play()
        # update() 可能同时执行多次到期回调。先验证首帧，再确定性推进一次。
        assert m.timer and m.index == 1 and m.position.get() == "2 / 6"
        assert m.timer in root.tk.call("after", "info")
        m.after_cancel(m.timer)
        m.tick()
        assert m.timer and m.index == 2 and m.position.get() == "3 / 6"
        timer = m.timer
        m.step(1)
        assert m.index == 3 and not m.timer and timer not in root.tk.call("after", "info")
        clip = path / "silence.wav"
        with wave.open(str(clip), "wb") as output:
            output.setparams((1, 2, 8000, 0, "NONE", ""))
            output.writeframes(bytes(8000))
        m.open(clip, clip.read_bytes())
        assert m.duration == 0.5
        # 两条路径都替换物理输出，检查计时器与播放请求。
        with patch("winsound.PlaySound") as sound, patch.dict(os.environ, PHOS_TEST_AUDIO="null"):
            m.play()
            assert m.timer
            m.stop()
            sound.assert_not_called()
        with patch("winsound.PlaySound") as sound, patch.dict(os.environ, PHOS_TEST_AUDIO="device"):
            m.play()
            assert m.timer and sound.called
            m.stop()
            assert not m.timer
        sample = path / "sample.map"
        sample.write_bytes(b"..\n##\n")
        assert app.editor is None and app.show_map(sample)
        editor = app.editor
        assert editor.rows == ["..", "##"] and app.map_active()
        root.geometry("960x540")
        root.after(0, fill_form, root, ["32", "12"])
        editor.new()
        root.update()
        assert len(editor.rows) == 12 and len(editor.rows[0]) == 32, errors
        assert editor.help.winfo_ismapped() and editor.canvas.winfo_height() > 80
        editor.reset()
        root.update()
        c = editor.canvas
        c.event_generate("<Button-1>", x=6, y=6)
        c.event_generate("<B1-Motion>", x=50, y=6)
        c.event_generate("<ButtonRelease-1>", x=50, y=6)
        assert editor.rows[0][:4] == "###.", errors
        editor.undo()
        assert editor.rows[0][:4] == "...."
        editor.redo()
        c.event_generate("<Button-3>", x=24, y=6)
        assert editor.rows[0][:4] == "#.#."
        level = path / "demo.map"
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(level)):
            assert editor.save(), errors
        editor.reset()
        editor.open(level)
        assert editor.rows[0][:4] == "#.#." and len(editor.rows) == 16
        assert load_rows(b"..\r\n##\r\n") == ["..", "##"]
        for bad in (b"", b"ab\nc", b"\0", b"a" * 513, b"ab\vcd", b"ab\rcd", b"ab\fcd"):
            try:
                load_rows(bad)
            except ValueError:
                continue
            raise AssertionError(f"invalid rows accepted: {bad[:10]!r}")
        try:
            map_path(path, tmp / "outside.map")
        except ValueError:
            pass
        else:
            raise AssertionError("map escaped project")
        oversized = b"." * (512 * 514 + 1)
        level.write_bytes(oversized)
        editor.open(level)
        assert "过大" in errors.pop() and editor.rows[0][:4] == "#.#."
        assert not editor.save() and level.read_bytes() == oversized
        assert "外部" in errors.pop()
        level.write_bytes(b"outside\n")
        assert not editor.save() and level.read_bytes() == b"outside\n"
        assert "外部" in errors.pop()
        editor.open(level)
        app.check()
        wait(app)
        assert "0 错误" in app.status.get(), (errors, app.status.get())
        view = app
        view.root.tk.call("tk", "scaling", 2.0)
        view.open_export()
        wait(view)
        app = view.export_dialog
        app.root.geometry("750x500")
        path = app.project
        app.icon.set(str(path / "sample.png"))
        app.title.set("Map Lab")
        assert app.mode.get() == "Release" and app.resolution.get() == "960 × 540"
        app.resolution.current(10)
        app.resolution.event_generate("<<ComboboxSelected>>")
        app.root.update()
        assert app.cell.get() == "14"
        app.icon.set(str(path / "sample.png"))
        app.target.set("zip")
        out = tmp / "map.zip"
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(out)):
            app.export()
        wait(view)
        assert out.exists() and not errors, errors
        with zipfile.ZipFile(out) as z:
            z.extractall(tmp / "unpacked")
        game = tmp / "unpacked/demomap"
        assert (game / "theme/icon/game.png").is_file()
        report = tmp / "report.json"
        subprocess.run(
            [
                game / "demomap.exe",
                "--headless",
                "--frames",
                "2",
                "--save-dir",
                tmp / "saves",
                "--report",
                report,
            ],
            check=True,
            timeout=20,
        )
        settings = json.loads(report.read_text(encoding="utf8"))
        assert settings["title"] == "Map Lab" and settings["cell"] == 14 and settings["build_mode"] == "release"
        app.target.set("mini")
        for label, target in app.MINI_FORMATS.items():
            app.mini_format.set(label)
            app.root.update()
            assert app.root.winfo_width() >= app.root.winfo_reqwidth(), app.root.winfo_reqwidth()
            dest = app.original / "build" / target / "demomap"
            with (patch("tkinter.filedialog.asksaveasfilename", return_value=str(dest)) as dialog,
                  patch("editor_export.export_mini", return_value=dest) as exporter):
                app.export()
                wait(view)
                assert dialog.call_args.kwargs["initialdir"] == dest.parent
                exporter.assert_called_once_with(path, str(dest), target=target, lang=app.lang.get(), cell=8, appid="",
                                                 runtime=app.snapshot_runtime)
        app.target.set("html")
        app.full_font.set(True)
        web = tmp / "map.html"
        with (
            patch("tkinter.filedialog.asksaveasfilename", return_value=str(web)),
            patch("editor_export.export_web", return_value=out) as exporter,
        ):
            app.export()
            wait(view)
            exporter.assert_called_once_with(
                path,
                str(web),
                False,
                title="Map Lab",
                lang="zh",
                full_font=True,
                cell=8,
                target="web",
                sizes={},
                store_url="",
                runtime=view.runtime,
            )
        link = "https://apps.apple.com/us/app/test/id123456789"
        app.store_url.set(link)
        for label, kind in app.WEB_FORMATS.items():
            app.web_format.set(label)
            app.root.update_idletasks()
            assert app.root.winfo_height() >= app.root.winfo_reqheight(), (kind, app.root.winfo_reqheight())
            ext = ".zip" if kind == "google" else ".html"
            with (
                patch(
                    "tkinter.filedialog.asksaveasfilename",
                    return_value=str(web.with_suffix(ext)),
                ) as dialog,
                patch("editor_export.export_web", return_value=out) as exporter,
            ):
                app.export()
                wait(view)
                assert dialog.call_args.kwargs["defaultextension"] == ext
                assert exporter.call_args.kwargs["target"] == kind
                assert exporter.call_args.kwargs["store_url"] == (link if kind == "applovin" else "")
        app.full_font.set(False)
        with patch("editor_export.font_tools", return_value=None):
            app.target.set("apk")
            assert app.full_font.get()
        with patch.object(app, "configure_signing") as configure:
            app.export()
            configure.assert_called_once()
        app.mode.set("Debug")
        app.cell.set("16")
        app.root.update()
        assert app.root.winfo_height() >= app.root.winfo_reqheight(), app.root.winfo_reqheight()
        apk = tmp / "map.apk"
        with (
            patch("tkinter.filedialog.asksaveasfilename", return_value=str(apk)),
            patch("editor_export.export_android", return_value=out) as exporter,
        ):
            app.export()
            wait(view)
            exporter.assert_called_once_with(
                path,
                str(apk),
                False,
                cell=16,
                mode="debug",
                title="Map Lab",
                lang="zh",
                full_font=True,
                icon=str(path / "sample.png"),
                runtime=view.runtime,
            )
        assert not errors, errors
        app.close()
        view.home()
        with patch("tkinter.messagebox.askyesno", return_value=True):
            view.remove(carts / "demomap", False)
        assert not view.paths and (carts / "demomap" / "main.lua").exists()
        view.register(carts / "demomap")
        assert view.project == carts / "demomap"
        view.close()
    print("Editor project / preview / paint / save / check / export OK")


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as scratch:
        verify(Path(scratch))
