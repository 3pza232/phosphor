"""以 Windows DWM 缩略图显示已存在的游戏窗口。没有输入转发或屏幕录制。"""

import ctypes as ct
from ctypes import wintypes as w
from pathlib import Path

from project_sdk import player_token


class Properties(ct.Structure):
    _fields_ = [("flags", w.DWORD), ("dest", w.RECT), ("src", w.RECT),
                ("alpha", w.BYTE), ("visible", w.BOOL), ("client", w.BOOL)]


class Mirror:
    def __init__(self, build, shell=None):
        self.allowed = {(shell or build) / "phosphor-shell.exe", build / "phosphor-player.exe"}
        self.thumb = self.source = None
        self.name = ""
        self.dwm = ct.WinDLL("dwmapi")
        self.user = ct.WinDLL("user32")
        self.kernel = ct.WinDLL("kernel32")
        self.kernel.OpenProcess.restype = w.HANDLE
        self.user.GetAncestor.restype = w.HWND

    def find(self, target=None):
        candidates = []

        @ct.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        def check(hwnd, unused):
            hwnd = w.HWND(hwnd)
            if not self.user.IsWindowVisible(hwnd):
                return True
            kind = ct.create_unicode_buffer(64)
            self.user.GetClassNameW(hwnd, kind, len(kind))
            if kind.value != "GLFW30":
                return True
            pid = w.DWORD()
            self.user.GetWindowThreadProcessId(hwnd, ct.byref(pid))
            if target and target != player_token(pid.value):
                return True
            proc = self.kernel.OpenProcess(0x1000, False, pid)
            if proc:
                try:
                    buf, size = ct.create_unicode_buffer(32768), w.DWORD(32768)
                    if self.kernel.QueryFullProcessImageNameW(w.HANDLE(proc), 0, buf, ct.byref(size)):
                        path = Path(buf.value)
                        if path in self.allowed and (not target or path.name == "phosphor-player.exe"):
                            candidates.append((hwnd, path.name, pid.value))
                finally:
                    self.kernel.CloseHandle(w.HANDLE(proc))
            return True

        self.user.EnumWindows(check, 0)
        return candidates

    def connect(self, canvas, target=None):
        if not target and self.thumb and self.user.IsWindow(self.source):
            return True
        candidates = self.find(target)
        if target and self.thumb and any(hwnd.value == self.source.value for hwnd, _, _ in candidates):
            return True
        self.close()
        for hwnd, name, pid in candidates:
            dest = self.user.GetAncestor(w.HWND(canvas.winfo_id()), 2)
            token = w.HANDLE()
            if self.dwm.DwmRegisterThumbnail(w.HWND(dest), hwnd, ct.byref(token)) == 0:
                self.thumb, self.source = token, hwnd
                self.dest, self.name = w.HWND(dest), f"{name}   /   PID {pid}"
                return True
        return False

    def position(self, canvas):
        if not self.thumb:
            return
        src, dest = w.RECT(), w.RECT()
        hwnd = w.HWND(canvas.winfo_id())
        if not canvas.winfo_ismapped() or not self.user.GetClientRect(self.source, ct.byref(src)):
            self.close()
            return
        self.user.GetClientRect(hwnd, ct.byref(dest))
        width, height = dest.right, dest.bottom
        scale = min(width/max(1,src.right), height/max(1,src.bottom))
        x, y = round((width-src.right*scale)/2), round((height-src.bottom*scale)/2)
        dest = w.RECT(x,y,width-x,height-y)
        self.user.MapWindowPoints(hwnd, self.dest, ct.byref(dest), 2)
        props = Properties(1 | 8 | 16, dest, src, 255, True, True)
        if self.dwm.DwmUpdateThumbnailProperties(self.thumb, ct.byref(props)) != 0:
            self.close()

    def close(self):
        if self.thumb:
            self.dwm.DwmUnregisterThumbnail(self.thumb)
        self.thumb = self.source = None
