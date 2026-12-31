# PHOSPHOR

PHOSPHOR 用 Lua 制作和分发游戏。**Shell** 提供换卡、机壳和系统菜单，**Engine** 提供可嵌入的 C++ 运行库，**卡带**保存玩法和资源，**Editor** 管理项目、预览、试玩与导出。Agent 可以直接使用共享 SDK，开发时可关闭两个图形程序。

## 玩游戏

运行 `PHOSPHOR-Setup-2.1.0-x64.exe`，从开始菜单打开 PHOSPHOR Shell。从源码构建后运行 `build/phosphor-shell.exe`。用方向键选卡，Enter 启动，Esc 暂停或返回。安装版的个人卡带和存档分别在 `%LOCALAPPDATA%\PHOSPHOR\shell` 下的 `carts/` 与 `saves/`。[操作与存档](docs/playing.md) · [更换机壳和主题](docs/content-packs.md)

## 开发游戏

Setup 包含 Editor、CLI、Player、共享 SDK、MCP 和跨平台导出运行库。新建项目不需要系统 Git 或 Python。安装后从[发行包开发](docs/devkit.md#发行包开发)开始。以下命令供源码仓库或独立 SDK 用户使用。准备 Git、Python 3.10+ 和一个已有的项目父目录，以下示例用当前用户目录。

```powershell
cmake --preset dev
cmake --build build --target phosphor-sdk
python tools/project_sdk.py --project "$HOME" new --id mygame
Set-Location "$HOME/mygame"
python dev/phos.py preview --frames 90 --keys right a
python dev/phos.py test
```

使用[便携 SDK](docs/devkit.md#制作便携-sdk) 时，解压后可跳过两条 CMake 命令。也可以在 [Editor](docs/devkit.md#phosphor-editor) 中选择目录新建或导入项目。要同时构建 Shell 和测试程序，请在仓库根目录运行 `cmake --build --preset dev`。

| 想做什么 | 入口 |
|---|---|
| 编写 Lua 卡带 | [开发指南](docs/devkit.md) · [卡带格式](docs/cart-format.md) · [API 参考](docs/api-reference.md) |
| 与 Agent 协作 | [独立项目与 MCP](docs/devkit.md#独立项目与-mcp) · [分段试玩与自动验收](docs/devkit.md#分段试玩与自动验收) · [Editor 项目库、文件树与媒体预览](docs/devkit.md#phosphor-editor) |
| 调试与自动验收 | 主机里按反引号实时调参。Agent 可通过[控制通道](docs/agent-interface.md)输入按键、按帧推进和读取玩法状态 |
| 分享游戏 | [Windows EXE、ZIP 或卡带包](docs/devkit.md#导出独立游戏) · [离线网页、试玩广告和 Android 调试 APK](docs/engine/export-targets.md) · [微信与抖音小游戏](docs/devkit.md#导出位置与小游戏) |
| 接入自己的程序 | [嵌入 `phos::engine`](docs/engine/embedding.md) · [模块划分](docs/engine/architecture.md) |

## 验证与发布

在 `build/` 下用 `python ../tools/run_checks.py --quick` 做日常快速检查，去掉 `--quick` 跑全部无头检查。Windows 维护环境下用 `--background` 加测 Editor 和 GL 窗口，窗口只出现在临时测试桌面。需要亲自看窗口时用 `--gui`。参见[选测和日志](docs/engine/release.md#开发验证)及 [Web 和 Android 专项验收](docs/engine/export-targets.md)。

[性能测量](docs/engine/performance.md) · [引擎文档](docs/engine/README.md) · [发行流程](docs/engine/release.md) · [更新记录](CHANGELOG.md) · [许可证](LICENSE)
