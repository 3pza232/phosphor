# PHOSPHOR 游戏项目

使用 Windows 安装版时，在项目根目录用 phosphor-cli project 替代下文的 python dev/phos.py，无需 Python。若未加入 PATH，使用安装目录 cli 下的绝对路径。执行 phosphor-cli project config --format codex 或 --format claude 查看当前项目的 MCP 配置。由开发者核对并授权。安装版内置 Pillow 和 MCP。下面的 Python 与依赖说明适用于便携 SDK。

项目根目录就是卡带。先读 manifest.lua、main.lua。用 python dev/phos.py info --query gfx 列出接口，再用 --query gfx.canvas 或 --query Canvas:blit 取单条注解。MCP 的 api_reference 支持同样的查询。规则、显示和输入分离。让 phos.observe 返回可断言的局面、目标和结果。不要改动共享 SDK。

SDK 搬迁后先运行 python dev/phos.py info，按提示检查生效的路径配置。修复后用同一命令核对注解路径，再重启 MCP。如果客户端直接引用了旧的 SDK 脚本绝对路径，还需更新客户端配置。

- python dev/phos.py info --environment 确认实际注解路径与工具构建。info --query 可重复最多 8 次，一次查多个接口
- python dev/phos.py check 静态检查
- python dev/phos.py preview --frames 90 --keys right a 离线按键并返回截图和状态
- python dev/phos.py test --dry-run 先预检，不启动 Player。timeline 列出每步起止帧和键的按下、保持及释放，--brief 省略此项。计划文件最多 256 KiB，每局 1..64 步、3600 帧、12 张截图，每步最多 8 个键和 32 条状态断言。非空 expect 和末步默认截图。普通断言可用 capture=false 保留检查，baseline 必须截图。连续按同一键需插入松开步骤才能再次触发 pressed
- python dev/phos.py test --brief 按 dev/test.json 在同一局内分段检查状态。修改玩法后同步更新测试。每步 keys 表示持续按住的键，省略即全部松开。frames 默认 1。expect 按 phos.observe 路径断言，失败查看对应步骤的 errors 与截图
- 画面验收可用 baseline 指定 dev/golden/ 下已确认的 PNG 文件名（不含扩展名，需要 Pillow）。不可自动改写基线。max_p95_ms 可选，先在稳定环境下测量
- python dev/phos.py play 启动独立窗口
- python dev/phos.py pack 打包单卡
- python dev/phos.py mcp 启动可选的 stdio MCP，工具包括 check_cart、preview_cart、test_cart、pack_cart 和 api_reference

仅回放时 outcome=replay_only，未检查玩法。需要断言可加 --require-checks。MCP 可用 test_cart(dry_run=true) 预检。使用 MCP 优先 test_cart(brief=true)，省略 steps 复用 dev/test.json。只需状态时用 preview_cart(image=false)。失败先看 errors，按需读 report 指向的完整 JSON 和截图。

preview 的按键按顺序从第一帧开始，每键按下一帧，松开一帧。按玩法调整输入并检查 debug 状态。预览和存档隔离在 .phosphor/。打包与各平台导出位于项目 build/ 下，避免在此存放源码和素材。不要提交该目录或 dev/sdk.local。更换机器后设置 PHOSPHOR_SDK 指向解压后的 SDK 或共享源码根目录。使用 MCP 时需为共享 Python 安装 mcp 1.x。普通命令只用 Python 标准库。
