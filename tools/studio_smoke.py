"""真实 Tk 窗口操作、模板项目与字符地图往返。仅使用隔离目录。"""

import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from unittest.mock import patch
import zipfile

from PIL import Image

from studio import Studio, WORK
from studio_map import load_rows, map_path


def wait(app):
    end = time.monotonic() + 90
    while app.job:
        app.root.update()
        assert time.monotonic() < end
        time.sleep(.03)
    app.root.update()


def verify(tmp):
    carts, examples = tmp / "carts", tmp / "examples"
    carts.mkdir()
    examples.mkdir()
    root = tk.Tk()
    errors = []
    root.report_callback_exception = lambda kind, err, tb: errors.append(str(err))
    with patch("tkinter.messagebox.showerror", side_effect=lambda title, text: errors.append(text)):
        app = Studio(root, carts, examples)
        root.update()
        with patch("tkinter.simpledialog.askstring", return_value="demomap"):
            app.create()
        wait(app)
        path = carts / "demomap"
        assert app.project == path, errors
        Image.new("RGBA", (20, 30), (210, 100, 20, 240)).save(path / "sample.png")
        app.refresh()
        root.update()
        assert "20 × 30" in app.info.get() and app.photo
        editor = app.editor
        app.tabs.select(editor)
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
        for bad in (b"", b"ab\nc", b"\0", b"a"*513):
            try:
                load_rows(bad)
            except ValueError:
                continue
            raise AssertionError("invalid rows accepted")
        try:
            map_path(path, tmp / "outside.map")
        except ValueError:
            pass
        else:
            raise AssertionError("map escaped project")
        level.write_bytes(b"outside\n")
        assert not editor.save() and level.read_bytes() == b"outside\n"
        assert "外部" in errors.pop()
        editor.open(level)
        app.check()
        wait(app)
        assert "通过" in app.message.get(), errors
        app.tabs.select(2)
        app.title.set("Map Lab")
        app.cell.set("14")
        app.icon.set(str(path / "sample.png"))
        app.target.set("zip")
        out = tmp / "map.zip"
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(out)):
            app.export()
        wait(app)
        assert out.exists() and not errors, errors
        with zipfile.ZipFile(out) as z:
            z.extractall(tmp / "unpacked")
        game = tmp / "unpacked/demomap"
        assert (game / "theme/icon/game.png").is_file()
        report = tmp / "report.json"
        subprocess.run([game / "demomap.exe", "--headless", "--frames", "2",
                        "--save-dir", tmp / "saves", "--report", report], check=True, timeout=20)
        assert 'Map Lab' in report.read_text(encoding="utf8")
        app.target.set("html")
        app.full_font.set(True)
        web = tmp / "map.html"
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(web)), \
             patch("studio.export_web", return_value=out) as exporter:
            app.export()
            wait(app)
            exporter.assert_called_once_with(path, str(web), False, title="Map Lab", lang="zh", full_font=True,
                                             target="web", sizes={}, store_url="")
        link = "https://apps.apple.com/us/app/test/id123456789"
        app.store_url.set(link)
        for label, kind in app.WEB_FORMATS.items():
            app.web_format.set(label)
            ext = ".zip" if kind == "google" else ".html"
            with patch("tkinter.filedialog.asksaveasfilename", return_value=str(web.with_suffix(ext))) as dialog, \
                 patch("studio.export_web", return_value=out) as exporter:
                app.export()
                wait(app)
                assert dialog.call_args.kwargs["defaultextension"] == ext
                assert exporter.call_args.kwargs["target"] == kind
                assert exporter.call_args.kwargs["store_url"] == (link if kind == "applovin" else "")
        app.target.set("apk")
        apk = tmp / "map.apk"
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(apk)), \
             patch("studio.export_android", return_value=out) as exporter:
            app.export()
            wait(app)
            exporter.assert_called_once_with(path, str(apk), False, title="Map Lab", lang="zh",
                                             full_font=True, icon=str(path / "sample.png"))
        assert not errors, errors
        app.close()
    print("Studio project / preview / paint / save / check / export OK")


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as scratch:
        verify(Path(scratch))
