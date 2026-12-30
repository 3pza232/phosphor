"""Windows 专用的临时测试桌面。窗口照常创建，不切换用户正在使用的桌面。"""

import msvcrt
import os
import subprocess
from uuid import uuid4

import win32con
import win32event
import win32job
import win32process
import win32service


def run(command, log, env, timeout=180):
    # 每项单独持有桌面。只申请创建窗口和枚举所需权限，不申请切换桌面的权限。
    name = "PhosphorTest" + uuid4().hex
    rights = (win32con.DESKTOP_CREATEWINDOW | win32con.DESKTOP_CREATEMENU |
              win32con.DESKTOP_READOBJECTS | win32con.DESKTOP_WRITEOBJECTS | win32con.DESKTOP_ENUMERATE)
    desktop = win32service.CreateDesktop(name, 0, rights, None)
    try:
        return _launch(name, command, log, env, timeout)
    finally:
        desktop.CloseDesktop()


def _launch(name, command, log, env, timeout):
    # 此处只在串行窗口阶段调用。子进程继承测试桌面，超时或中断时连同 Player 一起回收。
    job = win32job.CreateJobObject(None, "")
    try:
        info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
        info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
        start = win32process.STARTUPINFO()
        start.lpDesktop = name
        start.dwFlags = win32con.STARTF_USESTDHANDLES
        with open(os.devnull, "rb") as empty:
            start.hStdInput = msvcrt.get_osfhandle(empty.fileno())
            start.hStdError = start.hStdOutput = msvcrt.get_osfhandle(log.fileno())
            os.set_handle_inheritable(start.hStdInput, True)
            os.set_handle_inheritable(start.hStdOutput, True)
            flags = subprocess.CREATE_NO_WINDOW | win32con.CREATE_SUSPENDED
            process, thread, _, _ = win32process.CreateProcess(
                command[0], subprocess.list2cmdline(command), None, None, True, flags, env, None, start)
        try:
            try:
                win32job.AssignProcessToJobObject(job, process)
                win32process.ResumeThread(thread)
            except BaseException:
                win32process.TerminateProcess(process, 1)
                raise
            if win32event.WaitForSingleObject(process, timeout * 1000) != win32event.WAIT_OBJECT_0:
                raise subprocess.TimeoutExpired(command, timeout)
            return win32process.GetExitCodeProcess(process)
        finally:
            thread.Close()
            process.Close()
    finally:
        job.Close()
