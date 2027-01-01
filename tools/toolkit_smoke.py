#!/usr/bin/env python3
"""卡带工具层契约：排行榜 / 共享词表 / 数值格式化。

被测卡带是 devkit/examples/toolkit（写进隔离的 --save-dir，不碰玩家存档）。
断言的是卡带能依赖的行为：
* phos.score：构造即装载、add 返回名次、TOP N 降序截断、clear、跨 cart.reload 持久化；
* phos.lang.shared()：当前语言那一列（中/英各一份词表，缺省随 config 语言）；
* phos.text.score/clock/percent：千分位、mm:ss、百分比的唯一实现；
* phos.save：标量按原类型、表值按结构（嵌套对象 / 数组）跨重载原样读写。

跑法（在含 phosphor-shell.exe 的构建目录）：python ../tools/toolkit_smoke.py
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from phos import Host  # noqa: E402

SAVE_DIR = Path("tests-out") / "toolkit-saves"


class Checks:
    def __init__(self) -> None:
        self.failures = 0

    def check(self, condition: object, what: str) -> None:
        if condition:
            print(f"  ok   {what}")
        else:
            self.failures += 1
            print(f"  FAIL {what}")

    def finish(self) -> int:
        print()
        if self.failures:
            print(f"toolkit smoke: {self.failures} check(s) failed")
        else:
            print("toolkit smoke: all checks passed")
        return 1 if self.failures else 0


def check_scores(checks):
    cart = SAVE_DIR / "ranktest"
    cart.mkdir(parents=True)
    (cart / "manifest.lua").write_text(
        'return {id="ranktest", name="Rank", entry="main.lua", save=true}', encoding="utf8")
    (cart / "main.lua").write_text("""
local result = {}
function init()
  local s = phos.save
  local b = phos.score.new{max=2}
  result.writable = b:available()
  result.first, result.second, result.third = b:add(100), b:add(100), b:add(100)
  if result.writable then
    assert(s.slot(1) and s.write("scores","990,880"))
    local tape = s.export()
    result.rank = b:add(200)
    result.top = b:best()
    assert(s.slot(1))
    result.persisted = s.read("scores")
    b:clear()
    assert(s.import(tape))
    result.restored = b:best()
    assert(s.slot(0))
    result.original = b:best()
  end
end
function debug_state() return result end
""", encoding="utf8")
    with Host(cart=cart.as_posix(), extra=("--save-dir", str(SAVE_DIR))) as host:
        host.step(3)
        data = host.state()["debug"]
        checks.check([data[k] for k in ("first", "second", "third")] == [1, 2, 0], "同分按先到排序")
        checks.check(data["rank"] == 0 and data["top"] == 990 and data["persisted"] == "990,880"
                     and data["restored"] == 990 and data["original"] == 100, "切槽、导入后刷新榜单")
    (SAVE_DIR / "ranktest.sav").write_bytes(b"corrupt")
    with Host(cart=cart.as_posix(), extra=("--save-dir", str(SAVE_DIR))) as host:
        host.step(3)
        checks.check(host.state()["debug"]["writable"] is False, "只读存档的榜单报告不可写")


def main() -> int:
    checks = Checks()
    shutil.rmtree(SAVE_DIR, ignore_errors=True)  # 从空榜开始，结果可复现
    try:
        check_scores(checks)
        with Host(cart="devkit/examples/toolkit",
                  extra=("--seed", "1", "--save-dir", str(SAVE_DIR))) as host:
            host.step(10)
            debug = host.state().get("debug") or {}
            checks.check(debug.get("available") is True, "phos.score 在声明 save 的卡带里可用")
            checks.check(debug.get("best") == 0 and debug.get("list") in ([], {}),
                         f"初始榜为空（{debug.get('list')}）")
            checks.check(debug.get("shared_score") == "得分",
                         f"共享词表取当前语言（{debug.get('shared_score')}）")

            print("  -- 表值存档 --")
            checks.check(debug.get("profile_name") == "PILOT",
                         f"表值存档读回字段（name={debug.get('profile_name')!r}）")
            checks.check(debug.get("profile_level") == 1
                         and isinstance(debug.get("profile_level"), int),
                         f"嵌套字段按 number 读回（level={debug.get('profile_level')!r}）")
            checks.check(debug.get("profile_hp") == 100,
                         f"嵌套对象字段（hp={debug.get('profile_hp')!r}）")
            checks.check(debug.get("profile_history") == [1],
                         f"数组值按序列读回（history={debug.get('profile_history')!r}）")

            print("  -- 格式化 --")
            formatted = debug.get("formatted") or {}
            checks.check(re.fullmatch(r"\d{2}:\d{2}", str(formatted.get("clock"))) is not None,
                         f"phos.text.clock 输出 mm:ss（{formatted.get('clock')}）")
            checks.check(formatted.get("percent") == "45.7%",
                         f"phos.text.percent 输出百分比（{formatted.get('percent')}）")

            print("  -- 排行榜 --")
            host.key("a")
            host.step(2)
            debug = host.state().get("debug") or {}
            checks.check(debug.get("best") == 1000, f"add 之后 best=1000（{debug.get('best')}）")
            checks.check(debug.get("formatted", {}).get("score") == "1,000",
                         f"phos.text.score 千分位（{debug.get('formatted', {}).get('score')}）")
            host.key("a")
            host.step(2)
            host.key("a")
            host.step(2)
            debug = host.state().get("debug") or {}
            checks.check(debug.get("list") == [3000, 2000, 1000],
                         f"TOP N 降序（{debug.get('list')}）")
            checks.check(debug.get("plays") == 3 and isinstance(debug.get("plays"), int),
                         f"数字存档按 number 取回（{debug.get('plays')!r}）")
            checks.check(debug.get("slot1_marker") == "S1", "1 号槽写入后读回自己的数据")
            checks.check(debug.get("default_marker") == "", "默认槽看不到 1 号槽的键")
            checks.check(debug.get("save_slot") == 0, "当前槽回到默认 0")
            checks.check(debug.get("seen_intro") is True,
                         f"布尔存档按 boolean 取回（{debug.get('seen_intro')!r}）")

            print("  -- 磁带码迁移与持久化 --")
            code = host.send("save.export")["code"]
            host.key("a")
            host.step(2)
            checks.check(host.send("save.import", code=code).get("ok"), "磁带码覆盖新进度")

            host.send("cart.reload")
            host.step(6)
            debug = host.state().get("debug") or {}
            checks.check(debug.get("points") == 0,
                         f"reload 重置玩法状态（points={debug.get('points')}）")
            checks.check(debug.get("best") == 3000 and debug.get("list") == [3000, 2000, 1000],
                         f"排行榜从存档恢复（{debug.get('list')}）")
            checks.check(debug.get("plays") == 3 and isinstance(debug.get("plays"), int),
                         f"数字存档重载后仍是 number（{debug.get('plays')!r}）")
            checks.check(debug.get("slot1_marker") == "S1", "1 号槽写入后读回自己的数据")
            checks.check(debug.get("default_marker") == "", "默认槽看不到 1 号槽的键")
            checks.check(debug.get("save_slot") == 0, "当前槽回到默认 0")
            checks.check(debug.get("seen_intro") is True, "布尔存档重载后仍是 boolean")
            checks.check(debug.get("profile_level") == 2
                         and debug.get("profile_history") == [1, 2],
                         f"表值存档跨重载保持结构（level={debug.get('profile_level')!r},"
                         f" history={debug.get('profile_history')!r}）")
            checks.check(debug.get("profile_hp") == 100, "嵌套对象跨重载保持")

            print("  -- 清空 --")
            host.key("b")
            host.step(3)
            debug = host.state().get("debug") or {}
            checks.check(debug.get("best") == 0 and debug.get("list") in ([], {}),
                         "clear 清空并落盘")
        print("  -- 《视界线外》跨目录迁移 --")
        with Host(cart="carts/beyond-horizon", headless=True,
                  extra=("--save-dir", str(SAVE_DIR / "source"))) as source:
            source.step(30)
            source.key("down")  # 原篇仍使用三键批量存档
            source.key("a")
            source.step(25)
            checks.check(source.state()["debug"]["has_save"], "开始剧情后自动保存")
            tape = source.send("save.export")["code"]
        with Host(cart="carts/beyond-horizon", headless=True,
                  extra=("--save-dir", str(SAVE_DIR / "target"))) as target:
            target.step(8)
            checks.check(not target.state()["debug"]["has_save"], "目标目录没有旧进度")
            result = target.send("save.import", code=tape)
            checks.check(result.get("entries") == 3, "进度、设置与摘要一起迁移")
            target.send("cart.reload")
            target.step(10)
            checks.check(target.state()["debug"]["has_save"], "重载后卡带能识别进度")
    finally:
        shutil.rmtree(SAVE_DIR, ignore_errors=True)
    checks.check(host.exited_cleanly, "宿主干净退出")
    return checks.finish()


if __name__ == "__main__":
    sys.exit(main())