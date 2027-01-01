#!/usr/bin/env python3
"""发布前检查：把"能不能发"收敛成一条命令。

与 run_checks 的分工：run_checks 是**开发门禁**（每次提交都跑）；本脚本是**发布检查**：
额外要求工作树干净、版本/CHANGELOG 一致，并跑文本/像素基线与内容包校验。
任一硬检查失败 → 非 0 退出。性能预算只报告、不判失败。

用法（仓库根或 build/ 下均可）：
    python tools/release_check.py
    python tools/release_check.py --allow-dirty   # 只看内容，不要求 git 干净
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from package_release import PackageError, collect, source_version

HERE = Path(__file__).resolve().parent
REPO = HERE.parent


def run(command: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=False)


def find_build(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).resolve()
    return REPO / "build"


def main() -> int:
    parser = argparse.ArgumentParser(description="PHOSPHOR 发布前检查")
    parser.add_argument("--build", help="构建目录（默认使用仓库下的 build/）")
    parser.add_argument("--allow-dirty", action="store_true", help="允许工作树有未提交改动")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--background", action="store_true", help="在隔离桌面完整验收窗口与编辑器")
    mode.add_argument("--gui", action="store_true", help="同时运行窗口、编辑器及图形回归")
    args = parser.parse_args()

    build = find_build(args.build)
    exe = build / "phosphor-shell.exe"
    tests = build / "phosphor-tests.exe"
    failures: list[str] = []
    report: list[tuple[str, bool, str]] = []

    def step(name: str, ok: bool, detail: str = "") -> None:
        report.append((name, ok, detail))
        if not ok:
            failures.append(name)

    step("构建产物存在", exe.is_file() and tests.is_file(), str(build))
    if not exe.is_file() or not tests.is_file():
        for name, ok, detail in report:
            print(f"  {'ok  ' if ok else 'FAIL'} {name}  {detail}")
        return 1

    for program in ("phosphor-cli", "phosphor-player", "phosphor-mcp", "editor-entry", "phosphor-engine-tests"):
        step(program, (build / (program + ".exe")).is_file())
    if (build / "phosphor-cli.exe").is_file():
        doctor = run([str(build / "phosphor-cli.exe"), "doctor"], cwd=build)
        step("CLI 诊断", doctor.returncode == 0, doctor.stderr[:100])
    version = run([str(exe), "--version"], cwd=build)
    step("构建与源码版本一致", version.returncode == 0 and version.stdout.strip() == "PHOSPHOR " + source_version(),
         version.stdout.strip())

    changelog = REPO / "CHANGELOG.md"
    step("CHANGELOG 包含当前版本章节",
         changelog.is_file() and "## " + source_version() in changelog.read_text(encoding="utf-8").splitlines(),
         str(changelog))

    def revision():
        proc = run(["git", "rev-parse", "--verify", "HEAD"], cwd=REPO)
        return proc.stdout.strip() if not proc.returncode else ""

    def clean():
        status = run(["git", "status", "--porcelain"], cwd=REPO)
        return not status.returncode and not status.stdout.strip()

    before = revision()
    if not args.allow_dirty:
        step("工作树干净", bool(before) and clean(), before)

    try:
        entries = collect(build)
    except (PackageError, OSError, ValueError) as exc:
        step("发行清单与离线文档链接", False, str(exc))
    else:
        step("发行清单与离线文档链接", True, f"{len(entries)} 个文件")

    out = build / "tests-out/release"
    out.mkdir(parents=True, exist_ok=True)
    gates = [sys.executable, str(HERE / "run_checks.py"), "--json", str(out / "gates.json")]
    if args.gui or args.background:
        gates.append("--background" if args.background else "--gui")
    checks = [
        ("CTest", ["ctest", "--output-on-failure"]),
        ("便携 SDK 与 MCP", [sys.executable, str(HERE / "package_sdk.py"), "--mcp"]),
        ("完整门禁" if args.gui or args.background else "无头门禁", gates),
        ("API 一致性", [str(exe), "--check-api"]),
        ("内容包校验", [str(exe), "--check-packs", "--root", str(REPO / "package")]),
        ("文本基线", [sys.executable, str(HERE / "shell_golden.py")]),
        ("像素基线", [sys.executable, str(HERE / "pixel_golden.py")]),
    ]
    for name, command in checks:
        print(f"检查中  {name}", flush=True)
        proc = run(command, cwd=build)
        (out / (name + ".log")).write_text(proc.stdout + "\n" + proc.stderr, encoding="utf-8")
        lines = (proc.stdout + "\n" + proc.stderr).strip().splitlines()
        detail = (proc.stdout.strip().splitlines() or [""])[-1]
        if proc.returncode:
            failures_seen = [line.strip() for line in lines if "FAIL" in line]
            detail = " / ".join(failures_seen[:3]) or (lines or [""])[-1]
        step(name, proc.returncode == 0, detail[-160:])

    print("检查中  性能预算", flush=True)
    perf = run([sys.executable, str(HERE / "perf_budget.py")], cwd=build)
    (out / "perf.log").write_text(perf.stdout + "\n" + perf.stderr, encoding="utf-8")
    if not args.allow_dirty:
        step("检查期间提交与工作树未变", before == revision() and clean(), before)
    perf_ok = perf.returncode == 0
    perf_tail = (perf.stdout.strip().splitlines() or [""])[-1]
    report.append(("性能预算（仅报告）", perf_ok, perf_tail[-120:]))

    print("PHOSPHOR 发布检查\n")
    for name, ok, detail in report:
        print(f"  {'ok  ' if ok else 'FAIL'} {name:26} {detail}")
    print()
    if failures:
        print(f"结果：{len(failures)} 项失败：{', '.join(failures)}")
        return 1
    print("结果：构建门禁通过，实际安装与卸载由 package_release.py 验收")
    return 0


if __name__ == "__main__":
    sys.exit(main())
