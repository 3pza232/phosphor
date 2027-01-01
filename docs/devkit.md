# 做一张卡带

发行包自带模板、示例、接口注解和 Python 控制客户端。安装后可直接从[发行包开发](#发行包开发)开始。

## 在源码仓库开发

从仓库根目录执行以下命令。使用已有卡带时跳过建卡。

```powershell
cmake --preset dev
cmake --build --preset dev
./build/phosphor-shell.exe --new package/carts/mygame
python tools/cart_verify.py --cart mygame --keys right a --expect play
```

验证器直接读取源码。它会检查卡带、生成临时单文件包，再分别用默认中文和 Inkstone 英文试玩，
截图与日志放在 `build/tests-out/cart-verify/<id>/`。按键和 `debug.mode` 断言按玩法选填。
保存源码后重新构建可同步到卡带架。发行包用户可直接使用下面的命令。

## 独立项目与 MCP

本节的命令适用于源码或便携 SDK。安装版请直接看[发行包开发](#发行包开发)。源码与便携版在 Windows 上准备 Git 和 Python 3.10+。如果使用独立 SDK，请解压后进入 SDK 根目录，从下面的第三行开始执行。如果使用源码仓库，请从仓库根目录执行全部命令。两种方式都可以在关闭 Shell 和 Editor 时开发游戏。

```powershell
cmake --preset dev
cmake --build build --target phosphor-sdk
./build/phosphor-cli.exe doctor
python tools/project_sdk.py --project "$HOME" new --id mygame
Set-Location "$HOME/mygame"
python dev/phos.py info
python dev/phos.py info --query gfx.canvas
python dev/phos.py check
python dev/phos.py preview --frames 90 --keys right a
python dev/phos.py test
python dev/phos.py play
python dev/phos.py pack
```

- `doctor` 从 CLI 所在目录检查播放器、Lua 注解、模板脚本和默认字体能否读到首字节。它不启动播放器，也不验证文件完整性、Python、Git 或 MCP。全部通过返回 0，有异常返回 2。加 `--json` 可读取版本、API 世代、CLI 所在目录 `root` 和各项路径与状态。
- `new` 的 `--project` 指向已有的**父目录**，创建一个未占用的子目录。新项目默认初始化 Git，用 `PHOSPHOR <editor@phosphor.invalid>` 做一次本地模板提交，不设置全局身份或远端。其余命令的 `--project` 指向含 `manifest.lua` 的项目根目录。
- Agent 从项目内的 `AGENTS.md` 开始。`dev/phos.py` 将命令转给本机 SDK，`info` 显示共享 Lua 注解路径。新建项目自动写入未跟踪的 `dev/sdk.local`。换电脑后可用环境变量 `PHOSPHOR_SDK` 指向新机器上的 SDK 根目录，优先于该文件。项目无需复制播放器、字体或 Python 环境。
- `preview` 从第一帧起依次按下和松开各键，每键占两帧，返回状态 JSON 和末帧截图路径。预览与独立试玩各用 `.phosphor/` 下的独立输出目录。打包生成 `build/phos/<本次目录>/game.phos`。该目录可在退出运行器后清理。旧项目可直接从 SDK 根运行 `python tools/project_sdk.py --project <项目目录> check` 等命令。建议在旧项目的 Git 忽略规则中加入 `/.phosphor/`。
- `info --environment` 查看 SDK、工具构建号和生效路径。缺少构建信息时显示 null。分享前请隐去本地路径。
- `info` 返回共享注解路径。一次可重复指定最多 8 个 `--query`，MCP 的 query 也支持字符串数组。`info --query gfx` 查看模块成员，`info --query gfx.canvas` 查询构造函数，`info --query Canvas:blit` 查询对象方法。与 MCP 的 `api_reference` 共用当前 SDK 的 `phos.lua`。多个匹配时最多列出 32 个名称，继续按完整名称查询参数与返回值。类型名区分大小写，例如 `Layer` 和 `layer`。
- 普通命令只需 Python 标准库。启用 MCP 时，在共享 Python 环境一次性安装 `python -m pip install "mcp>=1.27,<2"`。在 Editor 的「开发记录」点击「复制 MCP 配置」，按客户端要求添加 stdio 服务，或让客户端在项目根目录运行 `python dev/phos.py mcp`。如有多个 Python 环境，将配置中的 `python` 改为安装了 MCP 的解释器绝对路径。每个进程绑定一个项目，换项目时切换配置并重启服务。

| MCP 工具 | 参数 | 结果 |
|---|---|---|
| `check_cart` | 无 | 校验错误与警告 |
| `api_reference` | query | 按名称取单条 Lua 注解，按模块、类型或关键词查找相关名称 |
| `preview_cart` | frames, keys, lang, image | 按帧数、按键和语言离线运行，返回状态和 PNG。仅查状态传 `image=false`，跳过 PNG 编码与传输 |
| `test_cart` | steps, seed, lang, brief, dry_run | 省略 steps 复用 dev/test.json。brief=true 返回摘要，默认返回每步状态、差异和截图 |
| `pack_cart` | 无 | 在项目输出目录生成独立的 `.phos` |

源码修改与 Git 提交由 Agent 的常规开发工具负责。MCP 不提供任意命令执行或项目删除接口。可在源码仓库根运行 `python tools/project_smoke.py --mcp` 验证真实 stdio 会话。

### 多版本共存

每个项目可在 `dev/sdk.version` 中写入一行精确版本号，如 `1.9.0`，并随 Git 提交。未指定版本的项目保持原有行为。把多个 SDK 分别解压到 `D:/SDK/1.9.0` 等目录，将 `PHOSPHOR_SDKS` 设为 `D:/SDK`。新版项目启动器优先使用 `PHOSPHOR_SDK`，其次按 `PHOSPHOR_SDKS` 和指定版本选取，最后使用本机 `dev/sdk.local`。SDK 会在运行项目命令或启动 MCP 前检查 CLI 版本，发现不一致就停止并提示切换。

如果 SDK 搬迁后无法连接，在项目根运行 `python dev/phos.py info`。新版项目启动器会在标准错误中列出失效的配置来源和缺失的脚本路径。按提示更新对应设置，再运行同一命令核对注解路径，最后重启 MCP。显式指定的目录失效时不会自动改用其他版本。已有项目保留建项时的启动器副本，可通过 `PHOSPHOR_SDK` 选目录。

Editor「复制 MCP 配置」优先采用上述环境变量，未指定时使用编辑器所在仓库。它直接引用 SDK 脚本的绝对路径。该路径失效时，项目启动器不会运行，需要在 Editor 中重新复制并更新客户端配置。Editor 自己的 F5、F6 和导出仍使用编辑器随附的运行时。SDK 版本与卡带清单中的最低 `phos_api` 世代分别管理。

### 分段试玩与自动验收

使用 `test --dry-run` 或 MCP `test_cart(dry_run=true)` 先核对步数、帧数、检查种类和截图原因。完整预检中的 timeline 列出前 64 步的起止帧、新按下、继续按住及松开的键。摘要省略 timeline。只解析计划，不启动 Player、不核对基线文件或玩法。结构错误的步骤不计入用量。计划文件最多 256 KiB，每步最多 32 条状态断言。实际运行返回的 outcome 为 passed、failed 或 replay_only。最后一种表示仅回放，未检查结果。CLI 可加 `--require-checks` 拒绝零检查计划。

日常回归优先使用 `python dev/phos.py test --brief`，安装版使用 `phosphor-cli project test --brief`。MCP 调用 `test_cart` 只传 `{"brief":true}` 即可执行项目计划。摘要包含通过与否、检查数、失败总数、帧数、种子、完整报告路径和前五处错误（步号从 1 开始）。长值仅作提示。摘要不随响应传输图片，完整报告和计划要求的截图仍保留在本地。需要逐步状态和图片时省略 `brief`。CLI 断言失败仍返回退出码 2。

新项目自带 `dev/test.json`。旧项目可以自行添加计划。运行 `python dev/phos.py test --plan dev/test.json --seed 7`，或直接把步骤数组作为 MCP `test_cart` 的 `steps` 参数。下面的计划适用于默认模板。

```json
[
  {"keys": ["right", "a"], "expect": {"score": 1, "pos": 5}},
  {"keys": ["start"], "expect": {"paused": true}},
  {"frames": 30, "capture": false, "expect": {"paused": true}},
  {"keys": ["start"], "expect": {"paused": false}}
]
```

- 每步持续 `frames` 帧，默认 1 帧。`keys` 表示整段按住的所有键，省略即松开全部。跨步骤保持同名键不会重复触发按下。点按同一个键两次要在中间插入松开步骤 `{}`。
- 每段结束后读取 `phos.observe`。`expect` 匹配标量值，支持 `player.hp`、`items.0.id` 等嵌套路径，数组从 0 开始。缺失字段、空值和布尔值分开比较。随机种子默认 1，重复验收用相同种子。
- 带断言的步骤和最后一步默认截图，可用 `capture` 覆盖。每次最多 64 步、3600 帧、12 张截图，每步最多 8 个键。每次启动都使用独立存档。
- 断言不符时保留后续步骤和全部检查结果。命令行退出码为 2。MCP 客户端应读取返回 JSON 的 `ok` 和 `steps[].errors`。在 Editor「开发记录」中双击验收记录，自动定位到首个失败步骤，用上下键查看截图、输入和状态。回看只读取历史文件。
- 计划路径相对于项目根目录。建议把验收计划放在 `dev/` 中随项目提交。打包时会自动跳过此目录、`.phosphor/` 和项目根下的 `build/`。已有项目不会被自动写入模板。

### 画面与性能回归

要对比画面，先安装 Pillow，人工核实同一语言、种子和步骤下的 640×360 截图，再把它保存为 `dev/golden/start.png`。可在验收计划中加入以下步骤。

```json
{"frames": 120, "baseline": "start", "tolerance": 3, "max_pixels": 20, "max_p95_ms": 8.33}
```

- 基线名只接受英文字母、数字、下划线和连字符。比较 RGB，任一通道差值超过 `tolerance` 就记为一个变化像素，数量超过 `max_pixels` 就失败。两项默认均为 0。工具不会创建或覆盖基线。
- 报告中的 `visual.bbox` 是变化像素外接矩形，右边和下边为开区间。Editor 读取当次保存的实际画面、参考画面及差异高亮。MCP 在画面失败时紧跟该步截图返回差异图。
- 每步的 `step_ms` 提供 P95 和峰值，单位为毫秒。测量独立播放器 `Runtime::step` 的墙钟耗时，包含更新、绘制命令与图层合成，不含 PNG 编码、观察函数和窗口呈现。`max_p95_ms` 为可选上限。先安排预热步骤，在同一机器上对足够长的区间测量。极短步骤的 P95 常常等于峰值。

### 制作便携 SDK

在源码仓库执行 `cmake --build build --target phosphor-sdk`，准备 Python、Pillow 和 Git 后执行 `python tools/package_sdk.py`。安装 MCP 依赖后可加 `--mcp` 验证全部五个工具。脚本在临时目录中解压、建卡、迁移 SDK、运行模板断言和打包，通过后更新 `build/tests-out/sdk/phosphor-sdk-win64.zip`。这个开发包只提供游戏项目命令行、独立播放器和 MCP 入口。它不含图形编辑器、跨平台导出工具链或 Python 环境。

## PHOSPHOR Editor

安装版从开始菜单打开 PHOSPHOR Editor。首次使用时项目库为空。要从源码运行或重新打包，先构建上述 SDK，再用带 Tk 的 Python 执行以下命令。

```powershell
python -m pip install Pillow Send2Trash fonttools pyinstaller
python tools/package_editor.py
./build/phosphor-editor.exe --project package/devkit/examples/bankshot --preview
```

也可直接运行 `python tools/editor.py`。Editor 打包时内置 CLI、独立播放器及字体的快照，更新引擎后需重新打包。请保留源码仓库和共享 SDK，新建项目、MCP 及各平台导出会使用它们。以上要求仅适用于源码版工作台。Setup 使用随附的共享运行环境。

**项目总览**只列出用户新建和导入的目录，列表保存在 `%LOCALAPPDATA%/PHOSPHOR/projects.sqlite`。右侧显示 Git 变化和本次会话的文件动态。按 Ctrl+F 搜索项目名或路径，Esc 清空搜索。筛选只用已有列表，不触发额外扫描。单击项目，下方显示已扫描的文件和 Lua 脚本数量。双击或按 Enter 进入工作区，也可以选择「进入并跟随」直接开启当前项目的只读跟随。双击右侧动态可定位文件。右键「从总览移除」保留磁盘文件。「删除项目」要求输入项目名，整个目录及 Git 历史将送到系统回收站。SDK 仓库内的示例等受保护目录只允许移除。

**工作区**左侧文件树标出 Git 变更。单击文件在 Editor 中打开，双击文件调用系统默认应用。文件右键菜单可以打开所在目录。右上角「当前工作区」和「Git 已提交」决定检查、预览、试玩与导出的输入，默认包含尚未提交的改动。只有后者要求可读取本地 HEAD。

| 操作 | 行为 |
|---|---|
| F5 预览 | 临时副本离线静音运行 60 帧，显示截图及来源 |
| F6 试玩 | 独立播放器与临时存档，关窗后清理 |
| Ctrl+E 导出游戏 | 打开窗口时固定一份副本，默认保存到原项目的 `build/<平台>/` |
| F11 展开 | 放大工作区，再按一次恢复 |
| 跟随 Agent | 只读跟随当前项目的 Lua 修改和 SDK 试玩，初始关闭 |
| 旁观窗口 | 通过 Windows DWM 查看已打开的本仓库 Shell 或 Player 窗口，按进程号确认来源 |
| 媒体 | 选择 PNG、JPEG 查看图像。设置能整除图像的帧宽和帧高，按行播放或逐帧检查。PCM WAV 可看波形、播放和停止 |
| 资源占用与性能报告 | 查看工作区文件大小，手动打开已有的 P95 测量报告 |
| 开发记录 | 查看 Git 状态、文件变化和 SDK 检查、预览、启动、打包的结果。双击高亮的预览或验收记录查看对应截图、按键与断言，无需再次运行 |

### 编辑文件与设置

单击 Lua、JSON、Markdown、TXT 等常用 UTF-8 文本即可编辑，单文件上限 512 KiB。Ctrl+S 保存，Ctrl+Z 撤销，Ctrl+Y 重做。「重读」可以重新加载磁盘版本。保存保留 UTF-8 BOM 和 LF 或 CRLF，混合换行会先询问是否统一。一次编辑一份文本草稿，切换文件或退出时会询问未保存的改动。跟随差异和检查报告保持只读，可从「返回未保存的文本」找回草稿。

文本与地图保存前都会检查原文件。发现外部变化时请先保留草稿，再重新打开。Windows 在最后替换期间检测到并发修改时，提示中会列出外部版本的路径，位于项目的 `.phosphor/recovery/`。手动预览、试玩、检查与导出工作区时可先保存，也可以用磁盘版本并保留草稿。

Lua 文件支持语法着色和自动补全。输入 `phos.screen.` 可查看接口和签名，Ctrl+Space 手动提示，上下键选择，Tab 确认，Esc 收起。Editor 从 PATH 或 Mason 的常见目录查找 Lua Language Server，也可在设置里指定可信的 `lua-language-server.exe`。连接后以项目为工作区并加载 SDK 的 `phos.lua`。未安装或关闭 LuaLS 时仍提供本地 API、Lua 关键字与文档词汇提示。本地词汇索引覆盖可编辑的整份 Lua 文档，停止输入约 100 毫秒后更新。语法着色随可见行滚动加载。仅在信任的项目中启用外部语言服务。

右上角「设置」可切换黑夜和白天主题，调整字号、缩进、自动补全与提示延迟。自动补全从输入时开始计时，默认 30 毫秒，可设为 0 到 1000 毫秒。点选快捷键后按下新组合，应用后立即生效。可将下一项和上一项分别设为 Ctrl+J、Ctrl+K，按住 Ctrl 连续切换。设置保存在 `%LOCALAPPDATA%/PHOSPHOR/editor-settings.json`，不写入项目。本文列出默认快捷键。

### 跟随 Agent

进入项目后点击「跟随 Agent」，首次扫描建立当前基线。点击「停止跟随」保留当前页面。暂停观察或返回总览会关闭跟随，重新进入项目需手动开启。跟随不改变右上角选择的导出来源。

- **工作区变化**。当前项目约每 600 毫秒扫描一次，两次元数据一致后在「文件内容」展示 Lua 行差异。批量保存时默认显示最近一份，可在左侧切换同批其他脚本。与 SDK 验收同时出现时优先展示验收结果。内存基线最多 128 个文件，共 2 MiB 源数据，每份上限 128 KiB。超过 4096 行或缺少基线时提示查看源码。
- **查看多处修改**。Lua 文件左侧显示行号，差异视图并列显示原版与新版行号，复制文本时不带行号。差异栏显示当前区段、首处改动对应的原版或新版行号，以及已展示的增删行数。点击「上一处」「下一处」，或在文本区按 Shift+F7、F7 循环跳转。手动查看时自动固定视图，继续接收新活动。截断时只统计可见的差异。
- **SDK 预览与验收**。读取 `.phosphor/events.jsonl` 的新记录。跟随器按产物或试玩进程标识识别新活动，跳过损坏的单行，下一次扫描会重新读取日志尾部。跟随期间记住最近 200 个标识，日志截短后恢复这些记录不会重复跳页。预览有截图时进入「游戏预览」，标明「SDK 历史截图」。分步验收完成后在「开发记录」依次展示已捕获的画面，保留输入和断言，失败时定位到首个失败步骤。手动选择步骤可中止自动回看。没有要求截图的步骤只显示记录，Editor 不会要求 Agent 额外截图或重跑。
- **Windows 窗口试玩**。用同一套 SDK 的 `python dev/phos.py play` 启动后，Editor 按进程号、创建时间和本机播放器路径匹配 DWM 缩略图。匹配成功后显示「实时旁观」。未匹配时不会切换到其他游戏。旧 SDK 或直接启动播放器缺少项目记录时，可手动「旁观窗口」，该操作会退出自动跟随且不限项目。
- **回看与固定视图**。点击「固定视图」、手动切页、从验收回看返回开发记录、查看文件或回看左侧事件会暂停自动跳转。后台继续收集活动，点击「回到最新」恢复自动切换。手动试玩、导出或有文本、地图修改待保存时也会阻止自动跳转。固定视图不会暂停 Player。历史试玩只能旁观仍在运行的原窗口。
- **保留范围**。左侧按最近接收顺序展示本次跟随的活动，最多 24 条，差异文本按 UTF-8 合计最多 512 KiB。仅在内存中保留，停止跟随时清空列表。SDK 截图和验收报告仍从项目已有记录读取。旧记录被清理后不可回看。
- **操作边界**。跟随不写项目、存档或 Git 索引，不会自动构建、启动游戏或转发输入。观察范围只包括文件和 SDK 事件，无法识别文件写入者、读取 Agent 的对话或看到任意终端操作。

文件树与开发记录按路径增量更新 Git 标记。仅内容变化时保留文件节点、折叠状态和选择。项目库约每两秒在后台读取登记目录的元数据，连续两次观察一致后记录文件变化。同一 Git 工作树内待刷新的项目共用一次状态查询，嵌套仓库独立处理。未发生文件变化时，Git 状态最多缓存 12 秒，纯暂存或提交操作可能稍后才显示。

只在信任的项目上执行试玩和导出。临时副本限制为 128 MiB，单文件不超过 64 MiB。工作区每个项目最多扫描 12000 个目录条目，Git 已提交副本最多收集 4096 个文件。实际预览会消耗 CPU 和内存，做性能对比时请关闭额外任务。

### 地图编辑

SDK 示例《折光航道》的 `devkit/examples/bankshot/level.map` 用每个字符表示一个格子，可直接摆放光源、镜子、墙和目标。在文件树中打开 `.map` 后，「文件内容」会显示等宽 ASCII 关卡编辑器。左键拖动画笔，右键擦除。Ctrl+Z 撤销，Ctrl+Y 重做，Ctrl+S 保存。
切换到脚本后可用「返回未保存的地图」找回草稿。只有正在查看地图时，地图的保存和撤销快捷键才生效。宽和高各限 1 至 512 格，使用 LF 或 CRLF 换行，行内只接受可打印 ASCII 字符。保存前会检查外部改动，遇到冲突先检查磁盘内容。选用 `#` 作为墙，`.` 作为空格时，卡带可这样读图。

```lua
local rows = assert(phos.assets.rows("level.map"))
local walls = phos.collision.grid(rows, "#")
```

### 折光航道（API 16）

从仓库根执行 `python tools/editor.py --project package/devkit/examples/bankshot`。在文件树打开 `level.map`，按 F6 试玩。也能从运行目录用 `./phosphor-shell.exe --cart devkit/examples/bankshot` 启动。

左右选择镜面，A 转向，B 发射。未命中时按 B 保留镜面再调整，成功后按 B 重置。初始关的解法是转动第 1 和第 3 面镜子。
地图固定为 20×9，`@` 向右发射，`*` 是接收器，`/` 和 `\` 是镜子，`#` 吸收光束。
示例把地图转成固定碰撞盒，通过 `world:step` 的接触列表识别每次反射。粒子池沿光点轨迹发射，接收器切换动画状态后通过关键帧事件触发闪光。

## 导出独立游戏

在 Editor 中打开项目，选择「当前工作区」或「Git 已提交」，点击「导出游戏」。Windows 可选单个 EXE 或游戏 ZIP。「Web 网页」的「导出格式」可选普通单 HTML、Google Ads ZIP 或 AppLovin HTML。「Android」生成双架构 APK。「小游戏」生成微信或抖音小游戏工程。Setup 内置 Web、小游戏和 Android 运行库。源码维护者需先准备各自的运行库，构建与验收步骤见源码仓库的 `docs/engine/export-targets.md`。

### Windows x64

从源码仓库构建后，在仓库根目录运行。导出需安装 Python 与 Pillow。
从 2.1 起，直接调用 Player 的脚本需将 `phosphor_player.exe` 改为 `phosphor-player.exe`。通过 `dev/phos.py` 启动的项目无需改命令。

```powershell
./build/phosphor-player.exe --cart package/carts/bumble
python tools/export_game.py --cart bumble
python tools/export_game.py --cart package/devkit/examples/orbit --single --title "星轨" --cell 16 --lang zh --fullscreen
```

`--cart` 可传出厂卡带 ID、卡带目录或已打包的 `.phos`。默认生成项目内的 `build/windows/<id>-win64.zip`。单独传入 `.phos` 时使用文件所在目录作为项目根。
`--single` 改为单个 EXE。`--out` 指向自选 ZIP 或 EXE 文件，覆盖已有输出需显式加 `--force`。独立游戏请放在 `dist/` 之外。
导出会先静态检查、打包，再用独立程序在临时存档目录试跑 3 帧，最后检查 ZIP 完整性。
发行前应进一步实际游玩。导入现成 `.phos` 时，原包所有内容都会保留，请先核对包内资源。

单文件模式将卡带、字体、图标、许可文本写进播放器的 Windows 资源。启动时仅向专用临时目录展开数据，正常退出会清理。
例如 `./orbit-win64.exe --notices notices.txt` 可导出许可证。强制结束进程可能会留下临时数据。单文件封装不会加密或隐藏卡带。

使用 ZIP 时解压整个 ZIP，保留 `<id>.exe`、`game.phos`、`theme/` 和随附说明。双击游戏即可运行。
程序直接进入卡带，沿用 PHOSPHOR 键盘、鼠标和手柄映射。
Esc 暂停或恢复，卡带主动接管 Esc 时由卡带处理。F2 切换静音，F12 截图。关闭窗口退出。
默认存档在程序旁的 `saves/`，截图位于 `screenshots/`。请选择可写目录。

支持 Windows x64。窗口需要 OpenGL 3.3。音频设备不可用时自动静音。
窗口默认每格 12 像素，内容区为 960×540。`--cell 16` 使用 1280×720，`--lang en` 选择英语。
导出时可用 `--icon icon.png` 自定义文件和窗口图标（也接受 JPG、ICO），`--title` 设置窗口标题。
`--cell`、`--lang`、`--title` 和 `--fullscreen` 都可设为导出默认值，运行时传参优先。`--windowed` 强制窗口模式。
全屏使用主显示器分辨率，画面居中保持 16∶9，鼠标命中区跟随调整。
`--offline` 禁用局域网服务，`--mute` 跳过音频初始化。

自动测试可以从仓库根执行以下命令。显式传入的路径都按调用者的工作目录解析。

```powershell
./build/phosphor-player.exe --cart package/devkit/examples/orbit --headless --frames 60 --save-dir build/tests-out/orbit/saves --screenshot build/tests-out/orbit/frame.png --report build/tests-out/orbit/state.json
```

`--headless` 关闭窗口、音频及网络，需要 `--frames` 指定正整数步数。删除 `--headless` 可以读回真实窗口画面。
`--report` 写入游戏名、音频设备可用性和 `phos.observe` 状态。交互模式只需 `--cart`，双击时优先读取内嵌游戏，其次读取程序旁的 `game.phos`。

## 发行包开发

运行 Windows x64 Setup，选择安装位置。开始菜单提供 Shell、Editor 和离线文档。桌面快捷方式及将开发命令加入当前用户 PATH 均可选。勾选 PATH 后请新开终端。也可在 PowerShell 中直接使用 `& "$env:LOCALAPPDATA\Programs\PHOSPHOR\cli\phosphor-cli.exe"`，自定义位置时换成实际路径。

```powershell
phosphor-cli doctor --json
phosphor-cli project --project "$HOME" new --id mygame
Set-Location "$HOME/mygame"
phosphor-cli project info
phosphor-cli project check
phosphor-cli project preview --frames 90 --keys right a
phosphor-cli project test
phosphor-cli project play
phosphor-cli project pack
```

`new` 的父目录必须已存在。完整项目包含初始 Git 提交、`AGENTS.md` 和验收计划。`phosphor-cli --new ./mycart` 只创建普通卡带。模板中右移再按 A 接收第一枚信号。项目命令与 MCP 不需要启动 Editor 或 Shell，也无需另装 Python。查看 Git 状态和已提交快照需另装 Git。

### 给 Agent 接入项目

在项目根运行 `phosphor-cli project config --format codex`，核对后将输出合并到受信任项目的 `.codex/config.toml`。Claude Code 使用 `phosphor-cli project config --format claude` 输出的 JSON，合并到项目 `.mcp.json`。Editor 的复制按钮提供同一 JSON。命令只打印配置，不修改客户端。具体授权和可用范围请参阅 [Codex MCP](https://developers.openai.com/codex/mcp/) 和 [Claude Code MCP](https://code.claude.com/docs/en/mcp)。

一个 stdio 服务绑定一个项目。其他客户端可用 `%LOCALAPPDATA%\PHOSPHOR\bin\phosphor-mcp.exe --project "项目绝对路径"`，工具见[独立项目与 MCP](#独立项目与-mcp)。配置中的路径属于本机，项目移动或换电脑后重新生成。仅迁移安装程序时，用户目录下的固定入口会指向新位置，重启客户端即可。

### SDK 与旧版迁移

1. CLI 与 MCP 先看 `PHOSPHOR_SDK`，然后是 `PHOSPHOR_SDKS` 加 `dev/sdk.version`，再看 `dev/sdk.local`。使用绝对路径，选择本机可信的安装根、`sdk/` 或便携 SDK 根。显式选择失效时停止。以上均不存在时使用当前安装，项目的 Python 启动器通过用户登记定位。版本要求与 CLI 不符时先修正配置。Editor 手动操作默认使用本机安装版，发现差异会提示。
2. 旧项目在项目根执行 `phosphor-cli project repair` 预览。确认后追加 `--apply`，更新 `dev/phos.py` 并移除本机 `sdk.local` 覆盖。原文件留在同目录的唯一 `.bak` 文件中，必要时手动还原。请勿提交含本机路径的备份。
3. 旧绿色版先关闭主机，执行 `phosphor-cli project --project "D:\旧版" migrate`。核对后追加 `--apply`。保留原件，跳过已有目标和重定向。根据旧清单识别改过的卡带、外观包和 Mod，按包复制到 `%LOCALAPPDATA%\PHOSPHOR\shell`。没有清单时与本机出厂资源比较。存档、截图、设置和最近记录逐文件复制。
4. 修复或升级时关闭所有入口和 MCP，在原目录重新运行 Setup。换址请先卸载再装。项目、个人数据及 `%LOCALAPPDATA%\PHOSPHOR\projects.sqlite` 保留。勿在安装清单管理的文件中直接开发。

## 导出位置与小游戏

Editor 与命令行默认写入**游戏项目根目录**的 `build/`。工作区与 Git 快照使用同一个项目目录。新项目默认忽略 `/build/`，旧项目建议补入 .gitignore。根目录 build 不参与打包、预览快照或文件跟随，请将原有同名目录中的素材移入 assets 等资源目录并更新引用。

| 目标 | 项目内目录 |
|---|---|
| 单卡包 | `build/phos/` |
| Windows EXE、ZIP | `build/windows/` |
| Android APK | `build/android/` |
| 网页与试玩广告 | `build/web/`、`build/google/`、`build/applovin/` |
| 微信、抖音小游戏 | `build/wechat/`、`build/douyin/` |

在「导出游戏 → 小游戏」选择平台，确认新工程目录名。已有工程会保留，Editor 建议一个带序号的新目录。到对应开发者工具选「小游戏 → 导入」，选择含 game.js 的目录，可选测试号。平台提供音频接口时支持引擎混音，可能需要首次触摸激活。存档按应用、卡带 ID 和槽位隔离，切后台及约每两秒同步。存储不可用或超额时本局仍可运行，重启可能丢失进度。真机需单独验收。

## 从命令行导出

在项目根运行 `phosphor-cli project export --target exe`，目标还可用 `zip`、`web`、`google`、`applovin`、`android`、`wechat` 或 `douyin`。用 `--out` 指定项目 build 下或项目外的文件，小游戏指定新工程目录，可用 `--appid` 设置项目 ID，留空则在导入时选择。AppLovin 的 `--store-url` 可选，留空隐藏下载按钮，提供时需使用有效的 Google Play 或 App Store 商品链接。Web 与试玩广告仍需在实际容器复测。

### 分辨率和构建模式

Editor 在各平台都可选「游戏分辨率」。命令行可用 `--resolution 1280x720` 或 `--cell 16`。支持 80×45 逻辑网格的 4 到 32 倍整数尺寸，包括 960×540、1280×720 和 1920×1080。默认 Windows 960×540，其他平台 640×360。渲染尺寸不改变关卡坐标、Lua 画布或触控映射。高分辨率会增加每帧绘制和上传成本，移动端建议先用默认值。

| 目标 | Release（默认） | Debug |
|---|---|---|
| Windows EXE、ZIP | 无控制台，可选 PFX/P12 代码签名 | 显示控制台、窗口标记和启动信息，保留 Player 入口调试符号 |
| Android APK | 需自选 JKS、Keystore 或 PKCS12，关闭应用调试 | 本地调试证书，开启应用调试并保留 Java 调试信息 |

两种模式共用各平台的优化引擎库。Windows 只签游戏 EXE，ZIP 中的 EXE 也可签名。签名不会安装证书或请求时间戳，发布前请在目标系统检查信任链。Android 需要 `ANDROID_HOME`、SDK Platform 35、Build Tools 35+ 和 JDK 17（bin 加入 PATH）。支持 ARM64 和 x86_64，暂不生成 AAB。

```powershell
phosphor-cli project export --target exe --resolution 1920x1080
phosphor-cli project export --target zip --mode debug
phosphor-cli project export --target android --mode debug
phosphor-cli project export --target android --keystore D:/keys/game.jks --alias game --package-id com.example.game --version-code 2 --version-name 1.1
phosphor-cli project export --target applovin
```

Editor 在「签名与版本」选择文件并输入密码，私钥密码留空时沿用库密码。密码只保留在当前导出窗口。命令行可交互输入库密码，自动化从进程环境变量 `PHOS_STORE_PASS`、`PHOS_KEY_PASS`（Android 私钥密码，可选）读取。签名文件请放在项目外，妥善备份。源码打包和 Editor 快照排除 `.jks`、`.keystore`、`.p12`、`.pfx` 文件，导入已有 `.phos` 时仍需自行核对内容。

Android 默认 Debug 应用 ID 为 `org.phosphor.cart_<id>`，Release 为 `org.phosphor.game_<id>`，连字符转下划线。两者可并存、存档独立。安装版调试证书位于个人目录 `PHOSPHOR/android`。正式发布请使用自己的应用 ID，后续更新保持相同 ID 和密钥，并递增版本号。

## 发行包调试

在可写工作目录将下面的代码保存为 `check.py`，用 Python 3.10 或更高版本执行 `python check.py`。控制客户端只依赖标准库，默认创建临时配置、存档和最近记录。改成自己的卡带时一并调整按键和断言。

```python
import os, sys
from pathlib import Path
home = Path(os.environ["LOCALAPPDATA"]) / "Programs/PHOSPHOR"  # 按实际安装位置修改
sys.path.insert(0, str(home / "sdk"))
from devkit.phos import Host

with Host(exe=str(home / "shell/phosphor-shell.exe"), cart="carts/bumble", extra=("--seed", "1")) as host:
    host.step(35)
    for _ in range(3):
        host.key("a")
    assert host.state()["debug"]["mode"] == "aim"
    host.mouse(42, 23.5)  # 内容区格坐标
    host.key("mouse1")
    host.step(100)
    state = host.state()
    assert state["debug"]["mode"] == "win"
    print(state["cart"]["lua_mem_kb"], state["cart"]["draw_ms"])
    host.send("screenshot", path=str(Path("tests-out/bumble-win.png").absolute()))
```

`Host` 负责启动和关闭主机、接收握手与跳过异步事件。用 `host.send` 调用[控制通道](agent-interface.md)的其他命令。将 `cart` 改成打包后的 `.phos` 路径可重复验证。模板和《蜂球》分别展示短局和多槽续玩，后者的 `journal.lua` 演示存档校验与批量提交。

## 从零做一张卡带

**1. 建骨架**

```bash
phosphor-shell --new carts/mygame --id mygame --name "My Game" --author "你"
```

从 `devkit/template/` 复制一份到目标目录，并把 `__ID__` / `__NAME__` / `__AUTHOR__`
换成你给的值（标题缺省与 id 相同，作者缺省是 `you`）。替换值按 Lua 字符串转义，
所以标题里带引号也写不出坏 manifest；目标目录已存在时拒绝覆盖。

**2. 起名与身份**——全在 `manifest.lua`：`id` / `name` / `desc`（后两者均可双语）/ `version`、
是否要右栏（`sidebar = { w = 18 }`）、是否要存档（`save = true`）、
目标接口世代 `phos_api`。使用语义色或混色需 `8`，透明半格画布需 `9`。独立像素画布、点投影与碰撞需 `10`。
透视相机与网格需 `12`。鼠标查询与捕获需 `13`。画布鼠标坐标和存档容量查询需 `14`。
[精灵变换、画布文字和共享贴图](api-reference.md#api-15-精灵变换)需 `15`。
[贴图预加载、动画混合、连续碰撞与粒子发射器](api-reference.md#api-16-后台加载与场景资源组)需 `16`。
在运行目录执行 `./phosphor-shell.exe --cart devkit/examples/orbit` 体验环星观测站。
左右键手动转动，A 暂停或继续，B 切换光照。`devkit/examples/orbit/main.lua` 演示如何围绕卫星中心旋转、缩放和乘色，以及用文字度量绘制自适应底板。
`carts/bumble/paint.lua` 演示进入关卡时只加载本关贴图，切换时释放旧图。其他接口按
[版本兼容](cart-format.md) 选择所需的最低世代。

**3. 写玩法**

先定义 `game.lua` 的状态与胜负条件，再接入输入和画面。
可以用 `phos.observe` 暴露模式、目标、进度等可断言字段。

**4. 一边写一边跑**

```bash
phosphor-shell --cart carts/mygame                                    # 开窗口试玩
phosphor-shell --cart carts/mygame --headless --frames 300 --dump-screen   # 无头看一眼画面文本
```

安装版直接运行个人 `carts/` 下的 Lua 文件。源码仓库中的长期改动写入 `package/carts/`。

**5. 打包分发**

```bash
phosphor-shell --pack carts/mygame                # carts/mygame/build/phos/mygame.phos
phosphor-shell --pack carts/mygame --out out.phos # 指定输出
phosphor-shell --pack carts/mygame --json         # 机器可读结果
```

打包器以**运行时同一套逻辑**探测卡带（读 `manifest.lua`、校验 `id` 与 `entry`），
校验不过就不产出文件并返回退出码 `2`；目录内容以稳定顺序压入 zip 容器
（同样输入产生同样输出）。目录卡带与 `.phos` 单文件由读取层统一处理，
所以**打包不改行为**：先跑目录、再跑单文件，画面一致。

## 模板文件

| 文件 | 职责 |
|---|---|
| `manifest.lua` | 身份、接口世代、侧栏和存档声明 |
| `game.lua` | 确定性规则、胜负条件和事件。随机函数由入口传入 |
| `main.lua` | 输入、场景栈、音效和观测。重开时替换规则状态 |
| `view.lua` | 可玩区布局、按卡带色板取色的透明半格精灵和暂停画面 |
| `panel.lua` | 声明式侧栏，键名从当前绑定读取 |
| `dev/` | 本地设计说明，打包时排除 |

## 少写重复：引擎已经提供的工具

这些在引擎侧实现（详见 [api-reference.md](api-reference.md) 对应小节），卡带只声明/调用，
不要各抄一份：

- **声明式界面** `phos.ui.render{...}`：列表 / 取值行 / 勾选 / 文本域 / 进度条 / 表格 / 网格 /
  底部键位提示 / `phos.ui.toast`；盒模型、焦点、滚动、裁剪、主题色都归引擎。
- **场景栈** `phos.scene`：暂停 / 设置 / 背包等浮层压栈；`modal` / `pause_world` /
  `audio_pause` 由引擎执行，出栈自动恢复世界与音频。
- **排行榜** `phos.score.new{ max = ..., key = ... }`：降序 TOP N、存档键、坏档容错在引擎侧
  ——不用再自己写排行榜文件或逗号串编解码。
- **观测** `phos.observe{ ... }`：给 agent 的声明式快照（字段可为函数，查询时求值）；
  旧的 `debug_state()` 仍兼容。
- **共享词表 / 格式化** `phos.lang.shared()`、`phos.text.score / clock / percent`：
  常用词与"分数 / 时间 / 百分比"的展示统一由引擎给。
- **存档 v2**：原子写、版本 + 卡带 id + 校验和、旧档自动升级并留 `.v1` 备份、
  槽位 0..9（`phos.save.slot(n)` / `phos.save.slot_index()`）。
- **异步联机** `phos.net.discover_async` / `discover_poll` / `join_async`：网络等待不阻塞主线程；
  `update()` 里不要调用阻塞版 `discover()` / `join()`（`--check-cart` 会报）。

## 静态检查：`--check-cart`

写完先跑一遍（不运行卡带、无窗口、结果可复现）：

```bash
phosphor-shell --check-cart carts/mygame          # 人读
phosphor-shell --check-cart carts/mygame --json   # 机器可读
```

它校验 manifest、入口和运行目录内所有 Lua 模块的语法。还会提示顶层隐式全局、用 `phos.screen.size()` 当可玩宽（会被侧栏挡掉一截）、把阻塞的
`phos.net.discover()` / `join()` 放进 `update()`（会撞 100ms 看门狗；改用
`discover_async` / `join_async`）、`require` 指向不存在的模块、
以及既没有 `debug_state()` 也没有 `phos.observe`（agent 看不到玩法状态）。
有 error 退出码 `2`；warning 只报告不阻塞——静态检查只看字面写法，宁可漏报不误报。
门禁脚本 `tools/cart_lint.py` 会对全部出厂卡带跑同一套检查。

## 内容包检查：`--check-packs`

主机对坏包通常是**安静回退**（主题从列表消失、音效变静音、开机退回内置自检）——
发布内容前跑一遍，就能提前看到每一处回退的原因。它只读：不开窗、不初始化音频、
不写配置与存档；脚本在既有沙箱里执行（默认 100 ms Lua 指令看门狗，边界见卡带格式）。

```bash
phosphor-shell --check-packs                     # 检查当前内容根（同运行模式：--root 优先，其次 exe 目录）
phosphor-shell --check-packs --root path/to/content
phosphor-shell --check-packs --json              # 机器可读
```

改完内容包不必重启：设置里按 **F5** 重新扫描并应用当前 skin/boot/sound/font/shelf；当前卡带不重载，缺包/坏包保留旧选择并留日志。

检查项（六类包：skin / palette / boot / sound / shelf / font）：

- **必需脚本存在且能执行**：`skin.lua` / `palette.lua` / `boot/<id>/main.lua` /
  `sound/<id>/sounds.lua` / `shelf/<id>/shelf.lua`（`font.lua` 可选）；shelf 还会验
  `draw(ctx)` 契约——缺了它整包不可用。
- **声明类型**：脚本顶层必须返回表；`phos_api`（可选，内容包 API 世代，见
  [content-packs.md](content-packs.md)）/ `screen` / `top` / `bottom` / `colors` / `lamps` /
  `ui`（skin 的可选字形/度量覆盖；度量含按键重复 `repeat_delay` / `repeat_interval`，
  范围与默认见 [content-packs.md](content-packs.md)）/ `name` / `cols` / `order` / `file` / `wave` / `perc` /
  数值字段类型不对时列 warning（运行期这些都会回退，于是"为什么没生效"很难查）。
- **引用文件**：皮肤声明的 `palette` 色板是否存在；音效包 `file` 指向的音频是否存在、
  扩展名是否在 wav/mp3/flac 内；字体方案目录里有没有字体文件、`font.lua` 的 `order`
  能否匹配到实际文件。
- **其它 warning**：字体方案目录为空 / 没有 `default` 方案、外壳字符画行宽超过网格、
  指示灯坐标越界、开机时长会被钳制等。
- **同名覆盖**：`theme/<type>/<id>` 与 `system/<type>/<id>` 同名时提示"用户包覆盖出厂包"。
  内容包 id 恒等于目录名（没有额外的 id 字段），所以同名覆盖是唯一的"id 冲突"可能。

输出按包分组（`[类型] 目录` + `error`/`warn` 列表），末尾汇总
`checked N pack(s): E error(s), W warning(s)`。**有 error 退出码 2**（与 `--check-cart`
一致），warning 只报告；`--json` 输出
`{"ok":…,"packs":…,"errors":…,"warnings":…,"issues":[{pack,id,dir,severity,message}]}`。

不在检查范围：`mods/` 覆盖层（请用干净内容根检查）、脚本运行期的动态资源引用
（只检查声明里能看到的引用）。

## 几条常见出错点

**1. 画面以可玩区为准**

```lua
local px, py, pw, ph = phos.screen.playfield()   -- 已扣掉右栏
```

`phos.screen.size()` 恒为 `80x45`，它**包含右栏覆盖的那几列**：照它从 0 画到 w，
右边就有几列藏在面板后面，玩家只看到"东西突然冒出来"。右栏宽度可以在运行时改
（`phos.panel.resize`），所以 `playfield()` 是函数：每次绘制取一次。

**2. 定宽位置的文案要自己裁**

```lua
phos.panel.print(1, y, phos.text.fit(text, pw - 2))
```

主机在右侧是硬切，会留下"[↑/A] 跳：按住更"这种半句话；`phos.text.fit` 超宽时截断
并补省略号，宽度按显示宽度算（全角字符不会被切成半个）。分区、小地图、状态条用
`phos.ui.region(...)`：它自带裁剪，越界不画。

要对齐的定宽字段（"标签 + 取值"那一列）用 `phos.text.pad` / `phos.text.pad_left`：
它们按**显示宽度**补空格，中英混排也能对齐。`string.format` 的 `%-Ns` 是按**字节**补的，
汉字会被算成 3 字节，同一列在中文下齐、在英文下不对齐。

**3. 键位提示写键盘上真实的键**

`phos.input.key_name("a")` 给出实际按键名。主机没有手柄，写按钮名时提示与实际键位不一致。

**4. 文字宽度的单位是"列"，不是字节**

`#"中文"` 是 6 不是 4。排版、居中对齐、定宽字段一律用 `phos.text.width()` 量。

**5. 用 `phos.screen.put` 画实心块，用 `phos.ui.sprite` 画字符画**

`ui.sprite` 的颜色映射键是**单字节**字符：`{ ["#"] = color }` 可以，
`{ ["█"] = color }` 查不到表、会退化成风格色（于是"主角"和障碍物同色）。
要实心像素块就直接 `phos.screen.put(x, y, "█", color)`。

**6. 位置从数据推**

出生点、水果落点这类坐标一旦写死，改一次地图就会落在墙里或掉出画面。
从地图数据里推（或加载时按"最近的合法格"算）可避免这类 bug。

**7. 压在底图上的文字：不给底色就是"透明底"**

`phos.screen.print(x, y, text, fg, bg)` 省略 `bg` 时**只写字、不动那一格的背景** ——
这正是"字压在山体上不留色块"要的效果。反过来，若这块地方必须不透底（浮窗标题、
血量读数这类），就得**显式给色**，否则脚下换成水、斜坡或天空时就会露出"空洞"。

**另一组**是 `screen` 的 `fill` / `blit` / `clear`、`screen` 与 `panel` 的 `back` / `back_rect`、
`panel.blit`：它们是"整块搬运或清一块地方"，省略底色按**激活色板的 `black`** 算。
两个例外：`panel.fill` / `panel.clear` 省略 = 卡带面板色；
`ui.region` 的 `put` / `print` / `fill` / `blit` / `clear` **全部保留背景**（透明底）。
两组规则各含哪些调用，以 API 参考里的表为准。

**8. 巡逻类 AI 的死角**

"不许掉头"加上一张有死路的图，会让敌人集体卡在角落里不动；
不进只有一个出口的格子、被逼住时允许掉头可避免这种卡死。

**9. 玩家可见文案的中英两列与 `phos.lang`**

```lua
-- 整屏文案：两列，新增语言只需再加一列
local Text = {
  zh = { over = "游戏结束", restart = "按 %s 重开" },
  en = { over = "GAME OVER", restart = "press %s to restart" },
}

local t = phos.lang.dict(Text)        -- 每帧取一次：设置里切了语言，下一帧就跟上
phos.ui.center_text(mid, t.over)

-- 单条（武器名、状态文案这类"一条一对"的记录）
local name = phos.lang.pick({ zh = "普通炮弹", en = "SHELL" })
```

`dict` / `pick` 都是**缺 en 回落中文**，漏翻不会露出空串。**写死中文的卡带在英文主机上
会原样显示中文**——即适配未完成。排版见上一条：中英宽度不同，对齐用 `phos.text.pad`。

## 独立游戏配色

在 [manifest.lua](cart-format.md#游戏色板) 的 `colors` 中声明常用色。用 `phos.color` 读取槽位或语义色，
特效可直接用 `phos.color.rgb` 和 `mix`。主机主题只负责机台与系统界面，不会重染游戏。
游戏无需为换肤重建贴图。发布时分别检查默认和 Inkstone 外壳，游戏区应当一致。

```lua
local C, S = phos.color, phos.screen
S.clear()
S.print(x, y, "HP", C.text)
S.put(x, y, "@", C.warning, C.background)
```

省略底色时，文字保留原背景，整块填充使用卡带的 `black`。
`panel.clear` 和 `panel.fill` 默认使用卡带面板色。详见 [接口参考](api-reference.md#phosscreen)。

## 多文件卡带

卡带可用 `require` 拆成模块：

```lua
local Game  = require("game")      -- game.lua
local Music = require("music")     -- music.lua
local Panel = require("ui.panel")  -- ui/panel.lua
```

同目录（含子目录）的 `.lua` 打包时会一起收进卡带。拆分不只是"文件别太长"：
换掉 `music.lua` 就换了曲、换掉 `game.lua` 就换了玩法，互不影响——这既是可读性，
也是覆盖层 mod 能替换单个模块的前提。想读一个真实的多文件卡带，看 `carts/snake/`；
### 按需求选示例

| 目标 | 运行目录下的参考路径 |
|---|---|
| 字形、叠画、半格 | `devkit/examples/inks` |
| 角色、HUD 和浮窗分层 | `devkit/examples/layers` |
| 320 × 180 像素世界、投影、深度与遮挡光 | `devkit/examples/prism` |
| [像素界面](api-reference.md#像素界面api-18) 的布局、滑块、交互弹窗与自绘图表 | `devkit/examples/aurora` |
| 面板线型、标题对齐与配色主题（API 17） | `devkit/examples/panels` |
| 地图编辑、反射、动画混合与发射器 | `devkit/examples/bankshot` |
| 精灵变换与像素文字 | `devkit/examples/orbit` |
| 横向卷轴、图集、动画事件、手电和火花 | `devkit/examples/relay` |
| 暂停、恢复和场景切换 | `devkit/examples/scene` |
| 排行榜、词表、格式化、存档槽 | `devkit/examples/toolkit` |
| 表单、列表、布局与侧栏 | `devkit/examples/ui` |
| 单层字符、食物定位与转向队列 | `carts/snake` |
| 环面演化、像素画布与字符侧栏 | `carts/life` |
| 棋盘视角翻转、同层像素和文字 | `carts/xiangqi` |
| 第三人称镜头、鼠标捕获与暂停、网格建模、透视贴图和遮挡 | `carts/leviathan` |
| 完整回合制规则与输入 | `carts/tidepost` |
| 剧情、声明式 UI 与场景栈 | `carts/beyond-horizon` |

API 11 的余晖中继站用 `./phosphor-shell.exe --cart devkit/examples/relay` 启动。左右移动，A 检修或重开，B 切换手电。
规则、预绘制美术和逐帧调度分别见 `game.lua`、`art.lua` 和 `main.lua`。

在运行目录执行 `./phosphor-shell.exe --cart devkit/examples/prism`。方向键左右旋转，A 暂停自动旋转，B 切换光源。
独立画布应在初始化时创建并复用。用 `phos.observe` 暴露世界状态，像素效果用截图核验。
详见 [画布和几何接口](api-reference.md#phosgfx)。

## 编辑器补全

`devkit/phos.lua` 是用 EmmyLua / Lua Language Server 注解写的**完整 API 签名表**。
在卡带工程旁放一个 `.luarc.json`：

```json
{
  "workspace.library": ["../devkit/phos.lua"],
  "runtime.version": "Lua 5.4"
}
```

之后 `phos.ui.` 一敲就有补全与参数提示。注解文件与
[api-reference.md](api-reference.md) 是同一份规范的两个面向：前者给编辑器，后者给人，
**改 API 时两者同步更新**。`--check-api` 只读取 Lua 注解，不读取本手册或 API 参考。

## 自动化与 agent

人类试玩用窗口，脚本与 CI 用控制通道：

```bash
phosphor-shell --cart carts/mygame --control 7654 --headless --start-stepping
```

使用 `--start-stepping` 时，主机完成初始化后在第 0 帧等待。无头 `phos.Host` 默认开启此选项，传入 `start_stepping=False` 可实时启动。连上 `127.0.0.1:7654` 后按 NDJSON 收发（协议全集见
[agent-interface.md](agent-interface.md)）：

```jsonc
{"id":1,"cmd":"state.query"}                                  // 主机 + 卡带状态
{"id":2,"cmd":"input.inject","key":"right","frames":5}        // 注入按键（按住 N 帧）
{"id":3,"cmd":"time.step","frames":60}                        // 精确推进 60 帧后回包
{"id":4,"cmd":"screen.read"}                                  // 读屏幕各行文本
{"id":5,"cmd":"cart.reload"}                                  // 改完代码热重载
{"id":6,"cmd":"quit"}
```

一种循环（这就是"AI 自己造卡带并验证"的闭环）：

```
改代码 → cart.reload → input.inject → time.step → screen.read → 判断 → 再改
```

卡带把玩法状态交出来后，agent 不必从字符画面反推。新卡带推荐用声明式观测：

```lua
phos.observe{
  score = function() return score end,
  alive = function() return alive end,
  -- 坐标一律给全 (x, y)：只给 x 会逼 agent 去读画面反推地形
  head_x = function() return head.x end,
  head_y = function() return head.y end,
  -- 有多只实体（敌人、子弹、单位）时写成数组，一条实体一张表
}
```

主机在 `state.query` 的 `debug` 字段带上它。值支持 number / string / boolean 与表
（**深度 4**，纯数组写成 JSON 数组）；函数在查询时求值，单个字段报错只跳过该字段。
旧的全局函数 `debug_state()` 仍兼容。观测只展开表内实际存储的字段。不要依赖 `__len` 或 `__index` 生成观测值。需要计算的字段请显式注册只读函数。
单份观测的 JSON 超过 256 KiB 时，`debug` 返回 `{"__truncated":true}`。优先报告模式、目标、关键坐标和断言结果，大量同类实体可返回总数和少量代表项。

用声明式界面（`phos.ui.render`）的卡带，`state.query.ui` 还会给出控件树
（id / role / label / state）；agent 可用 `ui.focus` / `ui.activate` 按 id 操作，不必数按键。

一次性验证可以用更轻的方式：

```bash
phosphor-shell --cart carts/mygame --headless --frames 300 --seed 42 --dump-screen
```

要看画面时用 `--screenshot`（CPU 光栅化，不需要显卡，无头同样出图）：

```bash
phosphor-shell --cart carts/mygame --headless --frames 120 --screenshot shots/f120.png
# 截图包含机壳。用 state.query.viewport 定位内容区，避免假设固定分辨率。
```

使用 Pillow 时可用 `devkit.phos.screen_crop(image, state["viewport"])` 裁切。画布资源由 `phos.gfx.resources()` 返回，卡带可通过 `phos.observe` 暴露统计，示例见蜂球的 `debug.graphics`。

文本画面 `screen.read` / `--dump-screen` 是零误差的，
PNG 用于"给人看"与像素级回归。

## 开发文件与测试输出

卡带内的 `dev/` 留给设计说明和本地工具。建卡时保留此目录，运行内容同步、
静态检查和 `--pack` 均跳过它。入口及运行时需要加载的模块、资源不要放进 `dev/`。
打包会跳过根目录的 `build/` 和嵌套的 `.phos` 文件。已有默认输出会保留，重复打包请用 `--out` 指定目标。

仓库的自动测试将截图、日志、临时存档和试包写到 `build/tests-out/<专项>/`。
发行包内单独开发时，手动测试也可指定 `--save-dir`、`--recent` 和 `--config`，
与日常游戏数据隔离。

## 保持注解不漂移

从主机运行目录执行以下命令，检查 `devkit/phos.lua` 的公开名称。

```bash
phosphor-shell --check-api          # 比对 devkit/phos.lua（退出码 2 = 有出入）
phosphor-shell --check-api --json
```

它做双向比对（函数与子表），并对 `---@field` 再做单向核对：

| 差异 | 含义 |
|------|------|
| 实装但未注解 | 新加的 API 未写进 `phos.lua` |
| 注解但未实装 | 文档注解了实现里没有的 API |
| 注解了不存在的字段 | `---@field` 注解的字段实现里没有 |

字段核对限于与同名公开表配对的类。对象方法、参数、返回类型、默认值和调用行为需通过示例和专项测试另行验证。

## 常见问题排查

| 现象 | 查看 |
|------|------|
| 卡带没出现在卡带架上 | 目录里有没有 `manifest.lua`（或是不是 `.phos`）；用 `phosphor-shell --scan carts` 看主机认到了什么、报了什么 |
| 退出码 `1` | 命令行参数写错了，`--help` 是权威列表 |
| 退出码 `2` | 卡带装载/校验失败（manifest 缺字段、入口脚本不存在、`--check-cart` 报错、打包校验不过） |
| 退出码 `3` | 主机内部错误，可用 `--log host.log` 记录日志 |
| 改了卡带没生效 | 改动未作用到运行中的那份（开发仓库里内容目录由构建时从源码同步而来，存盘即生效） |
| 字体/语言不对 | 那是设置项与主题的事，见 [content-packs.md](content-packs.md) |
