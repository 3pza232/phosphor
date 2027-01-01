"""CLI 和 MCP 共用的只读查询。直接读取当前 SDK 的 LuaLS 注解，不维护另一份接口索引。"""

from difflib import get_close_matches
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


def references(path: Path, queries: list[str]) -> str:
    if not 1 <= len(queries) <= 8 or any(len(q) > 128 for q in queries):
        raise ValueError("支持 1..8 条查询，每条最多 128 个字符")
    entries = dict(declarations(path.read_text(encoding="utf8")))
    if len(queries) == 1:
        return lookup(entries, queries[0])
    return "\n\n".join(f"[{q}]\n{lookup(entries, q)}" for q in queries)


def reference(path: Path, query: str) -> str:
    return references(path, [query])


def lookup(entries, query):
    """精确函数和成员返回单条定义。模块、类型及关键字查询返回可继续检索的名称列表。"""
    key = query.strip().removesuffix("()").replace(":", ".").removeprefix("phos.")
    if not key:
        raise ValueError("请输入函数名、类型名或关键词")
    name = "phos." + key
    block = entries.get(name)
    if block and not block.splitlines()[-1].startswith("---@class "):
        if name == "phos.Canvas.present" and "phos.layer.create" in entries:
            return block + "\n---另查 phos.layer.create 创建目标图层"
        return block

    members = [s for s in entries if s.startswith(name + ".")]
    reason = "成员"
    if members:
        hits = members
    else:
        word = key.casefold()
        modules = {s.rsplit(".", 1)[0] for s in entries if s.count(".") >= 2}
        aliases = {"画布": ["gfx.canvas", "Canvas", "Canvas.present", "layer.create"],
                   "图层": ["layer", "layer.create", "Canvas.present"]}
        related = ["phos." + s for s in aliases.get(word, []) if "phos." + s in entries]
        if related:
            return "常用入口（可继续查询）\n" + "\n".join(related)
        reason = "名称匹配"
        hits = [s for s in entries if word in s.removeprefix("phos.").casefold().split(".")]
        if not hits and word.endswith("s") and name[:-1] in modules:
            return "建议查询 " + name[:-1] + "\n" + lookup(entries, key[:-1])
        if not hits:
            hits = [s for s in entries if word in s.casefold()]
        if not hits and "." in key:
            prefix, _, member = name.rpartition(".")
            choices = [s.rpartition(".")[2] for s in entries if s.rpartition(".")[0] == prefix]
            near = [prefix + "." + s for s in get_close_matches(member, choices, n=3, cutoff=0.7)]
            if near:
                return "未找到精确名称，建议查询\n" + "\n".join(near)
        if not hits:
            reason = "注解匹配"
            hits = [s for s, block in entries.items() if word in block.casefold()]
    if not hits:
        return "没有匹配的接口，请缩短关键词或用 info 查看注解路径。"
    if len(hits) == 1:
        return f"{reason} · {hits[0]}\n{entries[hits[0]]}"
    limit = 32
    hint = f"{reason} · 共 {len(hits)} 项，使用完整名称查询签名"
    if len(hits) > limit:
        hint += f"（仅显示前 {limit} 项，可查 {hits[0]}）"
    return "\n".join([hint, *hits[:limit]])
