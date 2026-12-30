"""固定负载的独立 Player 压测。每轮核对观察状态和画面，耗时只计 Runtime::step。"""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
from tempfile import TemporaryDirectory
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
OUT = BUILD / "tests-out/engine-stress"
WARMUP = 60
FRAMES = 240


def sample(root, name):
    cart = root / "stress.phos"
    report = root / "trace.json"
    lua = (ROOT / "tests/stress.lua").read_text(encoding="utf8")
    with zipfile.ZipFile(cart, "w") as archive:
        archive.writestr("manifest.lua", 'return {id="stress",name="Stress",phos_api=16,entry="main.lua"}')
        archive.writestr("main.lua", f'local workload = "{name}"\n' + lua)
    subprocess.run([
        BUILD / "phosphor-player.exe", "--headless", "--cart", cart, "--save-dir", root / "saves",
        "--cell", "8", "--report", report, "--seed", "1", "--step", str(WARMUP),
        "--step", str(FRAMES), "--capture",
    ], cwd=root, check=True, timeout=90)
    step = json.loads(report.read_bytes())["steps"][-1]
    state = step["debug"]
    assert state["frames"] == WARMUP + FRAMES
    if name == "collision":
        assert state["contacts"] == 1200, state
    if name == "particles":
        assert state["particles"] == 2048, state
    image = root / f"trace.json.{WARMUP + FRAMES}.png"
    return step["step_ms"], {"state": state, "png": hashlib.sha256(image.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--baseline", type=Path, help="核对同一环境的游戏状态和截图，打印 P95 变化")
    parser.add_argument("--json", type=Path, help="保存报告")
    parser.add_argument("--max-player-bytes", type=int, help="当前工具链的 Player 文件字节上限")
    args = parser.parse_args()
    baseline = json.loads(args.baseline.read_bytes()) if args.baseline else None
    OUT.mkdir(parents=True, exist_ok=True)
    size = (BUILD / "phosphor-player.exe").stat().st_size
    previous = (baseline or {}).get("player_bytes")
    change = f" ({size - previous:+,})" if previous else ""
    print(f"Player {size:,} bytes{change}")
    if args.max_player_bytes is not None and size > args.max_player_bytes:
        parser.error(f"Player 超过 {args.max_player_bytes:,} 字节的预算")
    results = {"player_bytes": size}
    for name in ("idle", "layers", "particles", "collision"):
        runs = []
        for _ in range(args.repeat):
            with TemporaryDirectory(dir=OUT) as tmp:
                timing, output = sample(Path(tmp), name)
            if runs and output != runs[0][1]:
                raise RuntimeError(f"{name} 重放不一致")
            runs.append((timing, output))
        p95 = median(t["p95"] for t, _ in runs)
        results[name] = dict(output=output, p95_ms=p95, runs=[t for t, _ in runs])
        delta = ""
        if baseline is not None:
            if baseline[name]["output"] != output:
                raise RuntimeError(f"{name} 状态或画面与基线不一致")
            delta = f'  {p95 - baseline[name]["p95_ms"]:+.4f} ms'
        print(f"{name:12} p95 {p95:.4f} ms{delta}")
    if args.json:
        args.json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
