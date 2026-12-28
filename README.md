# PHOSPHOR

PHOSPHOR 是一套用 Lua 制作、调试和分发游戏的工具。你可以在复古游戏机里换卡游玩，也可以把一张卡带导出为独立游戏，或把 C++ 运行库嵌入自己的程序。

一张卡带包含 `manifest.lua`、游戏脚本和资源。它可以在 80×45 字符网格上绘制，也可以混用 RGBA 画布、精灵、文字、粒子和三维投影。主机管理外观、卡带架、输入和存档，卡带负责玩法与画面。

## 玩游戏

解压完整的 Windows 发行包，运行 `phosphor-shell.exe`。用方向键选卡，Enter 启动，Esc 暂停或返回。卡带放在 `carts/`，存档在 `saves/`。[操作与存档](docs/playing.md) · [更换机壳和主题](docs/content-packs.md)

## 开发游戏

从仓库根目录构建 Windows 开发版，直接试玩[折光航道](package/devkit/examples/bankshot/)。

```powershell
cmake --preset dev
cmake --build --preset dev
./build/phosphor-shell.exe --cart package/devkit/examples/bankshot
```

新项目用 `./build/phosphor-shell.exe --new package/carts/mygame` 创建。编辑 `package/carts/` 下的源码，构建会同步到 `build/`。从[潮汐邮差](package/carts/tidepost/)了解回合制规则，从[终末灾兽](package/carts/leviathan/)了解透视绘制。

| 想做什么 | 入口 |
|---|---|
| 编写 Lua 卡带 | [开发指南](docs/devkit.md) · [卡带格式](docs/cart-format.md) · [API 参考](docs/api-reference.md) |
| 观察开发过程 | [PHOSPHOR Builder](docs/devkit.md#builder-观察模式) 首页可旁观开发、试玩与导出 Git 提交。右上角「编辑模式」使用当前源码 |
| 调试与自动验收 | 主机里按反引号实时调参。Agent 可通过[控制通道](docs/agent-interface.md)输入按键、按帧推进和读取玩法状态 |
| 分享游戏 | [Windows EXE、ZIP 或卡带包](docs/devkit.md#导出独立游戏) · [离线网页、试玩广告和 Android 调试 APK](docs/engine/export-targets.md) |
| 接入自己的程序 | [嵌入 `phos::engine`](docs/engine/embedding.md) · [模块划分](docs/engine/architecture.md) |

## 验证与发布

在 `build/` 下运行 `python ../tools/run_checks.py --gui`，加 `--list` 查看检查项目。Web 和 Android 另有[专项验收](docs/engine/export-targets.md)。测试产物放在 `build/tests-out/`。

[性能测量](docs/engine/performance.md) · [引擎文档](docs/engine/README.md) · [发行流程](docs/engine/release.md) · [更新记录](CHANGELOG.md) · [许可证](LICENSE)
