"""共享 PyInstaller 入口。MCP 的 stdout 只传输协议。"""
import os
import sys
import subprocess

if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    for key in list(os.environ):
        if key.startswith("GIT_"):
            del os.environ[key]
    for stream in (sys.stdout, sys.stderr):
        if stream:
            stream.reconfigure(encoding="utf8")
    try:
        from installed_tools import main
        main()
    except (OSError, ValueError, RuntimeError, ImportError, subprocess.TimeoutExpired) as err:
        raise SystemExit(str(err)) from err
