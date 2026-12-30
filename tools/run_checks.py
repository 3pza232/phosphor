#!/usr/bin/env python3
"""PHOSPHOR 门禁一键跑：把 tools/ 下的门禁按集合跑一遍并汇总。

为什么单有一个入口：门禁散在多个脚本里，各跑一遍容易漏、也难一眼看全。这里只管
**调度与汇总**，测试逻辑仍在各自脚本里（一个脚本一个契约，单一职责）。

默认只跑**无头**门禁（任何机器都能跑）；开窗门禁（`gl_smoke` / `window_smoke`）
用 `--gui` 加进来（需要图形环境）。任一失败 → 非 0 退出码，可直接当 CI 门禁。

`unit` 项要求构建目录里真有 `phosphor-tests`：构建没开 `PHOSPHOR_BUILD_TESTS` 就**判失败**，
不按"跳过即通过"处理——那会把真的测试红伪装成绿。

用法（工作目录必须是含 phosphor-shell.exe 的构建目录）::

    cd build
    python ../tools/run_checks.py            # 无头门禁
    python ../tools/run_checks.py --gui      # 再加上开窗门禁
    python ../tools/run_checks.py --list     # 只列出门禁
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from functools import partial
from pathlib import Path

HERE = Path(__file__).resolve().parent

EXE_CANDIDATES = ("phosphor-shell.exe", "phosphor-shell")
UNIT_CANDIDATES = ("phosphor-tests.exe", "phosphor-tests")


def find_binary(candidates: tuple[str, ...]) -> Path | None:
    return next((Path(name) for name in candidates if Path(name).is_file()), None)


def run_command(command: list[str], label: str) -> int:
    start = time.time()
    proc = subprocess.run(command, check=False)
    elapsed = time.time() - start
    status = "ok  " if proc.returncode == 0 else "FAIL"
    print(f"  [{status}] {label}  ({elapsed:.1f}s, exit {proc.returncode})\n")
    return proc.returncode


def run_script(script: str) -> int:
    return run_command([sys.executable, str(HERE / script)], script)


def run_includes() -> int:
    """依赖铁律：include 方向（纯源码核查，不依赖构建目录）"""
    return run_command([sys.executable, str(HERE / "check_includes.py")], "check_includes.py")


def run_api() -> int:
    """检查公开函数与表名、已声明的表字段。调用签名和行为另由专项测试覆盖。"""
    exe = find_binary(EXE_CANDIDATES)
    if exe is None:
        print("  FAIL 找不到 phosphor-shell.exe——请在含主机构建产物的目录里跑")
        return 1
    return run_command([str(exe), "--check-api"], f"{exe.name} --check-api")


def run_unit() -> int:
    """纯逻辑单元测试；产物不存在即失败（跳过即通过会掩盖真实的测试红）"""
    code = run_script("unit_smoke.py")  # 内含"目标存在则增量重建"的自愈
    if find_binary(UNIT_CANDIDATES) is None:
        # unit_smoke 把"未启用测试目标"当跳过；门禁不认跳过——跳过正是测试红被掩盖的地方
        print("  FAIL 构建目录里没有 phosphor-tests：本构建未启用 PHOSPHOR_BUILD_TESTS")
        print("        修法：cmake -DPHOSPHOR_BUILD_TESTS=ON . 后重建（或 cmake --preset dev）")
        return 1
    return code


#: 无头门禁：(key, 说明, 跑法)
HEADLESS_GATES = [
    ("includes", "依赖铁律：include 方向（对照 docs/engine/architecture.md 第一节）", run_includes),
    ("docs", "文档链接、Lua 参数注解、API 世代与模块依赖表", partial(run_script, "check_docs.py")),
    ("api", "Lua 函数名、子表及已声明表字段（--check-api）", run_api),
    ("unit", "纯逻辑单元测试（C++；颜色/文本/配置/色板/主题；无 GL）", run_unit),
    ("control", "控制通道契约（握手/单步/读屏/注入/热重载/退出）", partial(run_script, "control_test.py")),
    ("shell_demo", "隔离设置、主题切换、插卡和关机", partial(run_script, "agent_shell_demo.py")),
    ("player", "独立游戏导出、异目录启动和存档", partial(run_script, "player_smoke.py")),
    ("host_parity", "Shell 与 Player 的场景、输入、随机数、逻辑步和存档重载", partial(run_script, "host_parity_smoke.py")),
    ("engine_stress", "固定负载下重复核对引擎状态和画面", partial(run_script, "engine_stress.py")),
    ("package", "发行包内容过滤、校验与替换", partial(run_script, "package_smoke.py")),
    ("project", "独立项目、Git 与无机壳预览", partial(run_script, "project_smoke.py")),
    ("api16", "API 16 场景资源与游戏运行时", partial(run_script, "v16_smoke.py")),
    ("engine", "独立引擎、精灵变换、像素文字、共享图像与整数存档", partial(run_script, "engine_smoke.py")),
    ("graphics", "像素画布、图层、PNG、网格与投影", partial(run_script, "graphics_smoke.py")),
    ("world", "图集、动画、灯光、粒子与中继站完整流程", partial(run_script, "world_smoke.py")),
    ("draw", "叠加/半格契约（CPU 像素；需要 Pillow）", partial(run_script, "draw_smoke.py")),
    ("layer", "图层合成契约（含不建层的零开销）", partial(run_script, "layer_smoke.py")),
    ("ui", "声明式界面契约（组件/焦点/事件/主题；卡带样板）", partial(run_script, "ui_smoke.py")),
    ("scene", "场景栈契约（压栈/冻结世界/音频暂停/出栈恢复）", partial(run_script, "scene_smoke.py")),
    ("theme", "主题、启动动画与卡带配色隔离", partial(run_script, "theme_smoke.py")),
    ("strategy", "生命实验复原、象棋双视角和提示", partial(run_script, "strategy_smoke.py")),
    ("arcade", "五张街机卡带的输入与重开", partial(run_script, "arcade_smoke.py")),
    ("tidepost", "潮汐邮差：全海图领航、撤销与跳关存档", partial(run_script, "tidepost_smoke.py")),
    ("ashbound", "海岛铁匠：战斗、锻造、覆盖与清档", partial(run_script, "ashbound_smoke.py")),
    ("bumble", "蜂球：鼠标、清台、存档与独立卡带", partial(run_script, "bumble_smoke.py")),
    ("leviathan", "终末灾兽：鼠标、进化、通关与纪录", partial(run_script, "leviathan_smoke.py")),
    ("flagship", "五张重点卡带的救援结局、战术和续玩", partial(run_script, "flagship_smoke.py")),
    ("template", "新建卡带、试玩、暂停、重开与打包",
     partial(run_command, [sys.executable, str(HERE / "cart_verify.py"), "--template"], "cart_verify.py")),
    ("toolkit", "卡带工具层（排行榜/共享词表/数值格式化）", partial(run_script, "toolkit_smoke.py")),
    ("lint", "卡带静态检查（manifest/入口/隐式全局/可玩区/阻塞调用）", partial(run_script, "cart_lint.py")),
    ("packs", "内容包清单校验（--check-packs：出厂 0 error + 坏包退出 2）", partial(run_script, "check_packs_smoke.py")),
    ("portable", "绿色免安装：从外部目录启动仍能找到内容根", partial(run_script, "portable_smoke.py")),
    ("cart", "出厂卡带：跑得完 / 不报错 / 同种子可复现", partial(run_script, "cart_smoke.py")),
    ("net", "局域网联机契约（两进程 + 发现）", partial(run_script, "net_smoke.py")),
]
#: 开窗门禁：被测的就是窗口/GL 那条路，需要图形环境
GUI_GATES = [
    ("editor", "项目总览、并发替换与隔离预览", partial(run_script, "editor_smoke.py")),
    ("editor_map", "项目地图编辑与可视化导出", partial(run_script, "editor_map_smoke.py")),
    ("player_gl", "独立游戏窗口与离屏画面一致",
     partial(run_command, [sys.executable, str(HERE / "player_smoke.py"), "--gl"], "player_smoke.py --gl")),
    ("engine_gl", "窗口字形缓存、音效句柄与像素文字",
     partial(run_command, [sys.executable, str(HERE / "engine_smoke.py"), "--gl"], "engine_smoke.py --gl")),
    ("graphics_gl", "窗口像素画布合成", partial(run_command, [sys.executable, str(HERE / "graphics_smoke.py"), "--gl"], "graphics_smoke.py --gl")),
    ("gl", "GL 渲染路像素契约（需要图形环境与 Pillow）", partial(run_script, "gl_smoke.py")),
    ("window", "窗口路径：菜单/按键/单步/实时浸泡/干净退出", partial(run_script, "window_smoke.py")),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="PHOSPHOR 门禁一键跑")
    parser.add_argument("--gui", action="store_true", help="连开窗门禁一起跑（需要图形环境）")
    parser.add_argument("--list", action="store_true", help="只列出门禁，不运行")
    parser.add_argument("--json", metavar="PATH", help="把每项门禁的结果/耗时写成 JSON（失败也写）")
    args = parser.parse_args()

    gates = list(HEADLESS_GATES) + (list(GUI_GATES) if args.gui else [])
    if args.list:
        for key, what, _run in gates:
            print(f"  {key:8} {what}")
        return 0

    print(f"PHOSPHOR 门禁：{len(gates)} 项（{'含' if args.gui else '不含'}开窗）\n")
    failures = []
    results = []
    for key, what, run in gates:
        print(f"── {key}: {what} ──")
        started = time.time()
        code = run()
        elapsed = time.time() - started
        results.append({"key": key, "what": what, "exit": code, "seconds": round(elapsed, 1)})
        if code != 0:
            failures.append(key)

    if args.json:
        import json
        Path(args.json).write_text(
            json.dumps({"ok": not failures, "gates": results, "failures": failures,
                        "total": len(gates)}, ensure_ascii=False, indent=1),
            encoding="utf-8")

    print()
    if failures:
        print(f"结果：{len(failures)} 项失败：{', '.join(failures)}")
        return 1
    print(f"结果：全部 {len(gates)} 项通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
