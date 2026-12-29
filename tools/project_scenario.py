"""离线验收计划。只接受输入和观察值，不执行脚本或表达式。"""

import json
import math
from pathlib import Path
import re


FIELDS = {"frames", "keys", "expect", "capture", "baseline", "tolerance", "max_pixels", "max_p95_ms"}


def read_plan(root, name=Path("dev/test.json")):
    """从项目内读取有限大小的计划。MCP 仅允许默认路径，CLI 可指定项目内的文件。"""
    plan = (root / name).resolve(strict=True)
    if root not in plan.parents or plan.suffix.lower() != ".json" or not plan.is_file():
        raise ValueError("验收计划应为项目内的 JSON 文件")
    with plan.open("rb") as stream:
        raw = stream.read(262145)
    if len(raw) > 262144:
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
    result["errors"] = []
    for index, step in enumerate(report["steps"], 1):
        for error in step["errors"]:
            detail = {key: concise(value) for key, value in error.items()}
            result["errors"].append(dict(step=index, frame=step["frame"], **detail))
            if len(result["errors"]) == 5:
                return result
    return result


def compile_steps(steps):
    if not isinstance(steps, list) or not 1 <= len(steps) <= 64:
        raise ValueError("验收计划需要 1..64 个步骤")
    args, captures, total = [], set(), 0
    for index, step in enumerate(steps, 1):
        label = f"第 {index} 步"
        if not isinstance(step, dict) or step.keys() - FIELDS:
            raise ValueError(f"{label} 仅支持 {', '.join(sorted(FIELDS))}")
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
        capture = step.get("capture", "baseline" in step or bool(expect) or index == len(steps))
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
    data.update(ok=errors == 0, checks=checks, failures=errors, frames=frame, report=str(report))
    return data
