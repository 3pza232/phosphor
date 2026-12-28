"""只观察工作树元数据。用户触发的内容预览只读 Git 对象。"""

from dataclasses import dataclass
from io import BytesIO
import json
import os
from pathlib import Path
import stat
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image

MIB = 1024 * 1024
IGNORED = {".cache", ".git", "__pycache__", "node_modules"}
SOURCE = {".lua", ".map", ".txt", ".json", ".png", ".wav", ".ogg", ".jpg", ".jpeg", ".csv"}


def link(info):
    return stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT


def signature(info):
    return info.st_mtime_ns, info.st_size


def files(root, suffixes=None, limit=4096):
    """一次枚举只收集元数据。遇到写入冲突放弃本次扫描，不推断文件被删。"""
    result, pending = {}, [root]
    while pending:
        folder = pending.pop()
        if link(folder.lstat()):
            continue
        with os.scandir(folder) as entries:
            for item in entries:
                limit -= 1
                if limit < 0:
                    raise ValueError("目录条目过多，请缩小观察范围")
                if item.name in IGNORED:
                    continue
                info = item.stat(follow_symlinks=False)
                if link(info):
                    continue
                path = Path(item.path)
                if stat.S_ISDIR(info.st_mode):
                    pending.append(path)
                elif stat.S_ISREG(info.st_mode) and (suffixes is None or path.suffix.lower() in suffixes):
                    result[path.relative_to(root)] = signature(info)
    return result


@dataclass(frozen=True)
class Change:
    project: Path
    name: Path
    action: str
    stamp: tuple


class Watch:
    """两次观察一致后才发布变化。历史仅保存在窗口内存中。"""
    def __init__(self):
        self.stable = self.last = None

    def poll(self, current):
        if self.stable is None:
            self.stable = current.copy()
            self.last = current
            return []
        events = []
        for key in self.stable.keys() | current.keys():
            before, after = self.stable.get(key), current.get(key)
            if before == after or self.last.get(key) != after:
                continue
            if after is None:
                del self.stable[key]
            else:
                self.stable[key] = after
            kind = "删除" if after is None else "新增" if before is None else "修改"
            events.append(Change(*key, kind, after or before))
        self.last = current
        return sorted(events, key=lambda e: (e.stamp, e.project, e.name))


def catalog(roots):
    found = {}
    for root in roots:
        if not root.exists():
            continue
        items = files(root, SOURCE, 12000)
        projects = {p.parent for p in items if len(p.parts) == 2 and p.name == "manifest.lua"}
        for name, stamp in items.items():
            if len(name.parts) >= 2 and Path(name.parts[0]) in projects:
                found[root / name.parts[0], Path(*name.parts[1:])] = stamp
    return found


def git(root, *args, data=b""):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    proc = subprocess.run(["git", "--no-pager", "--literal-pathspecs", "-c", "core.fsmonitor=false",
                           *args], cwd=root, env=env, input=data, capture_output=True, timeout=12,
                          creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if proc.returncode:
        raise ValueError("无法读取 Git 提交，请检查本地仓库和 Git 安装")
    return proc.stdout


def committed(root, project, only=None):
    """固定一次 HEAD，只取普通 blob，不运行 checkout、过滤器或 hooks。"""
    prefix = project.relative_to(root)
    if prefix.parent not in (Path("package/carts"), Path("package/devkit/examples")):
        raise ValueError("仅查看项目内的卡带")
    revision = git(root, "rev-parse", "--verify", "HEAD^{commit}").strip().decode("ascii")
    target = prefix / only if only else prefix
    records = git(root, "ls-tree", "-r", "-l", "-z", revision, "--", target.as_posix())
    entries, total = [], 0
    for record in records.split(b"\0"):
        if not record:
            continue
        header, name = record.split(b"\t", 1)
        mode, kind, oid, length = header.split()
        if mode not in (b"100644", b"100755") or kind != b"blob":
            continue
        raw = name.decode("utf8")
        if "\\" in raw or ":" in raw or ".." in raw.split("/"):
            raise ValueError("不支持的卡带路径")
        rel = Path(raw).relative_to(prefix)
        reserved = getattr(os.path, "isreserved", lambda s: Path(s).is_reserved())
        if any(part.rstrip(" .") != part or reserved(part) for part in rel.parts):
            raise ValueError("不支持的卡带文件名")
        size = int(length)
        total += size
        if size > 64*MIB or total > 128*MIB or len(entries) >= 4096:
            raise ValueError("提交内容超过预览限制")
        entries.append((rel,oid,size))
    if not entries:
        raise ValueError("HEAD 中没有该卡带或文件，未提交的内容只显示变更记录")
    payload = git(root, "cat-file", "--batch", data=b"".join(oid+b"\n" for _,oid,_ in entries))
    stream, blobs = BytesIO(payload), {}
    for rel, oid, size in entries:
        if stream.readline().split() != [oid, b"blob", str(size).encode()]:
            raise ValueError("本地 Git 快照不完整")
        blobs[rel] = stream.read(size)
        if stream.read(1) != b"\n":
            raise ValueError("读取 Git 数据失败")
    return revision[:9], blobs


def load_image(data):
    with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as img:
        if img.width*img.height > 12_000_000:
            raise ValueError("预览图像过大")
        return img.convert("RGB")


def snapshot(root, project, temp):
    revision, blobs = committed(root, project)
    cart = temp / "carts" / project.name
    for rel, data in blobs.items():
        target = cart / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return cart, revision


def stage_player(temp, runtime):
    for rel in ("phosphor_player.exe", "theme/font/default/font.ttf", "theme/font/default/font-cn.otf"):
        target = temp / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((runtime / rel).read_bytes())


def play(root, project, runtime):
    work = TemporaryDirectory(prefix="phos-play-")
    try:
        temp = Path(work.name)
        cart, revision = snapshot(root, project, temp)
        stage_player(temp, runtime)
        process = subprocess.Popen(
            [temp / "phosphor_player.exe", "--cart", cart.relative_to(temp),
             "--offline", "--cell", "12", "--save-dir", "saves"],
            cwd=temp, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        return process, work, revision
    except Exception:
        work.cleanup()
        raise


def preview(root, project, runtime):
    with TemporaryDirectory(prefix="phos-view-") as work:
        temp = Path(work)
        cart, revision = snapshot(root, project, temp)
        stage_player(temp, runtime)
        cmd = [temp / "phosphor_player.exe", "--cart", cart.relative_to(temp),
               "--headless", "--offline", "--mute", "--frames", "60", "--cell", "12",
               "--save-dir", "saves", "--screenshot", "frame.png", "--report", "state.json"]
        result = subprocess.run(cmd, cwd=temp, capture_output=True, timeout=15,
                                creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            raise ValueError(result.stderr.decode("utf8", "replace").strip()[:300] or "快照未能运行")
        state = json.loads((temp / "state.json").read_text(encoding="utf8"))
        with Image.open(temp / "frame.png") as img:
            return img.convert("RGB"), state["title"], revision
