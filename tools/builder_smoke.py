"""只读观察、并发替换、隔离快照与报告页。使用临时卡带，不修改项目源码。"""

import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import time
import subprocess
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk

from builder import Builder, BUILD, EXAMPLES, OUT
from builder_watch import Watch, catalog, files


def atomic_writer(path):
    data = path.read_bytes()
    for idx in range(150):
        swap = path.with_suffix(".tmp")
        swap.write_bytes(data + f"\n-- uncommitted {idx}\n".encode())
        os.replace(swap, path)


def observe(carts, examples, base, project):
    errors = []
    root = tk.Tk()
    root.report_callback_exception = lambda kind, err, tb: errors.append(str(err))
    view = Builder(root, (carts, examples), project, base, BUILD)

    def settle():
        end = time.monotonic()+20
        root.update()
        while view.busy:
            root.update()
            time.sleep(.01)
            assert time.monotonic() < end
        assert not errors, errors

    def scan():
        view.schedule(0)
        settle()

    try:
        scan()
        assert view.project == project and not view.events and view.recent
        path = project / "main.lua"
        # 模拟编辑器保存。反复替换时不能因为观察而失败。
        with ThreadPoolExecutor(1) as pool:
            writer = pool.submit(atomic_writer, path)
            while not writer.done():
                catalog((carts, examples))
            writer.result()
        scan()
        assert not view.events
        scan()
        assert len(view.events) == 1 and view.events[0][1].action == "修改"
        view.history.selection_set(0)
        view.inspect(None)
        settle()
        content = view.code.get("1.0","end")
        assert "function init()" in content and "uncommitted" not in content, view.status.get()
        assert view.code.tag_ranges("key")
        view.scope.set(True)
        assert view.history.rows and all(e.project == project for _, e in view.history.rows)
        view.scope.set(False)
        view.expand()
        root.update()
        assert view.large and not view.left.winfo_manager()
        view.expand()
        assert view.left.winfo_manager() and view.right.winfo_manager()
        assert "uncommitted 149" in path.read_text(encoding="utf8")
        before = files(project)
        view.capture()
        settle()
        assert view.image.size == (960,540), view.status.get()
        assert before == files(project)
        assert not (project / "saves").exists()
        data = {"warnings": [], "carts": [{"cart": "bankshot", "total": {"p95": 3, "max": 4}}]}
        report = base / "perf.json"
        report.write_text(json.dumps(data), encoding="utf8")
        view.report(report)
        assert len(view.table.get_children()) == 1
        stats = dict(p95=1,p99=2,max=3)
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
        view.toggle()
        path.rename(project / "stage.lua")
        scan()
        assert len(view.events) == 1
        view.toggle()
        scan()
        scan()
        assert {e.action for _, e in view.events} == {"新增", "修改", "删除"}
        assert not errors, errors
    finally:
        view.close()


def run():
    out = OUT / "builder"
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as folder:
        base = Path(folder)
        carts, examples = base / "package/carts", base / "package/devkit/examples"
        carts.mkdir(parents=True)
        project = examples / "bankshot"
        shutil.copytree(EXAMPLES / "bankshot", project)
        for args in [["init", "-q", "--template="], ["add", "package"],
                     ["-c", "user.name=Builder Test", "-c", "user.email=local@example.invalid",
                      "-c", "core.hooksPath=NUL", "commit", "--no-gpg-sign", "-qm", "test"]]:
            subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=base, check=True)
        watch = Watch()
        watch.poll(catalog((carts,examples)))
        (project / ".cache").mkdir()
        (project / ".cache/ignored.lua").write_text("ignore")
        assert not watch.poll(catalog((carts,examples)))
        assert not watch.poll(catalog((carts,examples)))
        observe(carts, examples, base, project)
        assert subprocess.check_output(["git","diff","--cached","--name-only"], cwd=base) == b""
    print("Builder metadata / stable changes / preview / pause / report OK")


if __name__ == "__main__":
    run()
