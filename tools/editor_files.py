"""地图和文本共用写回。保留并发替换中被换下的版本，冲突时两份内容都可恢复。"""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4


def same_contents(path, original):
    with path.open("rb") as stream:
        return stream.read(len(original) + 1) == original


def replace_windows(path, staged, backup):
    import ctypes as ct
    from ctypes import wintypes as w

    replace = ct.WinDLL("kernel32", use_last_error=True).ReplaceFileW
    replace.argtypes = [w.LPCWSTR, w.LPCWSTR, w.LPCWSTR, w.DWORD, w.LPVOID, w.LPVOID]
    replace.restype = w.BOOL
    if not replace(str(path), str(staged), str(backup), 0, None, None):
        raise ct.WinError(ct.get_last_error())


def save_file(project, path, original, data):
    """original 为打开时的字节；None 表示只允许新建。"""
    project = project.resolve()
    if project not in path.parents or path.resolve() != path:
        raise ValueError("文件路径已改变，请重新打开")
    work = project / ".phosphor" / "recovery"
    if work.resolve() != work:
        raise ValueError("恢复目录被重定向")
    work.mkdir(parents=True, exist_ok=True)
    backup = work / (uuid4().hex + path.suffix)
    with NamedTemporaryFile(dir=work, delete=False) as file:
        staged = Path(file.name)
        try:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        except OSError:
            file.close()
            staged.unlink(missing_ok=True)
            raise
    try:
        if original is None:
            if os.name == "nt":
                staged.rename(path)
            else:
                os.link(staged, path)
            return
        if path.resolve() != path or not same_contents(path, original):
            raise ValueError("文件在外部已改变，未覆盖。请先保留草稿，再重新打开。")
        if os.name == "nt":
            replace_windows(path, staged, backup)
        else:
            os.link(path, backup)
            os.replace(staged, path)
        if not same_contents(backup, original):
            raise ValueError(f"保存时又发生外部修改。当前文件已更新，外部版本保留在\n{backup}")
        backup.unlink()
    except OSError as error:
        if backup.exists():
            raise OSError(f"{error}\n原文件保留在 {backup}") from error
        raise
    finally:
        staged.unlink(missing_ok=True)
