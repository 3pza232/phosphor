# PHOSPHOR 游戏项目

项目根目录就是卡带。先读 manifest.lua、main.lua，用 python dev/phos.py info 定位共享 Lua 接口注解。规则、显示和输入分离。让 phos.observe 返回可断言的局面、目标和结果。不要改动共享 SDK。

- python dev/phos.py check 静态检查
- python dev/phos.py preview --frames 90 --keys right a 离线按键并返回截图和状态
- python dev/phos.py play 启动独立窗口
- python dev/phos.py pack 打包单卡
- python dev/phos.py mcp 启动可选的 stdio MCP，四个工具分别检查、预览、打包和查询 API

按键按顺序从第一帧开始，每键按下一帧，松开一帧。按玩法调整输入并检查 debug 状态。输出和存档隔离在 .phosphor/。不要提交该目录或 dev/sdk.local。更换机器后设置 PHOSPHOR_SDK 指向共享源码根目录。使用 MCP 时需为共享 Python 安装 mcp 1.x。普通命令只用 Python 标准库。
