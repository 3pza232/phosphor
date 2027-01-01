# Windows 维护、安装与迁移

玩家和游戏作者请看[安装版指南](../devkit.md#发行包开发)。维护者的打包命令见[发行流程](release.md)。

## 源码维护者环境

日常构建使用仓库根的 `build/`。完整工具环境可在 Windows x64、带 Tk 的 Python 3.14 中单独创建。下列 PowerShell 命令不需要激活脚本。

```powershell
python -m venv build/venv
$py = (Resolve-Path build/venv/Scripts/python.exe).Path
& $py -m pip install -r tools/requirements-dev.txt
& $py -m pip check
& $py tools/check_docs.py
```

[依赖清单](../../tools/requirements-dev.txt) 固定本机验证过的直接依赖版本，不锁定传递依赖。供仓库维护者使用。普通独立游戏项目无需安装这一整套工具。源码版和便携 SDK 建项另需 Git。CMake、Ninja、MinGW-w64、浏览器和各平台工具链不由 pip 提供。无头 CI 的 SDK 验收还需 MCP。静态检查可另用 Ruff。

| 工作 | Python 依赖 |
|---|---|
| 运行源码版 Editor、图片回归、验收画面对照 | Pillow，Editor 还使用 Tk 与 Send2Trash |
| 在 Windows 临时桌面运行窗口检查 | pywin32 |
| 生成 Editor EXE、裁剪 Web 字体 | PyInstaller、fonttools |
| Python MCP 服务与协议自测 | mcp |
| 浏览器验收 | playwright 和本机浏览器 |

不要在源码中引用 `build/tests-out/` 下临时安装的模块。当前[导出工具链](export-targets.md)和[独立项目](../devkit.md#独立项目与-mcp)均有单独的准备步骤。安装版随附 Python 运行环境及建项所用的 Dulwich。

## 安装位置与写入范围

- Inno Setup 7.1.1 x64 默认安装到 `%LOCALAPPDATA%\Programs\PHOSPHOR`。安装器按当前用户登记卸载信息。相同 AppId 的原位安装复用卸载记录。更换位置先卸载，再安装。不要手动移动正在使用的安装树。
- 用户数据根为 `%LOCALAPPDATA%\PHOSPHOR`。`shell/` 保存个人内容、存档、设置、最近记录与截图，`player/` 保存独立播放器的默认存档与截图。Editor 继续使用 `projects.sqlite`。Android 调试证书写 `android/`。游戏默认导出到[项目根目录下的 build](../devkit.md#导出位置与小游戏)。
- `bin/install.ini` 以 UTF-16 登记安装根、SDK 和版本。`bin/phosphor-mcp.exe` 始终读取此文件，按原始命令行转发 stdio。项目搬迁需要更新配置中的项目路径。`PHOSPHOR_SDK`、多版本目录与 `dev/sdk.local` 的显式指定优先于默认发现。
- 用户选择 PATH 时仅追加 CLI 目录。卸载依据登记只移除安装器新增的项。安装和卸载不改 Agent 全局配置。卸载依赖 Inno 文件记录，禁止针对安装目录或个人目录使用递归删除。
- 主机按个人内容和出厂内容合并扫描。`--root` 选择内容根，`--config`、`--save-dir` 和 `--recent` 可单独提供。便携 SDK 与开发构建保留自己的目录约定。独立导出游戏读取嵌入资源或游戏自身目录。
- 用户项目可放在任意可写目录。安装器管理的同名文件会由修复恢复，请优先把开发项目放在独立目录中。只在项目上明确执行 `repair --apply` 或旧目录上执行 `migrate --apply` 时改动相关文件，预览与回退方式见开发指南。

## 隔离验证

`install_smoke.py` 从含中文和空格的工作目录运行程序。子进程仅获得系统目录 PATH，调试 APK 验收额外开放 Android SDK 与 JDK。用系统 Git 独立核对生成的提交及工作树。安装过程前后对照实际用户环境和 PHOSPHOR 登记。

`setup_smoke.py` 为每次运行建立临时用户目录及标记，使用同一个 Setup 的隔离模式和测试 AppId。控制面板登记关闭，快捷方式重定向，PATH 用 UTF-16 测试文件模拟。验证实际解包、文件摘要、修复、同址覆盖、卸载、跨卷重装、MCP 重连及独立游戏。真实 PATH、开始菜单与控制面板的系统集成仍需在专用 Windows 用户或虚拟机验收。默认用同一 AppId 的小型旧版样本验证升级；发行时可用 `--upgrade-from` 指定旧版正式安装程序。1.9.0 ZIP 走用户数据迁移。

同址升级依据旧清单判定可替换路径。2.0.1 起安装登记保留清单 SHA-256，发现摘要不匹配、清单缺失或无法解析时中止。2.0.0 没有登记摘要，只能检查清单结构和核心路径。请先备份个人内容并使用原卸载入口，再重新安装。摘要用于发现损坏，不能证明发布者身份。

从 2.1.0 起，成功升级后，安装程序仅尝试清理五个改名的旧文件，包括 Player、Web 的 JS 与 Wasm 和两个 Android 运行库。路径固定，必须在旧清单中登记且文件摘要仍一致。修改过的文件、重定向路径和无法移除的文件会保留。升级前请关闭旧版程序并备份个人修改。
