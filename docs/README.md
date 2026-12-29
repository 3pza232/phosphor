# PHOSPHOR 发行文档

本目录随主机发行。开发指南也包含供源码仓库和独立 SDK 用户使用的步骤。安装后请从[发行包开发](devkit.md#发行包开发)开始。引擎实现与导出工具链文档位于源码仓库的 `docs/engine/`。

## 我是来玩游戏的

| 想知道什么 | 看哪里 |
|---|---|
| 怎么启动、怎么操作、怎么设置、存档在哪 | [playing.md](playing.md) |
| 怎么换主题 / 皮肤 / 启动动画 / 界面语言 | [content-packs.md](content-packs.md) |
| 怎么装别人给的卡带、怎么把自己的存档带走 | [playing.md](playing.md) 的「卡带」与「磁带码」两节 |

## 我是来写卡带的

| 想知道什么 | 看哪里 |
|---|---|
| 创建卡带与发行包调试 | [devkit.md](devkit.md) |
| `manifest.lua` 有哪些字段、卡带的生命周期与沙箱 | [cart-format.md](cart-format.md) |
| 每个 `phos.*` 调用（权威规格，带示例） | [api-reference.md](api-reference.md) |
| 让卡带支持局域网联机 | [api-reference.md](api-reference.md) 的「phos.net」一节 |
| 让 agent / 脚本帮你写、帮你自测 | [agent-interface.md](agent-interface.md) |

## 发行包里还有什么

| 目录 | 是什么 |
|---|---|
| `shell/phosphor-shell.exe` | 游戏机 |
| `editor/phosphor-editor.exe` | 开发工作台 |
| `cli/` | CLI、独立播放器与 MCP |
| `sdk/runtime/` | Editor、项目命令和 MCP 共用的运行环境 |
| `sdk/project/`、`sdk/web/`、`sdk/android/` | 项目文件与实验导出运行库 |
| `shell/carts/` | 出厂卡带；也是可以直接读的范例 |
| `sdk/devkit/template/` | `phosphor-shell --new` 复制的就是它 |
| `sdk/devkit/phos.lua` | 编辑器补全用的 API 定义（VSCode 挂上就有提示） |
| `shell/theme/` | 皮肤、色板、启动动画、音效、字体 |
| `shell/mods/` | 覆盖层：不改原文件就能替换卡带与主题里的内容 |
| `docs/` | 就是本目录 |
