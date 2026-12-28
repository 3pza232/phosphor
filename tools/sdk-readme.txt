PHOSPHOR SDK  ·  Windows x64

准备 Python 3.10+ 和 Git。完整解压到一个共享目录。在该目录运行 PowerShell。

    ./build/phosphor-cli.exe doctor
    python tools/project_sdk.py --project "$HOME" new --id mygame
    Set-Location "$HOME/mygame"
    python dev/phos.py info
    python dev/phos.py check
    python dev/phos.py test
    python dev/phos.py play
    python dev/phos.py pack

doctor 只检查播放器、注解、模板脚本与字体是否可读且非空。迁移 SDK 后可加 --json 核对路径。
已存在的项目请跳过 new。新项目的 AGENTS.md 提供开发入口。游戏项目无需复制 SDK。
用 dev/test.json 定义分段输入和断言。keys 是该步保持按住的键，省略时松开全部键。
frames 是持续帧数，默认 1。expect 对照 phos.observe，支持点分隔路径及从 0 开始的数组下标。
带断言的步骤及最后一步默认截图，capture 可覆盖。上限为 64 步、3600 帧和 12 张截图。
运行结果和存档位于 .phosphor/。失败时检查各步骤 errors。重放时可使用 test --seed 7。

移动项目或 SDK 后，可将环境变量 PHOSPHOR_SDK 设为解压目录的绝对路径。
有多个版本时，按版本号解压到同一父目录下（例如 D:/SDK/1.9.0），把 PHOSPHOR_SDKS 指向父目录。
可选的 dev/sdk.version 只写三段版本号。项目启动器优先使用 PHOSPHOR_SDK，其次按版本选取，最后读取 dev/sdk.local。
旧项目可直接执行 python tools/project_sdk.py --project <项目目录> check。

使用 MCP 时为客户端所用的 Python 安装 python -m pip install "mcp>=1.27,<2"。
让客户端以游戏项目目录为工作目录，使用 python dev/phos.py mcp 作为 stdio 服务命令。
普通检查、验收和打包只用 Python 标准库及随包工具。
可选的画面验收需安装 Pillow。把已确认的 640×360 PNG 保存在 dev/golden/ 中。
在步骤设置 baseline 为文件名（不含扩展名），tolerance 为单通道容差，max_pixels 为差异像素上限。
max_p95_ms 对该步的逻辑帧耗时设上限。普通验收不限制耗时。
本包提供命令行和 MCP，
图形编辑器、Shell 和跨平台导出器单独提供。版本和校验值见 MANIFEST.txt。
