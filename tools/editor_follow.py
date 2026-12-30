"""当前项目的只读跟随。单个扫描线程拥有基线，UI 只消费结果。"""

from dataclasses import dataclass
from difflib import unified_diff
from itertools import islice
from pathlib import Path
import re

from editor_watch import Watch, files, sdk_events, shared_read, signature

ARTIFACT = re.compile(r"[0-9]{8}-[0-9]{6}-[a-z0-9_]{8}")
PLAYER = re.compile(r"player:[0-9]{1,10}:[0-9]{1,20}")
MAX_SOURCE = 128 * 1024
HISTORY_LIMIT = 24
TEXT_BUDGET = 512 * 1024


@dataclass(frozen=True)
class ScriptChange:
    path: Path
    text: str
    count: int


@dataclass(frozen=True)
class Activity:
    kind: str
    stamp: str
    description: str
    target: str


def activity(row):
    if len(row) != 4:
        return None
    stamp, op, description, target = row
    if op == "SDK   play" and PLAYER.fullmatch(target):
        return Activity("play", stamp, description, target)
    if op in ("SDK   preview", "SDK   scenario") and ARTIFACT.fullmatch(target):
        return Activity(op.split()[-1], stamp, description, target)
    return None


def read_script(path, stamp):
    try:
        if path.resolve(strict=True) == path:
            data = shared_read(path, MAX_SOURCE)
            if signature(path.stat()) == stamp and len(data) == stamp[1]:
                return data.decode("utf-8-sig")
    except (OSError, ValueError, RuntimeError):
        pass
    return None


def difference(change, before, after):
    title = f"{change.name.as_posix()}    /    {change.action}    ·    当前工作区\n\n"
    if before is None or after is None:
        return title + "缺少可比较的文本快照，请从项目文件查看源码。"
    if before == after:
        return ""
    # 限制极端重复文本的比较开销和 Tk 一次需要绘制的内容。
    if max(before.count("\n"), after.count("\n")) > 4096:
        return title + "超过 4096 行，请从项目文件查看源码。"
    diff = unified_diff(before.splitlines(), after.splitlines(), lineterm="")
    lines = list(islice(diff, 2, 163))
    if not lines:
        return title + "仅换行发生变化。"
    result = "\n".join(lines[:160])
    if len(lines) > 160 or len(result) > 32768:
        result = result[:32768] + "\n… 差异已截断"
    return title + result


class Follow:
    def __init__(self, project):
        self.project = project
        self.watch = Watch()
        self.sources = {}
        self.recent = None
        self.pending = []

    def scan(self, catalog=None):
        if catalog is None:
            listing = files(self.project, {".lua"}, limit=12000)
            events = sdk_events(self.project)
        else:
            items, _, operations = catalog
            listing = {k: v for (p, k), v in items.items() if p == self.project and k.suffix.lower() == ".lua"}
            events = operations.get(self.project)
        if Path("manifest.lua") not in listing:
            return None
        records = []
        if events is not None:
            # 同秒多次检查的文本可能完全相同。只有带独立产物或进程标识的记录才能作游标。
            actions = {}
            for row in events:
                if event := activity(row):
                    actions.setdefault(event.target, event)
            if self.recent is not None:
                for event in actions.values():
                    if event.target in self.recent:
                        break
                    records.append(event)
            # 截短后再补回尾部时，上一轮可见的记录仍然是历史。只留两页标识，不缓存日志正文。
            if self.recent is None:
                self.recent = {}
            if actions:
                seen = dict.fromkeys(actions)
                seen.update(self.recent)
                self.recent = dict.fromkeys(islice(seen, 200))

        current = {(self.project, k): v for k, v in listing.items()}
        initial = self.watch.stable is None
        changes = self.watch.poll(current)
        # 同一轮刚写完脚本又做了验收，最多等一次稳定性复查。
        if records and not self.pending and not changes and self.watch.stable != current:
            self.pending = records[:HISTORY_LIMIT]
            return None
        records.extend(self.pending)
        self.pending = []
        if not initial and not changes:
            return records[:HISTORY_LIMIT]
        previous = self.sources
        self.sources = {}
        budget = 2 * 1024 * 1024
        for key, stamp in sorted(self.watch.stable.items(), key=lambda pair: pair[1], reverse=True):
            if stamp[1] > min(MAX_SOURCE, budget) or len(self.sources) >= 128:
                continue
            if key in previous and previous[key][0] == stamp:
                self.sources[key] = previous[key]
            elif current.get(key) == stamp:
                text = read_script(key[0] / key[1], stamp)
                if text is not None:
                    self.sources[key] = stamp, text
            budget -= stamp[1]
        # 最新在前，SDK 结果排在同轮脚本前。批量导入也只为可回看的部分制作差异。
        remaining = TEXT_BUDGET
        for change in reversed(changes[-HISTORY_LIMIT:]):
            if len(records) >= HISTORY_LIMIT:
                break
            key = change.project, change.name
            old = "" if change.action == "新增" else previous.get(key, (None, None))[1]
            new = "" if change.action == "删除" else self.sources.get(key, (None, None))[1]
            text = difference(change, old, new)
            if text:
                remaining -= len(text.encode("utf8"))
                if remaining < 0:
                    break
                records.append(ScriptChange(change.name, text, len(changes)))
        return records[:HISTORY_LIMIT]
