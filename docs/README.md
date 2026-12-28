# PHOSPHOR 发行文档

本目录是**随发行包发布的全部文档**（发行包里位于 `phosphor-shell.exe` 同级的 `docs/`）。
引擎的实现文档**不在这里**——它们在开发仓库的 `docs/engine/` 目录，且**不进发行包**；
所以这份目录里每一条都是"怎么用、怎么写"，不涉及引擎源码。按下面的路线读即可。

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
| `phosphor-shell.exe` | 主机本体。绿色免安装，双击即可 |
| `carts/` | 出厂卡带；也是可以直接读的范例 |
| `devkit/template/` | `phosphor-shell --new` 复制的就是它 |
| `devkit/phos.lua` | 编辑器补全用的 API 定义（VSCode 挂上就有提示） |
| `theme/` | 皮肤、色板、启动动画、音效、字体 |
| `mods/` | 覆盖层：不改原文件就能替换卡带与主题里的内容 |
| `docs/` | 就是本目录 |

## 关于本目录之外

- `docs/engine/`：**引擎实现文档**（分层 / 代码规范 / 绘制模型 / 图层 / 联机）。
  只在开发仓库里，**不随发行包发布**——只拿到发行包的人看不到它。
- 开发期的设计草稿与计划：已归档进 `docs/engine/` 的正式文档，不再单独存在。

这份目录（发行文档）里每一条都是"怎么用、怎么写"。

- 引擎内部：`docs/engine/`（[架构](engine/architecture.md)、[审计](engine/audit.md)、[路线图](engine/roadmap.md)、[验收清单](engine/acceptance.md)、[代码风格](engine/code-style.md)）
