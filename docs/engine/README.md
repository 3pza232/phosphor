# PHOSPHOR 引擎文档

> **本目录不随发行包发布。** 构建只同步 `docs/` 里的**发行文档**，本目录被排除
> （见 `tools/sync_package.cmake` 的防线）。只有要读 / 改 `src/` 的 C++ 源码时才需要这里。

这里维护当前架构、开发规范和可重复执行的验证流程。日常协作见[仓库规范](../../AGENTS.md)，版本变化见[更新记录](../../CHANGELOG.md)。

| 想知道什么 | 看哪里 |
|---|---|
| 将单卡带运行库接入 C++ 程序 | [embedding.md](embedding.md) |
| 卡带帧预算、内存与独立窗口计时 | [performance.md](performance.md) |
| Web、试玩广告和 Android APK的构建与验收 | [export-targets.md](export-targets.md) |
| 微信、抖音小游戏的工程导出与 Bankshot 验收 | [mini-games.md](mini-games.md) |
| 分层、目录职责、依赖方向 | [architecture.md](architecture.md) |
| 代码风格与命名约定 | [code-style.md](code-style.md) |
| 绘制模型（格 / 半格 / 叠加 / 底色） | [drawing.md](drawing.md) |
| 图层系统（合成、排序、按层读） | [layers.md](layers.md) |
| 联机实现（传输、发现、线程模型） | [networking.md](networking.md) |
| Windows 维护者依赖、安装路径与迁移验收清单 | [installation.md](installation.md) |
| 发布检查（自动/人工/构建矩阵/限制） | [release.md](release.md) |

面向玩家 / 卡带作者 / 内容包作者的**发行文档**在上一层 [`../`](../README.md)——那一份才是
随 `phosphor-shell.exe` 一起分发的东西。

## 两份文档的关系

| 位置 | 面向谁 | 进发行包吗 |
|---|---|---|
| [`../`](../README.md) 的根级文档 | 玩家 / 卡带作者 / 内容包作者 / agent | **是**（构建同步到发行目录的 `docs/`） |
| `engine/`（本目录） | 引擎开发者 | **否**（只在开发仓库里） |

发行包根目录使用 `package/README.md`。开发指南同时收录源码仓库与独立 SDK 步骤，发行用户从「发行包开发」进入。
