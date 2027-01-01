#!/usr/bin/env python3
"""PHOSPHOR 门禁一键跑：把 tools/ 下的门禁按集合跑一遍并汇总。

为什么单有一个入口：门禁散在多个脚本里，各跑一遍容易漏、也难一眼看全。这里只管
**调度与汇总**，测试逻辑仍在各自脚本里（一个脚本一个契约，单一职责）。

默认只跑**无头**门禁（任何机器都能跑）；开窗门禁（`gl_smoke` / `window_smoke`）
用 `--background` 在 Windows 隔离桌面验证或 `--gui` 显式开窗。任一失败 → 非 0 退出码，可直接当 CI 门禁。

`unit` 项要求构建目录里真有 `phosphor-tests`：构建没开 `PHOSPHOR_BUILD_TESTS` 就**判失败**，
不按"跳过即通过"处理——那会把真的测试红伪装成绿。

用法（工作目录必须是含 phosphor-shell.exe 的构建目录）::

    cd build
    python ../tools/run_checks.py            # 无头门禁
    python ../tools/run_checks.py --quick   # 快速检查核心功能
    python ../tools/run_checks.py --background  # 加测隔离桌面的图形窗口
    python ../tools/run_checks.py --list     # 只列出门禁
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent

EXE_CANDIDATES = ("phosphor-shell.exe", "phosphor-shell")
UNIT_CANDIDATES = ("phosphor-tests.exe", "phosphor-tests")


def find_binary(candidates: tuple[str, ...]) -> Path | None:
    return next((Path(name) for name in candidates if Path(name).is_file()), None)


def script(name, *args):
    return [sys.executable, str(HERE / name), *args]


#: 无头门禁：(key, 说明, 跑法)
HEADLESS_GATES = [
    ("includes", "依赖铁律：include 方向（对照 docs/engine/architecture.md 第一节）", script("check_includes.py")),
    ("docs", "文档链接、Lua 参数注解、API 世代与模块依赖表", script("check_docs.py")),
    ("api", "Lua 函数名、子表及已声明表字段（--check-api）", None),
    ("unit", "纯逻辑单元测试（C++；颜色/文本/配置/色板/主题；无 GL）", script("unit_smoke.py")),
    ("control", "控制通道契约（握手/单步/读屏/注入/热重载/退出）", script("control_test.py")),
    ("shell_demo", "隔离设置、主题切换、插卡和关机", script("agent_shell_demo.py")),
    ("player", "独立游戏导出、异目录启动和存档", script("player_smoke.py")),
    ("host_parity", "Shell 与 Player 的场景、输入、随机数、逻辑步和存档重载", script("host_parity_smoke.py")),
    ("engine_stress", "固定负载下重复核对引擎状态和画面", script("engine_stress.py")),
    ("package", "发行包内容过滤、校验与替换", script("package_smoke.py")),
    ("project", "独立项目、Git 与无机壳预览", script("project_smoke.py")),
    ("api16", "API 16 场景资源与游戏运行时", script("v16_smoke.py")),
    ("engine", "独立引擎、精灵变换、像素文字、共享图像与整数存档", script("engine_smoke.py")),
    ("graphics", "像素画布、图层、PNG、网格与投影", script("graphics_smoke.py")),
    ("world", "图集、动画、灯光、粒子与中继站完整流程", script("world_smoke.py")),
    ("draw", "叠加/半格契约（CPU 像素；需要 Pillow）", script("draw_smoke.py")),
    ("layer", "图层合成契约（含不建层的零开销）", script("layer_smoke.py")),
    ("ui", "声明式界面契约（组件/焦点/事件/主题；卡带样板）", script("ui_smoke.py")),
    ("scene", "场景栈契约（压栈/冻结世界/音频暂停/出栈恢复）", script("scene_smoke.py")),
    ("theme", "主题、启动动画与卡带配色隔离", script("theme_smoke.py")),
    ("strategy", "生命实验复原、象棋双视角和提示", script("strategy_smoke.py")),
    ("arcade", "五张街机卡带的输入与重开", script("arcade_smoke.py")),
    ("tidepost", "潮汐邮差：全海图领航、撤销与跳关存档", script("tidepost_smoke.py")),
    ("ashbound", "海岛铁匠：战斗、锻造、覆盖与清档", script("ashbound_smoke.py")),
    ("bumble", "蜂球：鼠标、清台、存档与独立卡带", script("bumble_smoke.py")),
    ("leviathan", "终末灾兽：鼠标、进化、通关与纪录", script("leviathan_smoke.py")),
    ("flagship", "五张重点卡带的救援结局、战术和续玩", script("flagship_smoke.py")),
    ("template", "新建卡带、试玩、暂停、重开与打包",
     script("cart_verify.py", "--template")),
    ("toolkit", "卡带工具层（排行榜/共享词表/数值格式化）", script("toolkit_smoke.py")),
    ("lint", "卡带静态检查（manifest/入口/隐式全局/可玩区/阻塞调用）", script("cart_lint.py")),
    ("packs", "内容包清单校验（--check-packs：出厂 0 error + 坏包退出 2）", script("check_packs_smoke.py")),
    ("portable", "绿色免安装：从外部目录启动仍能找到内容根", script("portable_smoke.py")),
    ("cart", "出厂卡带：跑得完 / 不报错 / 同种子可复现", script("cart_smoke.py")),
    ("net", "局域网联机契约（两进程 + 发现）", script("net_smoke.py")),
]
#: 开窗门禁：被测的就是窗口/GL 那条路，需要图形环境
GUI_GATES = [
    ("editor", "项目总览、并发替换与隔离预览", script("editor_smoke.py")),
    ("editor_code", "工作区编辑、主题、键位、Lua 补全和保存冲突", script("editor_code_smoke.py")),
    ("editor_map", "项目地图编辑与可视化导出", script("editor_map_smoke.py")),
    ("player_gl", "独立游戏窗口与离屏画面一致",
     script("player_smoke.py", "--gl")),
    ("engine_gl", "窗口字形缓存、音效句柄与像素文字",
     script("engine_smoke.py", "--gl")),
    ("graphics_gl", "窗口像素画布合成", script("graphics_smoke.py", "--gl")),
    ("gl", "GL 渲染路像素契约（需要图形环境与 Pillow）", script("gl_smoke.py")),
    ("window", "窗口路径：菜单/按键/单步/实时浸泡/干净退出", script("window_smoke.py")),
]


# 日常改动先查接口、引擎、双宿主和图形。完整检查仍包含全部卡带与主题。
QUICK = {"includes", "docs", "api", "unit", "control", "host_parity", "engine_stress",
         "api16", "engine", "graphics", "scene"}


def run_gate(gate, logs, desktop=None):
    key, what, command = gate
    path = logs / f"{key}.log"
    env = dict(os.environ, PYTHONUTF8="1", PHOS_TEST_GATE=key)
    env.pop("PYTHONOPTIMIZE", None)  # 子脚本以 assert 验证契约。
    started = time.perf_counter()
    with path.open("wb") as log:
        try:
            if command is None:
                exe = find_binary(EXE_CANDIDATES)
                if not exe:
                    raise FileNotFoundError("找不到 phosphor-shell，请在构建目录运行")
                command = [str(exe.resolve()), "--check-api"]
            if desktop:
                code = desktop.run(command, log, env)
            else:
                code = subprocess.run(command, env=env, stdin=subprocess.DEVNULL,
                                      stdout=log, stderr=subprocess.STDOUT,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
            if key == "unit" and find_binary(UNIT_CANDIDATES) is None:
                raise FileNotFoundError("缺少 phosphor-tests，请启用 PHOSPHOR_BUILD_TESTS 并重新构建")
        except Exception as error:
            log.write(f"\n{type(error).__name__}: {error}\n".encode())
            code = 1
    return dict(key=key, what=what, exit=code, seconds=round(time.perf_counter() - started, 2),
                log=path.as_posix(), started=started, finished=time.perf_counter())


def run_headless(queue, jobs, logs, record):
    # 共享同一个线程池。卡带和主题按索引分片，每片有独立的目录、进程和日志。
    groups = {}
    pending = {}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for key, what, command in queue:
            count = min(jobs, {"cart": 4, "theme": 3}.get(key, 1))
            groups[key] = []
            for index in range(count):
                gate = (key, what, command)
                if count > 1:
                    gate = (f"{key}_{index}", what, [*command, "--shard", str(index), str(count)])
                pending[pool.submit(run_gate, gate, logs)] = (key, count)
        for task in as_completed(pending):
            key, count = pending[task]
            row = task.result()
            if count == 1:
                record(row)
                continue
            parts = groups[key]
            parts.append(row)
            if len(parts) == count:
                parts.sort(key=lambda part: (bool(part["exit"]), part["key"]))
                path = logs / f"{key}.log"
                with path.open("wb") as output:
                    for part in parts:
                        output.write(Path(part["log"]).read_bytes() + b"\n")
                record(dict(row, key=key, log=path.as_posix(), parts=parts,
                            started=min(p["started"] for p in parts), finished=max(p["finished"] for p in parts),
                            exit=next((item["exit"] for item in parts if item["exit"]), 0),
                            seconds=round(max(p["finished"] for p in parts) - min(p["started"] for p in parts), 2)))


def main() -> int:
    parser = argparse.ArgumentParser(description="PHOSPHOR 验证，默认完整无头检查")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--gui", action="store_true", help="包含可见窗口检查")
    mode.add_argument("--background", action="store_true", help="包含隔离桌面上的窗口检查（Windows、pywin32）")
    mode.add_argument("--quick", action="store_true", help="仅跑常用无头检查，不代替完整回归")
    parser.add_argument("--only", nargs="+", metavar="KEY", help="只跑指定项，窗口项需显式选择窗口模式")
    parser.add_argument("--jobs", type=int, default=min(6, max(1, (os.cpu_count() or 2) // 2)),
                        help="无头并行上限，默认最多 6，设 1 串行排查")
    parser.add_argument("--verbose", action="store_true", help="同时输出各项的完整日志")
    parser.add_argument("--list", action="store_true", help="只列出本次检查，不运行")
    parser.add_argument("--json", type=Path, metavar="PATH", help="写出各项耗时、日志和退出码")
    args = parser.parse_args()
    if not 1 <= args.jobs <= 16:
        parser.error("--jobs 取值 1..16")
    if args.quick and args.only:
        parser.error("--quick 和 --only 请选择一种")
    keys = {key for key, _, _ in HEADLESS_GATES + GUI_GATES}
    selected = QUICK if args.quick else set(args.only or keys)
    if selected - keys:
        parser.error("未知检查项 " + ", ".join(sorted(selected - keys)))
    cpu = [g for g in HEADLESS_GATES if g[0] in selected]
    gui = [g for g in GUI_GATES if g[0] in selected]
    if not (args.gui or args.background):
        if args.only and gui:
            parser.error("窗口检查请加 --background 或 --gui")
        gui = []
    if args.list:
        for key, what, _ in cpu + gui:
            print(f"  {key:14} {what}")
        return 0

    desktop = None
    if args.background:
        os.environ["PHOS_TEST_AUDIO"] = "null"
    if args.background and gui:
        try:
            import check_desktop as desktop
        except ImportError:
            parser.error("隔离桌面需要 Windows 和 pywin32，未启动任何窗口")
    mode_name = "background" if args.background else "gui" if gui else "headless"
    logs = args.json.with_suffix(".logs") if args.json else Path("tests-out/logs/checks")
    if logs == args.json:
        parser.error("--json 的输出文件名不能与日志目录相同")
    logs.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    print(f"PHOSPHOR  {mode_name}  {len(cpu) + len(gui)} 项  无头并行上限 {args.jobs}  {logs}", flush=True)
    results = {}

    def record(row):
        key = row["key"]
        results[key] = row
        failed = row["exit"] != 0
        if args.verbose or failed:
            text = Path(row["log"]).read_text(encoding="utf8", errors="replace")
            print(text if args.verbose else "\n".join(text.splitlines()[-18:]))
        status = f"FAIL {row['exit']}  {row['log']}" if failed else "ok"
        print(f"  {key:15} {row['seconds']:7.2f}s  {status}", flush=True)

    # 先派耗时长的任务。单线程保留原顺序，窗口阶段使用独立目录与桌面。
    isolated = [g for g in cpu if g[0] == "flagship" and args.jobs > 1]
    queue = [g for g in cpu if g not in isolated]
    if args.jobs > 1:
        priority = ("cart", "theme", "leviathan", "player", "net", "project")
        queue.sort(key=lambda g: priority.index(g[0]) if g[0] in priority else len(priority))
    run_headless(queue, args.jobs, logs, record)
    # 多模块冷启动共享入口墙钟预算，避免和其他门禁争用磁盘。
    for gate in isolated:
        record(run_gate(gate, logs))
    # 不与无头阶段争抢磁盘。隔离桌面各有焦点，可见窗口与单线程排查保持串行。
    if desktop and args.jobs > 1:
        priority = ("editor", "player_gl", "editor_map", "window", "editor_code", "engine_gl", "gl")
        gui_queue = sorted(gui, key=lambda g: priority.index(g[0]) if g[0] in priority else len(priority))
    else:
        gui_queue = gui
    with ThreadPoolExecutor(max_workers=min(3, args.jobs) if desktop else 1) as pool:
        for task in as_completed([pool.submit(run_gate, gate, logs, desktop) for gate in gui_queue]):
            record(task.result())

    rows = [results[key] for key, _, _ in cpu + gui]
    failures = [row["key"] for row in rows if row["exit"]]
    elapsed = round(time.perf_counter() - started, 2)
    if args.json:
        data = dict(ok=not failures, gates=rows, failures=failures, total=len(rows),
                    seconds=elapsed, mode=mode_name, jobs=args.jobs)
        args.json.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf8")
    print(f"通过 {len(rows) - len(failures)}/{len(rows)}，耗时 {elapsed:.2f}s")
    if failures:
        print("失败项可重跑  --only " + " ".join(failures) + (" --" + mode_name if gui else ""))
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
