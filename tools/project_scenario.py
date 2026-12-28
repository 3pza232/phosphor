"""离线验收计划。只接受输入和观察值，不执行脚本或表达式。"""

import math
from pathlib import Path
import re


def compile_steps(steps):
    if not isinstance(steps, list) or not 1 <= len(steps) <= 64:
        raise ValueError("验收计划需要 1..64 个步骤")
    args, captures, total = [], set(), 0
    for index, step in enumerate(steps, 1):
        label = f"第 {index} 步"
        if not isinstance(step, dict) or step.keys() - {"frames", "keys", "expect", "capture"}:
            raise ValueError(f"{label} 仅支持 frames、keys、expect 和 capture")
        frames, keys = step.get("frames", 1), step.get("keys", [])
        if type(frames) is not int or frames < 1:
            raise ValueError(f"{label} frames 必须为正整数")
        total += frames
        if total > 3600:
            raise ValueError("验收最多 3600 帧")
        if (
            not isinstance(keys, list)
            or len(keys) > 8
            or not all(isinstance(key, str) and re.fullmatch("[a-z0-9_]{1,24}", key) for key in keys)
            or len(set(keys)) != len(keys)
        ):
            raise ValueError(f"{label} keys 最多 8 个不同的虚拟键")
        expect = step.get("expect", {})
        if not isinstance(expect, dict) or len(expect) > 32:
            raise ValueError(f"{label} expect 需要一个不超过 32 项的对象")
        for path, value in expect.items():
            if not isinstance(path, str) or len(path) > 128 or not all(path.split(".")):
                raise ValueError(f"{label} 无效的状态路径")
            if not (value is None or isinstance(value, (str, bool, int, float))) or (
                isinstance(value, float) and not math.isfinite(value)
            ):
                raise ValueError(f"{label} 只支持标量期望值")
        args.extend(["--step", str(frames) + (":" + "+".join(keys) if keys else "")])
        capture = step.get("capture", bool(expect) or index == len(steps))
        if type(capture) is not bool:
            raise ValueError(f"{label} capture 必须为布尔值")
        if capture:
            captures.add(total)
            args.append("--capture")
    if len(captures) > 12:
        raise ValueError("最多 12 张截图，可在不需要截图的步骤设置 capture 为 false")
    return args, captures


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


def evaluate(data, steps, captures, report: Path):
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
        result["errors"] = compare(result["debug"], result["expect"])
        checks += len(result["expect"])
        errors += len(result["errors"])
        if frame in captures:
            file = report.with_name(f"{report.name}.{frame}.png")
            if not file.is_file():
                raise ValueError(f"缺少第 {frame} 帧截图")
            result["screenshot"] = str(file)
    data.update(ok=errors == 0, checks=checks, failures=errors, frames=frame, report=str(report))
    return data
