"""编辑器项目登记、只读文件观察和按需创建的临时副本。"""

from dataclasses import dataclass
from io import BytesIO
import json
import os
from pathlib import Path
import stat
import shutil
import time
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image
from product_paths import font_root

MIB = 1024 * 1024
NON_ASSETS = {".phos", ".jks", ".keystore", ".pfx", ".p12"}
IGNORED = {".cache", ".git", ".phosphor", "__pycache__", "node_modules"}


def link(info):
    return (
        stat.S_ISLNK(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def signature(info):
    return info.st_mtime_ns, info.st_size


def files(root, suffixes=None, limit=4096):
    """一次枚举只收集元数据。遇到写入冲突放弃本次扫描，不推断文件被删。"""
    result, pending = {}, [(root, Path())]
    while pending:
        folder, rel = pending.pop()
        if link(folder.lstat()):
            continue
        with os.scandir(folder) as entries:
            for item in entries:
                limit -= 1
                if limit < 0:
                    raise ValueError("目录条目过多，请缩小观察范围")
                if item.name in IGNORED or (not rel.parts and item.name == "build"):
                    continue
                # 快速跟随只关心脚本。先用目录项排除无关文件，不为每份媒体构造绝对路径。
                if suffixes is not None and not item.is_dir(follow_symlinks=False):
                    if os.path.splitext(item.name)[1].lower() not in suffixes:
                        continue
                info = item.stat(follow_symlinks=False)
                if link(info):
                    continue
                if stat.S_ISDIR(info.st_mode):
                    pending.append((Path(item.path), rel / item.name))
                elif stat.S_ISREG(info.st_mode):
                    result[rel / item.name] = signature(info)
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
        if self.stable == current:
            # 变化不足两次又恢复时也要重置 last，避免下一次单帧变化被提前发布。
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


class Library:
    """路径列表在用户目录，多个编辑器实例不会覆盖彼此的导入记录。"""

    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS projects(path TEXT PRIMARY KEY COLLATE NOCASE)")

    def paths(self):
        return [Path(x[0]) for x in self.db.execute("SELECT path FROM projects ORDER BY rowid DESC")]

    def add(self, project):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO projects VALUES(?)", (str(project),))

    def remove(self, project):
        with self.db:
            self.db.execute("DELETE FROM projects WHERE path=?", (str(project),))


def sdk_events(project):
    """最新记录在前。读取冲突返回 None，保留跟随器已有的游标。"""
    log = project / ".phosphor/events.jsonl"
    try:
        if not log.exists():
            return []
        if log.is_file() and log.resolve() == log:
            data = shared_read(log, 1024 * 1024)
            # 写入可能中断或刚好读到半行。隔离单行错误，下一次扫描重新读取尾部。
            rows = []
            for line in reversed(data.rsplit(b"\n", 101)[-101:]):
                if not line or len(line) > 12288:
                    continue
                try:
                    row = json.loads(line)
                    if (isinstance(row, list) and len(row) in (3, 4)
                            and all(isinstance(x, str) and len(x) <= 200 for x in row)):
                        "".join(row).encode("utf8")  # 排除 Tk 无法显示的孤立代理码点。
                        rows.append(tuple(row))
                except (ValueError, RecursionError):
                    continue
            return rows[:100]
    except (OSError, ValueError, TypeError, RuntimeError):
        return None
    return None


def catalog(projects, cache=None):
    found, states, operations = {}, {}, {}
    pending = {}
    for project in projects:
        try:
            if not (project / "manifest.lua").is_file():
                states[project] = ("路径失效", {})
                continue
            items = files(project, limit=12000)
            if Path("manifest.lua") not in items:
                raise ValueError("项目清单不可用")
            found.update({(project, k): v for k, v in items.items()})
        except (ValueError, OSError) as error:
            states[project] = (str(error)[:40], {})
            continue
        recent = sdk_events(project)
        if recent is not None:
            operations[project] = recent
        # 常态扫描只比对元数据，Git 状态在实际改动时刷新，纯暂存/提交操作定期补查。
        if cache is not None and project in cache:
            last, previous, state = cache[project]
            if items == previous and time.monotonic() - last < 12:
                states[project] = state
                continue
        pending[project] = items

    if pending:
        refreshed = git_states(pending)
        states.update(refreshed)
        if cache is not None:
            timestamp = time.monotonic()
            for project, items in pending.items():
                cache[project] = (timestamp, items, refreshed[project])
    if cache is not None:
        for key in set(cache) - set(projects):
            del cache[key]
    return found, states, operations


def shared_read(path, limit):
    """预览时让 Windows 上的写入者仍能替换原文件。"""
    if os.name == "nt":
        import ctypes as ct
        import msvcrt

        k = ct.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.restype = ct.c_void_p
        handle = k.CreateFileW(str(path), 0x80000000, 7, None, 3, 0, None)
        if handle == ct.c_void_p(-1).value:
            raise ct.WinError(ct.get_last_error())
        stream = os.fdopen(msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY), "rb")
    else:
        stream = path.open("rb")
    with stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("预览文件过大")
    return data


def git(root, *args, data=b""):
    env = dict(
        {key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
        GIT_OPTIONAL_LOCKS="0",
        GIT_NO_LAZY_FETCH="1",
        GIT_TERMINAL_PROMPT="0",
        GIT_NO_REPLACE_OBJECTS="1",
    )
    executable = shutil.which("git.exe" if os.name == "nt" else "git", path=os.environ.get("PATH", ""))
    if not executable:
        raise ValueError("查看 Git 历史需要安装 Git 并加入 PATH")
    proc = subprocess.run(
        [
            executable,
            "--no-pager",
            "--literal-pathspecs",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.hooksPath=NUL" if os.name == "nt" else "core.hooksPath=/dev/null",
            "--no-optional-locks",
            *args,
        ],
        cwd=root,
        env=env,
        input=data,
        capture_output=True,
        timeout=12,
        creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS,
    )
    if proc.returncode:
        raise ValueError("无法读取 Git 提交，请检查本地仓库和 Git 安装")
    return proc.stdout


def git_states(projects):
    """同一工作树只查一次 Git。按最近的 .git 文件或目录分组，兼容 worktree 和嵌套仓库。"""
    groups = {}
    states = {}
    for project in projects:
        states[project] = ("Git 不可用", {})
        for root in (project, *project.parents):
            if (root / ".git").exists():
                groups.setdefault(root, {})[project] = {}
                break

    for root, changes in groups.items():
        # 从仓库根查询，porcelain v1 -z 的名称始终相对仓库根。只请求待刷新的项目。
        paths = [project.relative_to(root).as_posix() for project in changes]
        try:
            ignored = set()
            raw = git(root, "status", "--porcelain=v1", "--no-renames", "--ignored=matching",
                      "-z", "-uall", "--", *paths)
            for row in raw.split(b"\0"):
                if not row:
                    continue
                path = root / row[3:].decode("utf8")
                if row.startswith(b"!! "):
                    # Git 可能只给出被忽略的上级目录，不能把整个项目标成干净。
                    ignored.add(path)
                    continue
                # 一个文件可以同时属于父项目和内嵌卡带。按路径组件匹配，避免同名前缀串项目。
                for parent in path.parents:
                    if parent in changes:
                        rel = path.relative_to(parent)
                        if IGNORED.isdisjoint(rel.parts) and rel.parts[0] != "build":
                            changes[parent][rel] = row[:2].decode("ascii").strip()
                    if parent == root:
                        break
        except (ValueError, OSError, subprocess.TimeoutExpired):
            continue
        for project, files_changed in changes.items():
            label = f"Git   {len(files_changed)} 项变更" if files_changed else "Git   干净"
            if not files_changed and not ignored.isdisjoint((project, *project.parents)):
                label = "Git   已忽略"
            states[project] = (label, files_changed)
    return states


def committed(project):
    """固定一次 HEAD，只取普通 blob，不运行 checkout、过滤器或 hooks。"""
    root = Path(git(project, "rev-parse", "--show-toplevel").decode("utf8").rstrip("\r\n")).resolve()
    prefix = project.relative_to(root)
    revision = git(root, "rev-parse", "--verify", "HEAD^{commit}").strip().decode("ascii")
    args = ["ls-tree", "-r", "-l", "-z", revision]
    if prefix.parts:
        args.extend(["--", prefix.as_posix()])
    records = git(root, *args)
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
        if (any(key in IGNORED for key in rel.parts) or rel.parts[0] in ("dev", "build")
                or rel.suffix.lower() in NON_ASSETS):
            continue
        reserved = getattr(os.path, "isreserved", lambda s: Path(s).is_reserved())
        if any(part.rstrip(" .") != part or reserved(part) for part in rel.parts):
            raise ValueError("不支持的卡带文件名")
        size = int(length)
        total += size
        if size > 64 * MIB or total > 128 * MIB or len(entries) >= 4096:
            raise ValueError("提交内容超过预览限制")
        entries.append((rel, oid, size))
    if not entries:
        raise ValueError("HEAD 中没有该卡带或文件，未提交的内容只显示变更记录")
    payload = git(root, "cat-file", "--batch", data=b"".join(oid + b"\n" for _, oid, _ in entries))
    stream, blobs = BytesIO(payload), {}
    for rel, oid, size in entries:
        if stream.readline().split() != [oid, b"blob", str(size).encode()]:
            raise ValueError("本地 Git 快照不完整")
        blobs[rel] = stream.read(size)
        if stream.read(1) != b"\n":
            raise ValueError("读取 Git 数据失败")
    return "Git " + revision[:9], blobs


def load_image(data):
    with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as img:
        if img.width * img.height > 12_000_000:
            raise ValueError("预览图像过大")
        return img.convert("RGBA" if "A" in img.getbands() or "transparency" in img.info else "RGB")


def snapshot(use_git, project, temp):
    if use_git:
        revision, blobs = committed(project)
        listing = blobs
    else:
        revision = "工作区"
        listing = {
            rel: stamp
            for rel, stamp in files(project, limit=12000).items()
            if rel.parts[0] != "dev" and rel.suffix.lower() not in NON_ASSETS
        }
        if sum(size for _, size in listing.values()) > 128 * MIB:
            raise ValueError("工作区预览超过 128 MiB")
    cart = temp / "carts" / project.name
    for rel in listing:
        if use_git:
            data = blobs[rel]
        else:
            source = project / rel
            if source.resolve() != source:
                raise ValueError("跳过路径重定向")
            data = shared_read(source, 64 * MIB)
            if signature(source.stat()) != listing[rel]:
                raise ValueError("文件正在变化，稍后重试")
        target = cart / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    if not use_git and any(signature((project / rel).stat()) != stamp for rel, stamp in listing.items()):
        raise ValueError("文件正在变化，稍后重试")
    return cart, revision


def stage_player(temp, runtime):
    for rel in (
        "phosphor-player.exe",
        "theme/font/default/font.ttf",
        "theme/font/default/font-cn.otf",
    ):
        target = temp / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        source = runtime if rel.endswith(".exe") else font_root(runtime)
        target.write_bytes((source / rel).read_bytes())


def play(use_git, project, runtime):
    work = TemporaryDirectory(prefix="phos-play-")
    try:
        temp = Path(work.name)
        cart, revision = snapshot(use_git, project, temp)
        stage_player(temp, runtime)
        process = subprocess.Popen(
            [
                temp / "phosphor-player.exe",
                "--cart",
                cart.relative_to(temp),
                "--offline",
                "--cell",
                "12",
                "--save-dir",
                "saves",
            ],
            cwd=temp,
            creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS,
        )
        return process, work, revision
    except Exception:
        work.cleanup()
        raise


def preview(use_git, project, runtime):
    with TemporaryDirectory(prefix="phos-view-") as work:
        temp = Path(work)
        cart, revision = snapshot(use_git, project, temp)
        stage_player(temp, runtime)
        cmd = [
            temp / "phosphor-player.exe",
            "--cart",
            cart.relative_to(temp),
            "--headless",
            "--offline",
            "--mute",
            "--frames",
            "60",
            "--cell",
            "12",
            "--save-dir",
            "saves",
            "--screenshot",
            "frame.png",
            "--report",
            "state.json",
        ]
        result = subprocess.run(
            cmd,
            cwd=temp,
            capture_output=True,
            timeout=15,
            creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode:
            raise ValueError(result.stderr.decode("utf8", "replace").strip()[:300] or "快照未能运行")
        state = json.loads((temp / "state.json").read_text(encoding="utf8"))
        with Image.open(temp / "frame.png") as img:
            return img.convert("RGB"), state["title"], revision
