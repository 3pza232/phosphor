# PHOSPHOR 仓库协作规范

本文件适用于引擎、Shell、Editor、SDK、出厂内容、测试和文档。独立游戏项目另有自己的 `AGENTS.md`。

## 开工与实现

- 先看 `git status -sb`、工作区与暂存区差异、近期提交和相关目录说明。保留用户改动，不重置工作树、不整批格式化无关文件。只做当前任务需要的修改。
- 按[架构规范](docs/engine/architecture.md)确定职责。公共逻辑放共享层，宿主注入服务，core 不反向依赖上层。新增依赖方向同步架构表与 `tools/check_includes.py`。Editor、CLI 和 MCP 复用项目工具与校验规则。
- 遵循[代码规范](docs/engine/code-style.md)、[EditorConfig](.editorconfig) 和 [StyLua](stylua.toml)。UTF-8 无 BOM、LF、末尾换行。C++、Python、CMake 缩进 4 空格，Lua、Markdown、JSON、YAML 缩进 2 空格。
- C++17，头文件自足，资源用 RAII，所有权明确，不新增可变全局。类型用 PascalCase，函数、文件和局部变量用 snake_case，成员尾随下划线，常量用 kPascalCase。一个模块承担清晰职责，同义常量和规则只维护一份。
- 对外部路径、文件、输入、脚本和消息校验范围、大小、类型与生命周期。失败给出可定位的原因，保留已有数据，卡带错误不能拖垮宿主。Python 启动外部程序用参数列表，明确工作目录与超时。Tk 主线程只做界面工作，异步结果先核对所属会话。
- 公共接口说明契约、单位、返回值与失败行为。实现注释说明长期有效的约束与取舍。修复经过留在 Git，禁止引用临时计划的章节或编号。

## 文档与文件归属

- **提交可长期维护的项目内容。** 包括源码、必要资源、构建配置、正式文档、测试代码、可复用夹具和经审查的回归基线。长期有效的验收方法写入维护指南。单次运行的检查结果只留本地。
- **计划、待办、审计与评审报告、一次性检查清单、评分、实验笔记和 Agent 交接材料不提交、不发包。** 统一放仓库根已忽略的 `.local/`，引擎交接用 `.local/engine/`。需要接续时按用户指定路径读取，和实际代码核对。正式文档、源码、构建和测试不得依赖这些文件。日志、临时脚本、截图与测试产物仍放 `build/tests-out/<专项>/`。
- 面向玩家和作者的发行文档放 `docs/` 根级，维护者长期参考放 `docs/engine/`。按主题命名，优先更新现有页面。版本变更写入 [CHANGELOG](CHANGELOG.md)，历史快照从 Git 查阅。不要把本机路径、私有素材、存档、凭据或未经验证的结论写进项目。
- 行为变更同步更新帮助、接口绑定、LuaLS 注解、示例和相应文档。核对默认值、限制、错误语义、最低 API 与兼容性。示例须能运行，未落地的方案只留本地。删除或移动文档时一并检查索引、相对链接、源码注释与离线发行副本。

## 验证、提交与发布

- 先跑对应专项，再按影响范围跑[回归与发布检查](docs/engine/release.md)。文档修改从根运行 `python tools/check_docs.py`，该工具只识别 Git 已登记文件。代码修改补正常、边界和失败用例。Windows 自动化优先 `--background` 隔离并静音，实际听感或可见窗口另验。明确区分实测、推断和未覆盖环境。
- 提交前核对 `git status -sb`、`git diff --check`、`git diff --cached --name-status`、`git diff --cached --check` 和完整暂存差异。逐路径选择本次变更，不用全仓暂存或强制加入忽略项。功能、测试与对应文档按可独立验证的批次一起提交。
- 提交标题采用 `[模块] 动词开头的中文简述`，例如 `[sdk] 支持独立设置项目名称与卡带 ID`。模块用小写英文，右方括号后留一个空格。发行版本同步用 `[release]`。
- **按用户授权分别处理本地提交、正式打包、标签和推送。** 不主动推送分支或标签，不主动创建、移动或删除标签，不改写历史、不发布到远端、不覆盖现有安装。过去版本的授权不沿用。版本来源为 [version.hpp](src/core/version.hpp)，主机版本、API 世代和单卡版本分别维护。

## 卡带开发入口

在仓库开发卡带时，源码位于 `package/carts/<id>/`。
构建时同步到运行目录，直接修改运行副本会让同步工具跳过该目录。

外观包位于 `package/theme/`，入口见 [内容包指南](docs/content-packs.md#cabinet像素机壳)。
像素机壳与游戏网格独立，截图用 `state.query.viewport` 和 `phos.screen_crop` 定位屏幕。

## 独立游戏项目

开发独立游戏时可在仓库根执行 `cmake --preset dev` 和 `cmake --build build --target phosphor-sdk`。
用 `python tools/project_sdk.py --project <已有父目录> new --id mygame` 新建，进入项目后按其 `AGENTS.md` 使用 `python dev/phos.py`。
共享工具和 MCP 无需 Shell 或 Editor，见[独立项目指南](docs/devkit.md#独立项目与-mcp)。仓库出厂卡带仍按下节操作。

## 新建与运行

日常开发、运行和验收使用唯一的 `build/`。从仓库根执行
`cmake --preset dev` 和 `cmake --build --preset dev`，启动 `build/phosphor-shell.exe`。
发行只用 `python tools/package_release.py`，不要复制整个运行目录。

- `dist/` 只保留当前 Windows Setup 与同名 `.sha256`。出厂卡带以 `shell/carts/<id>/` 源码目录交付。
  单卡试包用 `--out build/tests-out/<专项>/<id>.phos`，不要在仓库的 dist/ 另放单卡。
  隔离实装验收通过后把旧发行包归档到 `.cache/releases/<版本>/`。正式发布前更新主机版本和 CHANGELOG。获准打标签时指向已核验的打包提交。
- 截图、日志和临时验证脚本放 `build/tests-out/<专项>/`，玩家存档用 `build/saves/`。
  清理前运行 `python tools/clean.py` 预览，退出测试后加 `--apply`。不要整体删除 tests-out，旧环境下可能有工具链和模拟器。
  测试通过 `--save-dir` 和 `--recent` 隔离，避免污染玩家数据。
- `.cache/` 中的历史副本不参与构建和搜索。不要将它们当作源码或运行入口。
  回归基线仅在核实预期变化后更新。

新卡带用未占用的英文小写 id，已有卡带跳过生成步骤。

```powershell
./build/phosphor-shell.exe --new package/carts/mygame
cmake --build build
Set-Location build
./phosphor-shell.exe --cart carts/mygame
./phosphor-shell.exe --check-cart carts/mygame
python ../tools/cart_verify.py --cart mygame --keys right a --expect play
```

## 最小可玩闭环

- 阅读 [开发指南](docs/devkit.md)、[格式](docs/cart-format.md) 与
  [接口注解](package/devkit/phos.lua)。从 [潮汐邮差](package/carts/tidepost/) 可看到完整的小型回合制范例。
- 规则模块只接收状态和动作。输入、音频、存档放入口，渲染只读状态。
  随机事件用宿主提供的随机源，动画按 dt 推进。
- `cart_verify.py` 直接验证源码与临时打包版本。按键与预期模式按玩法调整，模板回归用 `--template`。
- 透视相机和街区贴图见 `package/carts/leviathan/`（API 12）。每帧清理画布深度，再提交网格和 HUD。
- 像素卷轴、瓦片遮挡、动画事件和粒子见 `package/devkit/examples/relay`（API 11）。
- 多色半格精灵用 API 9 的 `phos.screen.pixels()`，创建一次，逐帧提交。
- 独立像素层用 API 10 的 `phos.gfx.canvas()`，参考 `package/devkit/examples/prism/`。
  在 build 下用 `python ../tools/graphics_smoke.py` 验证截图，加 `--gl` 验证窗口。
- 在 `manifest.lua` 的 `colors` 定义游戏色板，用 `phos.color` 取色。语义色与混色需要 API 8。按键名从 `phos.input.key_name` 获取。
  检查默认主题和 inkstone 下游戏区像素一致性、中英文长标签、失败与重开界面。
- 用 `phos.observe` 暴露可断言的局面、目标和结果。用真实输入验证至少一次完整对局。
  [控制通道示例](tools/tidepost_smoke.py) 演示隔离存档、按键、重载与断言。
  不连续的数字键序列化后可能变成字符串，跳关存档用显式字符串键。
- 新增卡带会改变卡带架。先跑 `python ../tools/shell_golden.py`，确认差异后再
  用 `--write` 更新并审查 diff。单卡验证后执行 `python ../tools/run_checks.py`。
