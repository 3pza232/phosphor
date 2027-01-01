"""MCP 仅适配请求与返回格式。执行、断言和报告由 CLI 与 MCP 共用。"""

import json
import os
from pathlib import Path

from product_paths import INSTALLED
from project_api import references
from project_scenario import read_plan, summary


def serve(project):
    try:
        from mcp.server.fastmcp import FastMCP, Image
    except ImportError as error:
        if INSTALLED:
            raise RuntimeError(f"MCP 运行依赖缺失，请重新运行 Setup 修复。{error}") from error
        raise RuntimeError(
            '请在共享 Python 环境安装 MCP SDK，运行 python -m pip install "mcp>=1.27,<2"'
        ) from error
    # 解析 FastMCP 的 lifespan 前向引用，再让 pydantic-settings 读取环境。
    from mcp.server.fastmcp.server import Settings
    Settings.model_rebuild()
    server = FastMCP("PHOSPHOR")

    @server.tool()
    def check_cart() -> dict:
        """静态校验当前卡带并返回带行号的错误与警告。"""
        return project.check()

    @server.tool()
    def preview_cart(frames: int = 60, keys: list[str] | None = None, lang: str = "zh", image: bool = True):
        """离线预览，依次按下再松开各键。只看状态时传 image=false 跳过截图。"""
        state = project.preview(frames, keys or [], lang, image=image)
        text = json.dumps(state, ensure_ascii=False, separators=(",", ":"))
        return [text, Image(path=state["screenshot"])] if image else [text]

    @server.tool()
    def test_cart(steps: list[dict] | None = None, seed: int = 1, lang: str = "zh",
                  brief: bool = False, dry_run: bool = False):
        """同局验收。dry_run=true 只预检计划和截图预算，不生成回放。outcome=replay_only 代表没有检查。省略 steps 读取 dev/test.json，建议 brief=true 只返回结论、前五处错误和报告路径。
        每步 frames 默认 1，keys 是该段持续按住的键，省略表示松开全部键。
        expect 是 phos.observe 的路径和值，如 {"score":1,"player.hp":3}。带断言的步骤和末步
        默认截图，可用 capture 覆盖。baseline 为 dev/golden 下的 PNG 名（不含扩展名），tolerance 和
        max_pixels 指定 RGB 通道容差和差异像素上限。max_p95_ms 可指定逻辑步耗时上限。
        最多 64 步、3600 帧、12 张截图。检查返回的 ok 和各步 errors。
        """
        if steps is None:
            steps = read_plan(project.root)
        if dry_run:
            from project_sdk import preflight
            plan = preflight(steps, seed, lang)
            if brief:
                plan.pop("timeline")
            return [json.dumps(plan, ensure_ascii=False)]
        trace = project.scenario(steps, seed, lang)
        if brief:
            return [json.dumps(summary(trace), ensure_ascii=False, separators=(",", ":"))]
        images = []
        for row in trace["steps"]:
            if "screenshot" in row:
                frame = Path(row["screenshot"])
                images.append(Image(path=str(frame)))
                if row.get("visual", {}).get("changed", 0) > row.get("visual", {}).get("max_pixels", 0):
                    images.append(Image(path=str(frame.with_suffix(".diff.png"))))
        return [json.dumps(trace, ensure_ascii=False, separators=(",", ":")), *images]

    @server.tool()
    def pack_cart() -> dict:
        """打包当前项目到 build/phos 下的独立子目录，不覆盖已有文件。"""
        return project.pack()

    @server.tool()
    def api_reference(query: str | list[str]) -> str:
        """查询 Lua 接口。可传一个关键词或最多 8 个查询组成的数组。gfx.canvas 或 Canvas:blit 取签名和注解，gfx 或关键词列出相关名称。"""
        return references(project.api, [query] if isinstance(query, str) else query)

    if not INSTALLED:
        return server.run(transport="stdio")

    # MCP 1.x 的临时 TextIOWrapper 会关闭底层管道。让冻结启动器仍能刷新原标准流。
    import sys
    out = sys.stdout
    try:
        with os.fdopen(os.dup(out.fileno()), "w", encoding="utf8") as stream:
            sys.stdout = stream
            server.run(transport="stdio")
    finally:
        sys.stdout = out
