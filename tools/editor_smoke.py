"""只读观察、并发替换、隔离快照与报告页。使用临时卡带，不修改项目源码。"""

import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import time
import subprocess
from unittest.mock import patch
import zipfile
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk

from editor import Editor, BUILD, ROOT, OUT
from editor_colors import colors as palette
from editor_ui import FormBody
from editor_follow import Activity, Follow, HISTORY_LIMIT, TEXT_BUDGET, ScriptChange
from project_sdk import Project, player_token
from editor_watch import Watch, catalog, files, git, sdk_events

EXAMPLES = ROOT / "package/devkit/examples"


def check_theme(view):
    """打开同一控件的缓存下拉列表，检查实际弹出窗口和不同状态的颜色。"""
    root, picker = view.root, view.source_picker
    original, geometry = view.options, root.geometry()
    root.geometry("960x540")
    call = root.tk.call
    for mode in ("dark", "light", "dark"):
        view.apply_settings(dict(original, theme=mode))
        root.update()
        assert view.main.winfo_width() >= 740 and view.export_btn.winfo_ismapped()
        assert picker.winfo_height() == view.export_btn.winfo_height()
        assert ttk.Style(root).lookup("TCombobox", "background", ("active",)) == palette.HOVER
        call("ttk::combobox::Post", picker)
        try:
            root.update()
            popup = str(call("ttk::combobox::PopdownWindow", picker))
            assert call("winfo", "ismapped", popup)
            box = popup + ".f.l"
            # 跟随事件可在弹层持有焦点时改变当前页并重绘工具栏。
            call("focus", "-force", box)
            root.update()
            view.tabs.update_nav()
            view.export_btn.paint()
            assert str(call("focus")) == box
            for key, expected in (("background", palette.PANEL), ("foreground", palette.INK),
                                  ("selectbackground", palette.SELECT), ("selectforeground", palette.INK)):
                assert str(call(box, "cget", "-" + key)) == expected
            assert int(call(box, "cget", "-borderwidth")) >= 6
        finally:
            call("ttk::combobox::Unpost", picker)
            picker.focus_set()
            root.update()
    view.apply_settings(original)
    root.geometry(geometry)
    root.update()


def check_export_layout(dialog):
    """切换模式只更换内容。真实 Tk 字体下测量外框，不依赖固定像素宽度。"""
    window = dialog.root
    form = dialog.resolution.master
    targets = [("exe", None), ("zip", None), ("apk", "Debug"), ("apk", "Release")]
    targets += [("html", fmt) for fmt in dialog.WEB_FORMATS]
    targets += [("mini", fmt) for fmt in dialog.MINI_FORMATS]
    for size in ("750x580", "820x590", "750x480"):
        window.geometry(size)
        reference = None
        for target, mode in targets:
            dialog.target.set(target)
            if mode:
                {"apk": dialog.mode, "html": dialog.web_format, "mini": dialog.mini_format}[target].set(mode)
            window.update()
            res = dialog.resolution
            box = (res.winfo_rootx(), res.winfo_rooty(), res.winfo_width(), res.winfo_height(),
                   dialog.confirm.winfo_rooty())
            reference = reference or box
            assert box == reference, (size, target, mode, box, reference)
            for field in form.grid_slaves(column=1):
                if field.winfo_class() in ("TEntry", "TCombobox"):
                    assert (field.winfo_x(), field.winfo_width(), field.winfo_height()) == (
                        res.winfo_x(), res.winfo_width(), res.winfo_height()), (size, target, field)
            note = form.grid_slaves(row=4, column=2)[0]
            assert note.winfo_x() - res.winfo_x() - res.winfo_width() == 12
            assert note.winfo_width() >= note.winfo_reqwidth()
            assert dialog.confirm.winfo_ismapped()
    window.geometry("820x590")
    dialog.target.set("exe")
    dialog.cell.set("14")
    dialog.target.set("html")
    assert dialog.cell.get() == "8"
    dialog.target.set("exe")
    assert dialog.cell.get() == "14"
    dialog.cell.set("12")
    dialog.target.set("apk")
    dialog.configure_signing()
    signing = window.grab_current()
    assert signing is not window
    signing.geometry("550x310")
    signing.update()
    area = next(child for child in signing.winfo_children() if isinstance(child, FormBody))
    browse = area.body.grid_slaves(row=0, column=2)[0]
    assert area.scroll.winfo_ismapped()
    assert browse.winfo_rootx() + browse.winfo_width() < area.scroll.winfo_rootx()
    from export_android import validate_identity
    for good in (1, 2100000000):
        validate_identity("", good, "1.0")
    for bad in (0, 2100000001):
        try:
            validate_identity("", bad, "1.0")
        except ValueError:
            pass
        else:
            raise AssertionError("invalid Android version accepted")
    signing.event_generate("<Escape>")
    window.update()
    assert window.grab_current() == window


def atomic_writer(path):
    data = path.read_bytes()
    for idx in range(150):
        swap = path.with_suffix(".tmp")
        swap.write_bytes(data + f"\n-- uncommitted {idx}\n".encode())
        os.replace(swap, path)


def close_player(player):
    """只关闭本次启动的 GLFW 窗口。窗口可见时 Player 可能仍在初始化。"""
    import ctypes as ct
    from ctypes import wintypes as w

    user = ct.WinDLL("user32")
    posted = False

    @ct.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def match(raw, _):
        nonlocal posted
        hwnd = w.HWND(raw)
        owner = w.DWORD()
        user.GetWindowThreadProcessId(hwnd, ct.byref(owner))
        if owner.value == player.pid and user.IsWindowVisible(hwnd):
            kind = ct.create_unicode_buffer(64)
            user.GetClassNameW(hwnd, kind, len(kind))
            if kind.value == "GLFW30" and user.PostMessageW(hwnd, 0x0010, 0, 0):  # WM_CLOSE
                posted = True
                return False
        return True

    try:
        end = time.monotonic() + 10
        while player.poll() is None and time.monotonic() < end:
            user.EnumWindows(match, 0)
            try:
                player.wait(timeout=0.4 if posted else 0.05)
            except subprocess.TimeoutExpired:
                continue
        assert posted and player.returncode == 0, (player.pid, posted, player.returncode)
    finally:
        if player.poll() is None:
            player.terminate()
            player.wait(timeout=5)


def check_event_stream(project):
    """同一秒重复检查、残缺行和文件轮换都不能挡住下一次预览。"""
    project.mkdir()
    (project / "manifest.lua").touch()
    log = project / ".phosphor/events.jsonl"
    log.parent.mkdir()
    check = b'["now","SDK   check","ok",""]\n'
    preview = b'["now","SDK   preview","ok","20261230-123456-abcdefgh"]\n'
    log.write_bytes(check)
    follow = Follow(project)
    assert follow.scan() == []
    log.write_bytes(check + preview + check)
    assert [e.kind for e in follow.scan()] == ["preview"]
    second = preview.replace(b"abcdefgh", b"ijklmnop")
    log.write_bytes(check + preview + b'\xff\n' + second[:20])
    assert follow.scan() == []
    with log.open("ab") as stream:
        stream.write(second[20:])
    assert len(sdk_events(project)) == 3
    assert [e.target for e in follow.scan()] == ["20261230-123456-ijklmnop"]
    log.unlink()
    assert follow.scan() == []
    log.write_bytes(second)
    assert follow.scan() == []
    # 日志截短后恢复原尾部，已看过的预览不应抢走当前页面。
    log.write_bytes(preview)
    assert follow.scan() == []
    third = preview.replace(b"abcdefgh", b"qrstuvwx")
    log.write_bytes(preview + second + third)
    assert [e.target for e in follow.scan()] == ["20261230-123456-qrstuvwx"]


def check_project_isolation(base):
    projects = [base / "one", base / "two"]
    for path in projects:
        path.mkdir()
        (path / "manifest.lua").touch()
        (path / "main.lua").touch()
    first, second = map(Follow, projects)

    def scan():
        data = catalog(projects)
        return first.scan(data), second.scan(data)

    assert scan() == ([], [])
    (projects[0] / "main.lua").write_bytes(b"return 123")
    (projects[1] / "main.lua").write_bytes(b" " * (129 * 1024))
    assert scan() == ([], [])
    a, b = scan()
    assert len(a) == len(b) == 1
    assert "+return 123" in a[0].text and "缺少可比较" in b[0].text
    (projects[0] / "main.lua").write_bytes(b"")
    assert scan() == ([], [])
    a, b = scan()
    assert "-return 123" in a[0].text and not b


def check_follow(view, project, scan):
    sdk = Project(project)
    path = project / "main.lua"
    view.tabs.select(0)
    view.toggle_follow()
    scan()
    assert not view.trace.winfo_ismapped() and view.tabs.index("current") == 0
    with path.open("a", encoding="utf8") as script:
        script.write("\n-- follow this change\n")
    scan()
    assert view.tabs.index("current") == 0
    scan()
    assert view.tabs.index("current") == 1
    assert "+-- follow this change" in view.source_view.body.get("1.0", "end")
    assert view.source_view.body.tag_ranges("+") and view.source_view.body["state"] == "disabled"
    # 同一轮里有两份脚本和多次预览。SDK 结果优先，手动回看期间继续接收。
    new_file = project / "helper.lua"
    new_file.write_text("return 123", encoding="utf8")
    with path.open("a", encoding="utf8") as script:
        script.write("\n-- simultaneous edit\n")
    sdk.preview(4, ["a"])
    sdk.preview(5, ["right"])
    scan()
    scan()
    timeline = view.timeline
    assert len(timeline.rows) == 5 and "right" in view.origin.get()
    assert {e.path.name for _, e in timeline.rows[2:4]} == {"helper.lua", "main.lua"}
    assert "123" in next(e.text for _, e in timeline.rows[2:4] if e.path.name == "helper.lua")
    timeline.pick(4)
    saved = view.source_view.body.get("1.0", "end")
    assert timeline.pinned and "+-- follow this change" in saved
    new_file.unlink()
    scan()
    scan()
    assert "删除" in timeline.rows[0][1].text and timeline.unread == 1
    assert timeline.selected == 5 and view.source_view.body.get("1.0", "end") == saved
    sdk.preview(6, ["a"])
    scan()
    assert timeline.unread == 2 and view.tabs.index("current") == 1
    view.toggle_pin()
    assert not timeline.pinned and timeline.unread == 0 and view.tabs.index("current") == 0
    assert "6 帧" in view.origin.get()
    # 手动点导航后，不能被新事件强制切页。
    view.tabs.buttons[1][1].event_generate("<Button-1>", x=3, y=3)
    sdk.preview(7, ["right"])
    scan()
    assert timeline.pinned and view.tabs.index("current") == 1
    view.toggle_pin()
    assert "7 帧" in view.origin.get()
    before = files(project)
    with patch("editor.preview", side_effect=AssertionError("跟随不得启动游戏")):
        sdk.preview(12, ["right"])
        scan()
        assert view.tabs.index("current") == 0 and "right" in view.origin.get()
        assert view.image.size == (640, 360) and "SDK 历史截图" in view.origin.get()
        sdk.scenario([{"keys": ["a"], "capture": True}, {"frames": 3, "expect": {"mode": "wrong"}}])
        scan()
        assert view.tabs.select() == str(view.activity_page) and view.trace.rows.selection() == ("1",)
        assert len(view.trace.steps) == 2
        view.trace.close()
        sdk.scenario([{"keys": ["right"], "capture": True}, {"keys": ["a"], "capture": True}])
        scan()
        assert view.trace.rows.selection() == ("0",) and view.trace.timer
        deadline = time.monotonic() + 3
        while view.trace.timer and time.monotonic() < deadline:
            view.root.update()
            time.sleep(.01)
        assert view.trace.rows.selection() == ("1",) and view.trace.image
        view.trace.back.invoke()
        assert timeline.pinned and not view.trace.timer
        view.tabs.select(1)
        with (project / ".phosphor/events.jsonl").open("a", encoding="utf8") as log:
            log.write(json.dumps(["date", "SDK   preview", "invalid", "../outside"]) + "\n")
        scan()
        assert view.tabs.index("current") == 1
        view.toggle_pin()
        assert view.editor is None and all(view.tabs.tab(t, "text") != "地图" for t in view.tabs.tabs())
        view.tree.selection_set("level.map")
        scan()
        assert view.map_active()
        view.editor.rows[0] = "@" + view.editor.rows[0][1:]
        assert view.editor.rows != view.editor.saved
        sdk.preview(8)
        scan()
        assert timeline.pinned and view.map_active()
        view.toggle_pin()
        assert timeline.pinned and view.editor.rows[0].startswith("@")
        view.tree.selection_set("main.lua")
        scan()
        assert view.map_dirty() and not view.map_active() and view.draft.winfo_manager()
        with patch("tkinter.messagebox.askyesnocancel", return_value=None):
            view.home()
        assert view.project == project and view.map_dirty()
        view.draft.command()
        assert view.map_active() and view.editor.rows[0].startswith("@")
        with patch("tkinter.messagebox.askyesnocancel", side_effect=AssertionError):
            assert view.show_map(project / "level.map")
        assert view.map_dirty()
        view.editor.reset()
        view.toggle_pin()
        assert "8 帧" in view.origin.get()
        view.open_export()
        scan()
        assert view.export_dialog and timeline.pinned
        sdk.preview(9)
        scan()
        view.toggle_pin()
        assert timeline.pinned and "8 帧" in view.origin.get()
        view.export_dialog.close()
        view.toggle_pin()
        assert "9 帧" in view.origin.get()
    player = sdk.play()
    try:
        token = player_token(player.pid)
        end = time.monotonic() + 15
        while time.monotonic() < end and not view.mirror.find(token):
            view.root.update()
            time.sleep(.05)
        scan()
        assert token and view.player_target == token and view.tabs.index("current") == 0
        assert view.mirror.thumb and str(player.pid) in view.origin.get(), view.origin.get()
        assert not view.mirror.find(token + "0")
        assert [pid for _, _, pid in view.mirror.find(token)] == [player.pid]
        view.toggle_follow()
        assert not view.mirror.thumb and not view.player_target and player.poll() is None
    finally:
        close_player(player)
    assert not player_token(player.pid), "启动器仍持有句柄，已退出的 Player 不应继续参与匹配"
    view.toggle_follow()
    scan()
    with patch("editor_mirror.player_token", return_value=token + "0"), \
         patch("editor.player_token", return_value=token + "0"):
        view.follow_event(Activity("play", "", "", token))
        view.root.update()
        assert not view.mirror.thumb and not view.player_target
        assert "已结束" in view.origin.get() and "只读旁观" not in view.status.get()
    view.toggle_follow()
    assert files(project) == before
    view.tabs.select(1)
    sdk.preview()
    scan()
    assert view.tabs.index("current") == 1
    view.toggle_follow()
    scan()
    assert not timeline.rows
    timeline.push([ScriptChange(path, "x", 1)] * (HISTORY_LIMIT + 5))
    assert len(timeline.rows) == HISTORY_LIMIT
    timeline.push([ScriptChange(path, "界" * 32000, 1)] * HISTORY_LIMIT)
    assert sum(len(e.text.encode("utf8")) for _, e in timeline.rows) <= TEXT_BUDGET
    view.home()
    assert view.follow is None and not timeline.rows and not timeline.panel.winfo_manager()
    view.listing.selection_set(str(project))
    view.open_selected(follow=True)
    scan()
    assert view.follow and view.project == project and not timeline.rows
    source = view.source_view
    change = "main.lua    /    修改\n\n@@ -1 +1 @@\n-return 0\n+return 1\n@@ -90 +90 @@\n+-- 备注"
    view.follow_event(ScriptChange(Path("main.lua"), change, 1))
    view.root.update_idletasks()
    assert source.gutter.find_all() and source.numbers[4].startswith("    1")
    assert source.numbers[5].endswith("    1") and source.numbers[7].endswith("   90")
    assert source.hunks == ["3.0", "6.0"] and source.bar.winfo_manager()
    assert source.added["text"] == "+2" and source.removed["text"] == "−1"
    assert source.index == 0 and not timeline.pinned
    source.next_btn.command()
    assert source.index == 1 and timeline.pinned
    assert "90 行" in source.count["text"] and "current" in source.body.tag_names("6.0")
    assert "current" not in source.body.tag_names("3.0")
    source.next_btn.command()
    assert source.index == 0
    source.prev_btn.command()
    assert source.index == 1
    source.show("main.lua    /    工作区文件\n\nreturn 42")
    view.root.update_idletasks()
    assert not source.numbers and len(source.gutter.find_all()) == 1
    assert not source.hunks and not source.bar.winfo_manager() and not source.body.tag_ranges("+")
    source.show("main.lua    /    工作区文件\n\n" + "\n".join(["-- 行"] * 10000))
    source.body.yview_moveto(1)
    view.root.update_idletasks()
    numbers = [source.gutter.itemcget(i, "text") for i in source.gutter.find_all()]
    assert len(numbers) < 100 and numbers[-1] == "10000", numbers
    source.show("检查结果\n\n无错误")
    assert not source.gutter.winfo_manager()
    view.home()


def check_tree(view):
    # 不依赖耗时阈值。内容变更不重建节点，Git 标记变更只更新对应行。
    tree, activity = view.tree, view.activity
    files = {Path(f"levels/{i}.lua"): (1, 7) for i in range(300)}
    focus = Path("levels/7.lua")
    tree.reset()
    activity.reset()
    changes = dict.fromkeys(files, "??")
    tree.sync(files, changes)
    activity.sync(changes, [], [])
    tree.selection_set(focus.as_posix())
    tree.item("levels", open=False)
    selected = activity.git_rows[focus.as_posix()][0]
    activity.selection_set(selected)
    files[focus] = (2, 8)
    changes[focus] = "M"
    with patch.object(tree, "item", wraps=tree.item) as touched:
        tree.sync(files, changes)
        assert touched.call_count == 1
    activity.sync(changes, [], [])
    assert activity.selection() == (selected,) and activity.item(selected, "values")[1] == "M"
    assert tree.selection() == ("levels/7.lua",) and not tree.item("levels", "open")
    tree.sync({Path("levels/new.lua"): (2, 7)}, {focus: "D"})
    assert tree.exists("levels/new.lua") and tree.item("levels/7.lua", "values")[0] == "D"
    tree.sync({Path("levels/New.lua"): (3, 8)}, {})
    assert tree.exists("levels/New.lua") and not tree.exists("levels/new.lua")
    assert tree.item("levels/New.lua", "image") != tree.item("levels", "image")
    tree.sync({Path("levels"): (4, 8)}, {})
    assert not tree.get_children("levels") and tree.item("levels", "image") == (str(tree.icons["file"]),)
    tree.sync({Path("levels/game.map"): (5, 8)}, {})
    assert tree.item("levels", "image") == (str(tree.icons["folder"]),)
    tree.sync({}, {})
    assert not tree.get_children()
    activity.sync({}, [], [])
    assert not activity.git_rows and len(activity.get_children()) == 1
    activity.reset()
    view.update_detail()


def observe(carts, examples, base, project):
    errors = []
    root = tk.Tk()
    root.report_callback_exception = lambda kind, err, tb: errors.append(str(err))
    view = Editor(root, project, base / "library.db", BUILD)

    def settle():
        end = time.monotonic() + 20
        root.update()
        while view.busy or view.launching or (view.export_dialog and view.export_dialog.job):
            root.update()
            time.sleep(0.01)
            assert time.monotonic() < end
        assert not errors, errors

    def scan():
        # 之前的定时任务可能在文件落盘前读完，先等它交回结果，再请求新快照。
        if view.busy:
            settle()
        view.schedule(0)
        settle()

    try:
        scan()
        assert view.project == project and not view.events and view.tree.exists("main.lua")
        check_tree(view)
        check_theme(view)
        path = project / "main.lua"
        # 模拟编辑器保存。反复替换时不能因为观察而失败。
        with ThreadPoolExecutor(1) as pool:
            writer = pool.submit(atomic_writer, path)
            while not writer.done():
                catalog([project])
            writer.result()
        scan()
        assert not view.events
        scan()
        assert len(view.events) == 1 and view.events[0][1].action == "修改"
        view.tabs.select(3)
        root.update()
        sizes = sorted((stamp[1] for stamp in view.entries().values()), reverse=True)
        assert view.assets.total == sum(view.assets.sizes) == sum(sizes)
        ids = view.assets.rows.get_children()
        assert len(ids) == len(sizes) and view.assets.graph.find_all()
        assert view.assets.rows.item(ids[0], "values")[0] == "main.lua"
        view.home()
        root.update()
        assert view.right.winfo_ismapped() and view.listing.exists(str(project))

        view.query.set("no-such-project-xyz")
        assert not view.listing.selection() and not view.home_actions.winfo_manager()
        view.open_selected()
        assert view.project is None
        view.query.set(str(project).upper())
        assert view.listing.selection() == (str(project),)
        view.query.set("")
        root.update()

        def click(widget, x, y, stamp):
            widget.event_generate("<ButtonPress-1>", x=x, y=y, time=stamp)
            widget.event_generate("<ButtonRelease-1>", x=x, y=y, time=stamp + 10)
            root.update()

        x, y, _, height = view.listing.bbox(str(project), "name")
        click(view.listing, x + 12, y + height // 2, 1000)
        assert view.project is None and view.listing.selection() == (str(project),)
        view.refresh_home()
        click(view.listing, x + 12, y + height // 2, 1120)
        assert view.project == project
        view.home()
        root.update()
        assert view.status.get() == "自动观察只读"
        click(view.history, 24, 24, 2000)
        assert view.project is None and view.history.curselection() == (0,)
        click(view.history, 24, 24, 2130)
        settle()
        assert view.project == project
        assert "M" in view.tree.item("main.lua", "values")[0]
        content = view.code_view.body.get("1.0", "end")
        assert "function init()" in content and "uncommitted" in content, view.status.get()
        assert view.code_view.body.tag_ranges("key")
        assert not view.right.winfo_ismapped()
        view.source.set("Git 已提交")
        view.expand()
        root.update()
        assert view.large and not view.left.winfo_manager()
        view.expand()
        assert view.left.winfo_manager() and not view.right.winfo_ismapped()
        assert "uncommitted 149" in path.read_text(encoding="utf8")
        before = files(project)
        view.capture()
        settle()
        assert view.image.size == (960, 540), view.status.get()
        assert before == files(project)
        assert not (project / "saves").exists()
        view.export_btn.event_generate("<ButtonRelease-1>", x=20, y=12)
        settle()
        dialog = view.export_dialog
        assert dialog and dialog.project.name == project.name
        check_export_layout(dialog)
        staged = dialog.project
        assert "uncommitted" not in (staged / "main.lua").read_text(encoding="utf8")
        dialog.target.set("zip")
        result = base / "demo.zip"
        with (
            patch("tkinter.filedialog.asksaveasfilename", return_value=str(result)),
            patch("tkinter.messagebox.showerror", side_effect=lambda *a, **k: errors.append(a)),
        ):
            dialog.export()
            settle()
        assert result.is_file(), dialog.message.get()
        assert dialog.destination == result and not dialog.reveal.instate(["disabled"])
        assert "ZIP" in dialog.message.get()
        with zipfile.ZipFile(result) as archive:
            assert "bankshot/game.phos" in archive.namelist()
        dialog.close()
        assert not staged.exists()
        view.play_btn.event_generate("<ButtonRelease-1>", x=20, y=12)
        settle()
        assert view.trial is not None
        player = view.trial
        close_player(player)
        while view.trial:
            root.update()
            time.sleep(0.01)
        assert not Path(player.args[0]).exists() and before == files(project)
        view.source.set("当前工作区")
        view.open_export()
        settle()
        dialog = view.export_dialog
        assert "uncommitted" in (dialog.project / "main.lua").read_text(encoding="utf8")
        dialog.close()
        data = {"warnings": [], "carts": [{"cart": "bankshot", "total": {"p95": 3, "max": 4}}]}
        report = base / "perf.json"
        report.write_text(json.dumps(data), encoding="utf8")
        view.report(report)
        assert len(view.table.get_children()) == 1
        stats = dict(p95=1, p99=2, max=3)
        window = dict(step=stats, submit=stats, swap=stats, frame=stats, samples=180)
        report.write_text(json.dumps(dict(window_ms=window, title="Window")), encoding="utf8")
        view.report(report)
        assert len(view.table.get_children()) == 4
        view.tabs.select(2)
        root.update()
        assert view.graph.find_all()
        stats["p95"] = "bad"
        report.write_text(json.dumps(dict(window_ms=window, title="Window")), encoding="utf8")
        view.report(report)
        assert "无法读取报告" in view.status.get()
        frame = Project(project).preview(30, ["right", "a"])
        with (project / ".phosphor/events.jsonl").open("a", encoding="utf8") as log:
            log.write(json.dumps(["date", "SDK   preview", "bad", "../outside"]) + "\n")
        scan()
        assert len(view.activity.artifacts) == 1
        row = next(iter(view.activity.artifacts))
        with patch("editor.preview", side_effect=AssertionError("历史预览不应重新运行游戏")):
            view.show_artifact(row)
            assert view.image.size == (640, 360) and "right → a" in view.origin.get()
            Path(frame["screenshot"]).unlink()
            view.show_artifact(row)
            assert "已清理" in view.status.get()
        golden = project / "dev/golden"
        golden.mkdir(parents=True)
        from PIL import Image

        Image.new("RGB", (640, 360), "magenta").save(golden / "expected.png")
        report = Project(project).scenario(
            [
                {"keys": ["right"], "expect": {"mode": "wrong"}, "baseline": "expected"},
                {"frames": 2, "capture": False},
            ]
        )
        assert not report["ok"]
        scan()
        view.tabs.select(view.activity_page)
        view.show_artifact(next(iter(view.activity.artifacts)))
        root.update()
        assert view.trace.rows.selection() == ("0",) and view.trace.image.size == (640, 360)
        assert "期望" in view.trace.text.get("1.0", "end")
        for idx, color in ((1, (255, 0, 255)), (2, (255, 92, 67))):
            view.trace.layer.current(idx)
            view.trace.layer.event_generate("<<ComboboxSelected>>")
            root.update()
            assert view.trace.image.getpixel((0, 0)) == color
        view.trace.rows.selection_set("1")
        root.update()
        assert view.trace.image is None and "未请求" in view.trace.message
        view.trace.close()
        (golden / "expected.png").unlink()
        assert not view.trace.winfo_ismapped()
        view.toggle()
        path.rename(project / "stage.lua")
        scan()
        assert len(view.events) == 1
        view.toggle()
        scan()
        scan()
        assert {e.action for _, e in view.events} == {"新增", "修改", "删除"}
        (project / "stage.lua").rename(path)
        check_follow(view, project, scan)
        assert not errors, errors
    finally:
        view.close()


def check_git_batch(project, carts):
    """同一个工作树中的前缀相近目录、空格与中文路径不会串入彼此的变更。"""
    with TemporaryDirectory(dir=carts) as tmp:
        projects = [project]
        for name in ("demo", "demo2", "本地 项目"):
            path = Path(tmp) / name
            path.mkdir()
            (path / "manifest.lua").touch()
            (path / (name + ".lua")).touch()
            projects.append(path)
        cache = {}
        with patch("editor_watch.git", wraps=git) as call:
            _, states, _ = catalog(projects, cache)
            assert call.call_count == 1 and states[project] == ("Git   干净", {})
            for path in projects[1:]:
                assert states[path][1] == {Path("manifest.lua"): "??", Path(path.name + ".lua"): "??"}
            assert catalog(projects, cache)[1] == states and call.call_count == 1
            (projects[1] / "other.lua").touch()
            updated = catalog(projects, cache)[1]
            assert call.call_count == 2 and Path("other.lua") in updated[projects[1]][1]
            assert updated[projects[2]] == states[projects[2]]
            # 嵌套仓库必须单独查询，删除项目后也不再保留缓存。
            subprocess.run(["git", "init", "-q", "--template="], cwd=projects[2], check=True)
            cache.clear()
            assert catalog(projects[1:], cache)[1][projects[2]] == states[projects[2]]
            assert call.call_count == 4 and project not in cache
        (Path(tmp) / ".gitignore").write_text("/demo/\n", encoding="utf8")
        assert catalog([projects[1]])[1][projects[1]] == ("Git   已忽略", {})


def run():
    out = OUT / "editor"
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as folder:
        base = Path(folder)
        check_event_stream(base / "event-stream")
        check_project_isolation(base)
        carts, examples = base / "package/carts", base / "package/devkit/examples"
        carts.mkdir(parents=True)
        project = examples / "bankshot"
        shutil.copytree(EXAMPLES / "bankshot", project)
        for args in [
            ["init", "-q", "--template="],
            ["add", "package"],
            [
                "-c",
                "user.name=Editor Test",
                "-c",
                "user.email=local@example.invalid",
                "-c",
                "core.hooksPath=NUL",
                "commit",
                "--no-gpg-sign",
                "-qm",
                "test",
            ],
        ]:
            subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=base, check=True)
        check_git_batch(project, carts)
        watch = Watch()
        watch.poll(catalog([project])[0])
        (project / ".cache").mkdir()
        (project / ".cache/ignored.lua").write_text("ignore")
        assert not watch.poll(catalog([project])[0])
        assert not watch.poll(catalog([project])[0])
        observe(carts, examples, base, project)
        assert subprocess.check_output(["git", "diff", "--cached", "--name-only"], cwd=base) == b""
    print("Editor metadata / stable changes / preview / play / export / editor / pause / report OK")


if __name__ == "__main__":
    run()
