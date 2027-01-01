"""离线验收计划。只接受输入和观察值，不执行脚本或表达式。"""

import json
import math
from pathlib import Path
import re


LIMITS = dict(steps=64, frames=3600, captures=12, keys=8, assertions=32, plan_bytes=256 * 1024)
PLAN_HELP = ("每局 1..64 步、最多 3600 帧和 12 张截图。每步最多 8 个同时按住的键、32 条状态断言。"
             "非空 expect 和末步默认截图，可设 capture=false。baseline 必须截图。")

FIELDS = {"frames", "keys", "expect", "capture", "baseline", "tolerance", "max_pixels", "max_p95_ms"}


def read_plan(root, name=Path("dev/test.json")):
    """从项目内读取有限大小的计划。MCP 仅允许默认路径，CLI 可指定项目内的文件。"""
    plan = (root / name).resolve(strict=True)
    if root not in plan.parents or plan.suffix.lower() != ".json" or not plan.is_file():
        raise ValueError("验收计划应为项目内的 JSON 文件")
    with plan.open("rb") as stream:
        raw = stream.read(LIMITS["plan_bytes"] + 1)
    if len(raw) > LIMITS["plan_bytes"]:
        raise ValueError("验收计划不能超过 256 KiB")
    return json.loads(raw.decode("utf-8-sig"))


def summary(report):
    """只投影报告，不重新计算判定。限制异常值长度，完整错误仍可从本地报告查阅。"""
    def concise(value):
        if isinstance(value, (list, dict)):
            return f"<{type(value).__name__}, {len(value)} items>"
        if isinstance(value, str) and len(value) > 160:
            return value[:160] + "…"
        return value

    result = {key: report[key] for key in ("ok", "checks", "failures", "frames", "seed", "report")}
    for key in ("outcome", "lang", "sdk_version", "sdk_revision", "tools_revision", "player_version"):
        if key in report:
            result[key] = report[key]
    result["errors"] = []
    for index, step in enumerate(report["steps"], 1):
        for error in step["errors"]:
            detail = {key: concise(value) for key, value in error.items()}
            result["errors"].append(dict(step=index, frame=step["frame"], **detail))
            if len(result["errors"]) == 5:
                return result
    return result


def _step(step, index, last):
    label = f"第 {index} 步"
    if not isinstance(step, dict):
        raise ValueError(f"{label} 需要对象")
    extra = step.keys() - FIELDS
    if extra:
        raise ValueError(f"{label} 未知字段 {str(sorted(extra))[:100]}，支持 {', '.join(sorted(FIELDS))}")
    if "max_p95_ms" in step:
        limit = step["max_p95_ms"]
        if type(limit) not in (float, int) or not 0 < limit <= 60000:
            raise ValueError(f"{label} max_p95_ms 必须在 (0, 60000] 内")
    if "baseline" in step:
        name = step["baseline"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", name):
            raise ValueError(f"{label} baseline 必须是 dev/golden/ 下的基线名，不带扩展名")
        if step.get("capture", True) is not True:
            raise ValueError(f"{label} 比对画面时必须截图")
        for key, maximum in (("tolerance", 255), ("max_pixels", 640 * 360)):
            n = step.get(key, 0)
            if type(n) is not int or not 0 <= n <= maximum:
                raise ValueError(f"{label} {key} 应为 0..{maximum} 的整数")
    elif "max_pixels" in step or "tolerance" in step:
        raise ValueError(f"{label} 未指定 baseline")
    frames, keys = step.get("frames", 1), step.get("keys", [])
    if type(frames) is not int or frames < 1:
        raise ValueError(f"{label} frames 必须为正整数")
    if (
        not isinstance(keys, list)
        or len(keys) > LIMITS["keys"]
        or not all(isinstance(key, str) and re.fullmatch("[a-z0-9_]{1,24}", key) for key in keys)
        or len(set(keys)) != len(keys)
    ):
        raise ValueError(f"{label} keys 最多 8 个不同的虚拟键")
    expect = step.get("expect", {})
    if not isinstance(expect, dict) or len(expect) > LIMITS["assertions"]:
        raise ValueError(f"{label} expect 需要一个不超过 32 项的对象")
    for path, value in expect.items():
        if not isinstance(path, str) or len(path) > 128 or not all(path.split(".")):
            raise ValueError(f"{label} 无效的状态路径")
        if not (value is None or isinstance(value, (str, bool, int, float))) or (
            isinstance(value, float) and not math.isfinite(value)
        ):
            raise ValueError(f"{label} 只支持标量期望值")
    reasons = []
    if "baseline" in step:
        reasons.append("baseline")
    if expect:
        reasons.append("expect")
    if last:
        reasons.append("last")
    capture = step.get("capture", bool(reasons))
    if type(capture) is not bool:
        raise ValueError(f"{label} capture 必须为布尔值")
    if capture and "capture" in step:
        reasons.append("explicit")
    return frames, keys, reasons if capture else []


def analyze_plan(steps):
    """预检和运行使用同一份编译结果。结构无效的步骤不计入已知用量。"""
    if not isinstance(steps, list):
        raise ValueError("验收计划需要 JSON 数组")
    # 畸形计划可能由 MCP 直接传入。限制诊断工作量，不生成无界的命令行或报告。
    if len(steps) > LIMITS["steps"] * 2:
        raise ValueError(f"共 {len(steps)} 步，超过 64 步上限，请先精简计划")
    errors, shots, args = [], [], []
    counts = dict(state=0, visual=0, timing=0)
    total = 0
    held, timeline = set(), []
    if not 1 <= len(steps) <= LIMITS["steps"]:
        errors.append(f"共 {len(steps)} 步，需要 1..64 步")
    for index, step in enumerate(steps, 1):
        try:
            frames, keys, reasons = _step(step, index, index == len(steps))
        except ValueError as error:
            errors.append(str(error))
            continue
        current = set(keys)
        if len(timeline) < LIMITS["steps"]:
            timeline.append(dict(step=index, start=total + 1, end=total + frames,
                                 pressed=sorted(current-held), held=sorted(current & held),
                                 released=sorted(held-current)))
        held = current
        total += frames
        counts["state"] += len(step.get("expect", {}))
        counts["visual"] += int("baseline" in step)
        counts["timing"] += int("max_p95_ms" in step)
        args.extend(["--step", str(frames) + (":" + "+".join(keys) if keys else "")])
        if reasons:
            shots.append(dict(step=index, frame=total, reasons=reasons))
            args.append("--capture")
    if total > LIMITS["frames"]:
        errors.append(f"共 {total} 帧，最多 3600 帧")
    if len(shots) > LIMITS["captures"]:
        first = shots[LIMITS["captures"]]
        errors.append(f"共 {len(shots)} 张截图，最多 12 张。第 13 张来自第 {first['step']} 步"
                      f"（{', '.join(first['reasons'])}）。无 baseline 的步骤可设 capture=false")
    checks = sum(counts.values())
    plan = dict(ok=not errors, dry_run=True, steps=len(steps), frames=total, checks=checks,
                by_kind=counts, captures=len(shots), screenshots=shots, limits=LIMITS, errors=errors,
                replay_only=not checks, timeline=timeline)
    return plan, args


def compile_steps(steps):
    plan, args = analyze_plan(steps)
    if not plan["ok"]:
        raise ValueError("\n".join(plan["errors"]))
    return args, {shot["frame"] for shot in plan["screenshots"]}


def compare(debug, expect):
    missing = object()
    errors = []
    for path, expected in expect.items():
        actual = debug
        for key in path.split("."):
            if isinstance(actual, dict):
                actual = actual.get(key, missing)
            elif isinstance(actual, list) and key.isascii() and key.isdigit() and int(key) < len(actual):
                actual = actual[int(key)]
            else:
                actual = missing
            if actual is missing:
                break
        if actual is missing:
            errors.append(dict(path=path, expected=expected, missing=True))
        elif actual != expected or isinstance(actual, bool) != isinstance(expected, bool):
            errors.append(dict(path=path, expected=expected, actual=actual))
    return errors


def visual_check(root, file, step):
    """基线由作者确认。记录当次参考图和差异图，后续回看不再读取源码。"""
    try:
        from PIL import Image, ImageChops
    except ImportError as exc:
        raise ValueError("比对画面需要安装 Pillow") from exc

    name = step["baseline"]
    path = root / "dev/golden" / f"{name}.png"
    if path.resolve() != path or not path.is_file() or path.stat().st_size > 8 * 1024**2:
        raise ValueError(f"缺少或无法读取基线 dev/golden/{name}.png，请先人工核实参考图")

    def read(path):
        with Image.open(path, formats=["PNG"]) as img:
            if img.size != (640, 360):
                raise ValueError(f"{path.name} 应为 640×360 PNG")
            return img.convert("RGB")

    ref, current = read(path), read(file)
    r, g, b = ImageChops.difference(ref, current).split()
    tolerance = step.get("tolerance", 0)
    mask = ImageChops.lighter(r, ImageChops.lighter(g, b)).point(lambda x: 255 if x > tolerance else 0)
    changed = mask.histogram()[255]
    bbox = mask.getbbox()
    ref.save(file.with_suffix(".ref.png"))
    diff = current.convert("L").point(lambda x: x // 3).convert("RGB")
    diff.paste((255, 92, 67), mask=mask)
    diff.save(file.with_suffix(".diff.png"))
    return dict(
        baseline=name,
        tolerance=tolerance,
        max_pixels=step.get("max_pixels", 0),
        changed=changed,
        bbox=list(bbox) if bbox else None,
    )


def checks_for(result):
    """报告和编辑器使用完全相同的判定，统计包含可选的画面和耗时检查。"""
    checks = len(result["expect"])
    errors = compare(result["debug"], result["expect"])
    if "max_p95_ms" in result:
        checks += 1
        actual = result["step_ms"]["p95"]
        limit = result["max_p95_ms"]
        if actual > limit:
            errors.append(dict(path="P95 (ms)", expected=limit, actual=actual))
    if "visual" in result:
        checks += 1
        v = result["visual"]
        if v["changed"] > v["max_pixels"]:
            errors.append(dict(path="差异像素", expected=v["max_pixels"], actual=v["changed"]))
    return checks, errors


def evaluate(data, steps, captures, report: Path, root: Path):
    results = data.get("steps", [])
    if len(results) != len(steps):
        raise ValueError("播放器未返回完整的验收记录，请更新共享 SDK")
    errors, frame, checks = 0, 0, 0
    for result, step in zip(results, steps):
        frame += step.get("frames", 1)
        if result["frame"] != frame:
            raise ValueError("播放器与验收计划帧号不一致")
        result["keys"] = step.get("keys", [])
        result["expect"] = step.get("expect", {})
        if "max_p95_ms" in step:
            if "step_ms" not in result:
                raise ValueError("当前播放器缺少分段耗时，请更新共享 SDK")
            result["max_p95_ms"] = step["max_p95_ms"]
        if frame in captures:
            file = report.with_name(f"{report.name}.{frame}.png")
            if not file.is_file():
                raise ValueError(f"缺少第 {frame} 帧截图")
            result["screenshot"] = str(file)
            if "baseline" in step:
                result["visual"] = visual_check(root, file, step)
        count, result["errors"] = checks_for(result)
        checks += count
        errors += len(result["errors"])
    data["outcome"] = "failed" if errors else "passed" if checks else "replay_only"
    data.update(ok=errors == 0, checks=checks, failures=errors, frames=frame, report=str(report))
    return data
