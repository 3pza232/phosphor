"""CLI 和 MCP 共用的只读查询。直接读取当前 SDK 的 LuaLS 注解，不维护另一份接口索引。"""

from pathlib import Path
import re


def declarations(source: str):
    """逐项保留函数的完整注解。类成员独立索引，避免把相邻成员误作参数。"""
    owner = ""
    notes = []
    for line in source.splitlines():
        if line.startswith("---@class "):
            owner = line.split()[1].rstrip(":")
            yield owner, "\n".join([*notes, line])
        elif line.startswith("---@field ") and owner:
            field = line.split()[1].rstrip("?")
            yield f"{owner}.{field}", f"---@class {owner}\n{line}"
        elif line.startswith("---@alias "):
            yield line.split()[1], line
        elif match := re.match(r"function (phos\.[\w.]+)\(", line):
            yield match[1], "\n".join([*notes, line])
        elif line.startswith("---"):
            notes.append(line)
            continue
        notes.clear()


def reference(path: Path, query: str) -> str:
    """精确函数和成员返回单条定义。模块、类型及关键字查询返回可继续检索的名称列表。"""
    key = query.strip().removesuffix("()").replace(":", ".").removeprefix("phos.")
    if not key:
        raise ValueError("请输入函数名、类型名或关键词")
    entries = list(declarations(path.read_text(encoding="utf8")))
    name = "phos." + key
    for symbol, definition in entries:
        if symbol == name and not definition.splitlines()[-1].startswith("---@class "):
            return definition

    members = [symbol for symbol, _ in entries if symbol.startswith(name + ".")]
    if members:
        hits = members
    else:
        word = key.casefold()
        hits = [symbol for symbol, _ in entries if word in symbol.casefold()]
        if not hits:
            hits = [symbol for symbol, block in entries if word in block.casefold()]
    if not hits:
        return "没有匹配的接口，请缩短关键词或用 info 查看注解路径。"
    if len(hits) == 1:
        return next(block for symbol, block in entries if symbol == hits[0])
    limit = 32
    hint = f"共 {len(hits)} 项，使用完整名称查询签名"
    if len(hits) > limit:
        hint += f"（仅显示前 {limit} 项，请缩小范围）"
    return "\n".join([hint, *hits[:limit]])
