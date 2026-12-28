# Windows 开发环境与安装迁移清单

此页记录 1.9 源码的路径依赖和下一代 Setup 的验收目标。当前发布流程仍见[发行说明](release.md)。此清单没有改变安装位置、注册表、PATH 或用户数据。

## 源码维护者环境

日常构建使用仓库根的 `build/`。完整工具环境可在 Windows x64、带 Tk 的 Python 3.14 中单独创建。下列 PowerShell 命令不需要激活脚本。

```powershell
python -m venv build/venv
$py = (Resolve-Path build/venv/Scripts/python.exe).Path
& $py -m pip install -r tools/requirements-dev.txt
& $py -m pip check
& $py tools/check_docs.py
```

[依赖清单](../../tools/requirements-dev.txt) 固定本机验证过的直接依赖版本，不锁定传递依赖。仅用于维护仓库。普通独立游戏项目无需安装这一整套工具。新建项目另需 Git。CMake、Ninja、MinGW-w64、浏览器和各平台工具链不由 pip 提供。只跑无头 CI 时按现有工作流准备 Pillow 即可。静态检查可另用 Ruff。

| 工作 | Python 依赖 |
|---|---|
| 运行源码版 Editor、图片回归、验收画面对照 | Pillow，Editor 还使用 Tk 与 Send2Trash |
| 生成 Editor EXE、裁剪 Web 字体 | PyInstaller、fonttools |
| Python MCP 服务与协议自测 | mcp |
| 浏览器验收 | playwright 和本机浏览器 |

不要在源码中引用 `build/tests-out/` 下临时安装的模块。当前[导出工具链](export-targets.md)和[独立项目](../devkit.md#独立项目与-mcp)均有单独的准备步骤。以上环境不是未来安装版的用户前置条件。

## 迁移前逐项核对

| 入口 | 1.9 实际依赖 | Setup 要解决的问题 |
|---|---|---|
| [Shell](../../src/main.cpp) | 运行内容根可由 `--root` 指定，另有当前目录和程序位置的回退逻辑。建卡和 API 检查还要找 devkit | 分开只读出厂内容与玩家新增卡带、主题、Mod。保留显式配置、存档、最近记录和测试隔离参数 |
| [CLI](../../src/cli/main.cpp) | `--new` 查找 EXE 旁的 `devkit/template` | 显式定位共享模板。相对项目路径仍以命令调用者为准。CLI 创建卡带与 SDK 创建带 Git 的开发项目是两种操作 |
| [Player](../../src/player/main.cpp) | 显式参数先解析为路径，再切换至 EXE 目录。普通模式读取 `theme/font/default`。单文件游戏使用嵌入资源 | 区分安装内的预览运行时和用户导出的独立游戏。不要让独立游戏依赖本机安装 |
| [项目 SDK](../../tools/project_sdk.py) | 从脚本或冻结程序位置推导 SDK，使用 `build/` 下的 CLI、Player 和 Lua 注解，另读 `tools/project/` 模板 | 分开解析 SDK 根、二进制目录、模板和注解。新建时保留初始 Git 提交和不入库的本机配置 |
| [项目启动脚本](../../tools/project/dev/phos.py) | 先查 `PHOSPHOR_SDK`，再查 `PHOSPHOR_SDKS/<指定版本>`，最后查 `dev/sdk.local` | 已有项目内的启动脚本是副本。不要假定更新安装目录会更新所有项目。提供显式迁移、错误提示和修复路径 |
| [Editor](../../tools/editor.py) | 项目库在 `%LOCALAPPDATA%/PHOSPHOR/projects.sqlite`。预览走打包快照，创建交给 SDK，复制 MCP 配置查找 Python 脚本。部分工作目录仍取自 BUILD | 保留已有项目库。展示项目要求、SDK 与实际预览版本。临时输出移到可写目录，核对导出和项目删除的路径保护 |
| [窗口观察](../../tools/editor_mirror.py) | 用同一构建目录下的 Shell 和 Player 路径识别窗口 | 多目录安装后仍按允许的完整路径识别，不扩大到任意同名窗口 |
| [Windows 导出](../../tools/export_game.py) | CLI、Player、默认图标、字体、LICENSE，并从 extern 下的许可文件和源头文件拼接第三方声明 | 构建期生成可随包分发的声明。导出及临时工作不能写入受保护安装目录 |
| [Web 导出](../../tools/export_web.py) | 构建目录下的 Web 运行库、`tools/web_player.html`、字体和许可 | 安装时带齐对应资源，保留离线与横竖屏测试。提示缺失的可选组件 |
| [Android 导出](../../tools/export_android.py) | 两种 ABI 的运行库、Java 入口、图标、许可、外部 Android SDK 与 JDK。调试签名位于构建目录 | 明确工具链检测和用户密钥位置。禁止把开发机私钥装入公共包。调试 APK 不代表正式商店发布 |

实测将 CLI、Player 单独放入含中文和空格的临时目录，从另一目录启动。CLI 缺少模板时建卡退出 2，补齐同目录模板后成功。Player 缺少字体时退出 1，补齐字体后能运行新卡并在调用目录输出报告。由此可见，单纯移动 EXE 会影响现有行为。

## 安装验收顺序

1. 先在 `build/` 内按白名单组装独立目录。从无源码的工作目录启动，检查工具查找、许可和版本，避免开发机的 PATH 或 Python 掩盖缺件。
2. 从 Editor 和命令行分别新建项目。核对 Git、模板、项目说明、验收和打包。从项目级 stdio MCP 实际执行五个工具。关闭 Editor 和 Shell 后重复测试。
3. 验证默认路径、中文空格路径、只读程序目录和不同工作目录。区分用户项目、每用户数据、临时输出与安装器拥有的文件。个人文件即使在安装目录内也不得递归删除。
4. 在隔离环境中测试首次安装、原位升级、修复、换址重装和卸载。对照存档、配置、项目库、项目 Git 历史、用户资源和非安装器管理文件的摘要。旧 ZIP 导入保留原件。
5. 验证宿主配置中的启动命令在迁移后仍可解析。失效的绝对路径无法启动 MCP 自己报错，需要外部诊断或稳定启动器。不要自动修改已有的全局 Agent 配置。
6. 从安装环境导出独立游戏，移到另一目录后验证。按已安装组件分别检查 Web、Playable 和 Android。记录未覆盖的外部工具、设备和广告平台。
