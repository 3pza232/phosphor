"""LuaLS stdio 客户端。读写只在工作线程执行，Tk 按请求序号领取最新结果。"""

import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import shutil
import subprocess
import threading

from project_api import declarations


def executable(custom=""):
    if custom:
        path = Path(custom)
        if path.is_absolute() and path.is_file() and path.suffix.lower() == ".exe":
            return path
        return None
    # Windows 的 Mason 提供 .cmd 转发器，直接启动其实际程序，避免经过 shell。
    for folder in os.get_exec_path():
        root = Path(folder.strip('"'))
        if root.is_absolute():
            for path in (root / "lua-language-server.exe",
                         root.parent / "packages/lua-language-server/bin/lua-language-server.exe"):
                if path.is_file():
                    return path
    if os.name != "nt" and (server := shutil.which("lua-language-server")):
        return Path(server)
    return None


def api_index(stub):
    result = {}
    if stub.is_file():
        for name, block in declarations(stub.read_text(encoding="utf-8-sig")):
            owner, _, key = name.rpartition(".")
            if owner and key:
                result.setdefault(owner, {})[key] = block.splitlines()[-1].removeprefix("function ").removesuffix(" end")
    return result


def document_words(source):
    words = dict.fromkeys(re.findall(r"\b[A-Za-z_]\w*\b", source), "文档")
    keywords = "and break do else elseif end false for function if in local nil not or repeat return then true until while"
    words.update(dict.fromkeys(keywords.split(), "Lua"))
    words["phos"] = "PHOSPHOR API"
    return words


def suggestions(index, expression, words):
    owner, _, prefix = expression.replace(":", ".").rpartition(".")
    choices = index.get(owner, {}) if owner else words
    folded = prefix.lower()
    return {key: value for key, value in choices.items()
            if key.lower().startswith(folded) and key != prefix}


def read_message(stream):
    size = 0
    while True:
        line = stream.readline(4096)
        if not line:
            raise EOFError
        if not line.strip():
            break
        if line.lower().startswith(b"content-length:"):
            size = int(line.split(b":", 1)[1])
    if not 0 < size <= 16 * 1024 * 1024:
        raise ValueError("LSP 消息长度异常")
    return json.loads(stream.read(size))


def items(result):
    rows = result.get("items", []) if isinstance(result, dict) else result
    names = {}
    for row in rows or []:
        key = row.get("insertText") or row.get("label", "")
        name = re.match(r"[A-Za-z_]\w*", key)
        if name:
            names[name[0]] = row.get("detail") or row.get("label") or "LuaLS"
    return names


class LuaClient:
    """每个工作区只启动一个服务。关闭时停止子进程，避免慢响应阻塞界面。"""

    def __init__(self, server, project, stub):
        self.server, self.project, self.stub = server, project, stub
        self.queue = Queue()
        self.results = Queue()
        self.closed = threading.Event()
        self.process = None
        self.status = "LuaLS 启动中"
        self.latest = 0
        threading.Thread(target=self._run, daemon=True, name="editor-lsp").start()

    def open(self, version, path, text):
        # 选中文件时就让 LuaLS 解析，首个补全无需再等 didOpen。
        self.latest = version
        self.queue.put((version, path.as_uri(), text, None))

    def complete(self, version, path, text, line, column):
        # LSP 默认位置单位是 UTF-16 码元，不能把 UTF-8 字节数当作列号。
        self.latest = version
        self.queue.put((version, path.as_uri(), text, {"line": line, "character": column}))

    def close(self):
        self.closed.set()
        self.queue.put(None)
        if self.process and self.process.poll() is None:
            try:
                self.process.terminate()
            except OSError:
                pass

    def _reader(self, stream):
        try:
            while not self.closed.is_set():
                self.queue.put(read_message(stream))
        except (OSError, EOFError, ValueError):
            self.queue.put(False)

    def _send(self, **message):
        raw = json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=False).encode("utf8")
        stream = self.process.stdin
        stream.write(f"Content-Length: {len(raw)}\r\n\r\n".encode() + raw)
        stream.flush()

    def _run(self):
        try:
            self.process = subprocess.Popen(
                [str(self.server)], cwd=self.server.parent, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if self.closed.is_set():
                return
            threading.Thread(target=self._reader, args=(self.process.stdout,), daemon=True).start()
            self._session()
        except (OSError, ValueError, EOFError, TypeError, KeyError, Empty):
            self.status = "LuaLS 不可用 · 本地补全"
        finally:
            self.close()
            if self.process:
                self.process.wait()
                self.process.stdin.close()
                self.process.stdout.close()

    def _session(self):
        root = self.project.as_uri()
        settings = dict(runtime={"version": "Lua 5.4"},
                        workspace={"library": [str(self.stub)] if self.stub.is_file() else [],
                                   "checkThirdParty": False, "ignoreDir": [".phosphor", "build", ".git"]},
                        completion={"callSnippet": "Disable", "keywordSnippet": "Disable"})
        self._send(id=0, method="initialize", params={
            "processId": os.getpid(), "rootUri": root,
            "workspaceFolders": [{"uri": root, "name": self.project.name}],
            "capabilities": {"workspace": {"configuration": True},
                             "textDocument": {"completion": {"completionItem": {"snippetSupport": False}}}}})
        ready, current, synced, pending = False, None, None, None
        while not self.closed.is_set():
            msg = self.queue.get(timeout=None if ready else 20)
            if msg is False:
                raise EOFError
            if isinstance(msg, tuple):
                pending = msg
            elif msg and "method" in msg and "id" in msg:
                response = None
                if msg["method"] == "workspace/configuration":
                    response = []
                    for option in msg["params"]["items"]:
                        value = {"Lua": settings}
                        for field in option.get("section", "").split("."):
                            value = value.get(field, {}) if isinstance(value, dict) else None
                        response.append(value)
                self._send(id=msg["id"], result=response)
            elif msg and "method" not in msg and msg.get("id") == 0:
                if "error" in msg:
                    raise ValueError("初始化失败")
                self._send(method="initialized", params={})
                self._send(method="workspace/didChangeConfiguration", params={"settings": {"Lua": settings}})
                self.status, ready = "LuaLS 已连接", True
            elif msg and "method" not in msg and msg.get("id") == self.latest:
                self.results.put((msg["id"], items(msg.get("result"))))
            if not ready or not pending:
                continue
            version, uri, source, position = pending
            if version == self.latest:
                pending = None
                doc = {"uri": uri, "version": version}
                if current != uri:
                    if current:
                        self._send(method="textDocument/didClose", params={"textDocument": {"uri": current}})
                    self._send(method="textDocument/didOpen",
                               params={"textDocument": dict(doc, text=source, languageId="lua")})
                    current = uri
                elif synced != source:
                    self._send(method="textDocument/didChange",
                               params={"textDocument": doc, "contentChanges": [{"text": source}]})
                synced = source
                if position is not None:
                    self._send(id=version, method="textDocument/completion",
                               params={"textDocument": {"uri": uri}, "position": position})
