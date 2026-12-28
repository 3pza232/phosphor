# 做一张卡带

发行包自带模板、示例、接口注解和 Python 控制客户端。使用解压后的主机可直接从[发行包开发](#发行包开发)开始。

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

## 图形工作台

### Builder 观察模式

直接双击源码仓库里的 `build/phosphor-builder.exe`。它是可选工具，可以全程关闭。Agent 继续使用原有源码、命令行与测试入口，无需上报进度或等待 Builder。

需要重新打包时，先按上文完成常规构建，再安装带 Tk 的 Python 3.10+、Pillow 和 PyInstaller，执行 `python tools/package_builder.py`。这个步骤独立于日常构建，不会把 Builder 加入游戏或主机发行包。Builder 自带打包时的主机命令行、播放器和字体。要裁剪 Web 和 Android 中文字体，请在打包前安装 fontTools。引擎升级后重新打包即可更新预览运行时。实时旁观则使用现有窗口的版本。

```powershell
./build/phosphor-builder.exe
./build/phosphor-builder.exe --cart package/devkit/examples/bankshot --preview
./build/phosphor-builder.exe --edit
```

| 操作 | 看到的内容 |
|---|---|
| 试玩或 F6 | 独立窗口离线试玩选中卡带的最新 Git 提交。关闭试玩窗口后自动清理临时副本和存档 |
| 导出游戏或 Ctrl+E | 打开时固定所选卡带的提交号。保存到仓库外或 `build/tests-out/` 下，避免覆盖开发文件 |
| 编辑模式 | 在新窗口打开当前卡带源码，可试玩和导出尚未提交的改动 |
| F11 或双击预览 | 收起或恢复两侧栏，Esc 退出放大模式 |
| 文件动态 | 可筛选当前卡带。启动时显示近期已有文件。之后显示本次会话观察到的新增、修改与删除，可跟随最近变更的卡带 |
| 旁观游戏窗口 | 通过 Windows DWM 缩略图查看本仓库已打开的主机或独立播放器窗口。只显示一个匹配窗口，界面标明进程号，与左侧选中项目无关 |
| 预览最新提交或 F5 | 使用本地 Git 读取选中项目的 HEAD，在临时目录离线、静音运行 60 帧。显示截图和提交号，退出后清理副本与存档 |
| 点击文件动态 | 读取所选路径在最新提交中的内容，Lua 文件带语法高亮。已有更新时可能与当时的内容不同 |
| 资源占用 | 基于观察器已有的文件大小统计脚本、图片、音频和数据。按大小列出已监测的工作区文件，包含未提交改动。原始字节数与压缩包体积、运行时内存不同 |
| 性能报告 | 手动打开已经完成的[卡带预算或独立窗口报告](engine/performance.md)，显示 P95 最高的四项，不会启动基准测试 |
| 暂停观察 | 停止定时扫描并断开窗口缩略图，继续时恢复观察 |

**工作树保护。** 默认每两秒在低优先级工作线程枚举 `package/carts` 和 `package/devkit/examples` 下的文件元数据。连续两次稳定才显示变化，快速连续写入可能合并。观察器不打开开发中的源文件内容，不写工作树和 Git 索引，不启动构建，不监听控制端口，不向游戏发送输入。无需接入 Agent 会话。事件覆盖所有写入者，无法区分人工与 Agent，也不展示对话或内部推理。

**预览边界。** 无头运行没有桌面窗口可旁观，窗口最小化后缩略图可能停在上一帧。观察模式只显示未提交文件的变更记录。预览、试玩与导出需要本地 Git 和已提交的卡带，仅运行你信任的项目。预览使用独立进程和临时存档，会占用少量 CPU、内存和磁盘。需要独占机器测性能时请退出观察器。

### 编辑模式

点击右上角「编辑模式」或用 `--edit` 直接进入可写工作台。请避免与 Agent 同时修改同一张卡带。

安装带 Tk 的 Python 3.10+ 与 Pillow，从仓库根执行 `python tools/studio.py`。也可用 `--cart package/carts/bumble` 定位项目。
工作台直接读写 `package/carts` 及 `package/devkit/examples`（标为「示例」的项目）。刷新可重新扫描外部修改。
F5 使用独立播放器试玩源码，存档隔离在 `build/tests-out/studio/saves`。导出页与命令行共用同一个导出器。

地图页支持等宽 ASCII 地图，左键拖动画笔，右键擦除。Ctrl+Z 撤销，Ctrl+Y 重做，Ctrl+S 保存。
切换项目时打开根目录第一张 `.map`。也可在资源页双击 `.map` 或 `.txt`。选用 `#` 作为墙，`.` 作为空格时，卡带可这样读图。

```lua
local rows = assert(phos.assets.rows("level.map"))
local walls = phos.collision.grid(rows, "#")
```

### 折光航道（API 16）

从仓库根执行 `python tools/studio.py --cart package/devkit/examples/bankshot`。在地图页打开 `level.map`，按 F5 试玩。也能从运行目录用 `./phosphor-shell.exe --cart devkit/examples/bankshot` 启动。

左右选择镜面，A 转向，B 发射。未命中时按 B 保留镜面再调整，成功后按 B 重置。初始关的解法是转动第 1 和第 3 面镜子。
地图固定为 20×9，`@` 向右发射，`*` 是接收器，`/` 和 `\` 是镜子，`#` 吸收光束。
示例把地图转成固定碰撞盒，通过 `world:step` 的接触列表识别每次反射。粒子池沿光点轨迹发射，接收器切换动画状态后通过关键帧事件触发闪光。

## 导出独立游戏

在 Builder 左侧选卡，点击「导出游戏」。默认使用 Git 提交，需要打包当前源码时先打开「编辑模式」。两种模式共用同一张表单。Windows 可选单个 EXE 或游戏 ZIP。「Web 网页」的「导出格式」可选普通单 HTML、Google Ads ZIP 或 AppLovin HTML。「Android」生成双架构调试 APK。Web 和 Android 需先准备各自的运行库，见[构建与验收](engine/export-targets.md)。

### Windows x64

从源码仓库构建后，在仓库根目录运行。导出需安装 Python 与 Pillow。

```powershell
./build/phosphor_player.exe --cart package/carts/bumble
python tools/export_game.py --cart bumble
python tools/export_game.py --cart package/devkit/examples/orbit --single --title "星轨" --cell 16 --lang zh --fullscreen
```

`--cart` 可传出厂卡带 ID、卡带目录或已打包的 `.phos`。默认生成 `build/tests-out/exports/<id>-win64.zip`。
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
./build/phosphor_player.exe --cart package/devkit/examples/orbit --headless --frames 60 --save-dir build/tests-out/orbit/saves --screenshot build/tests-out/orbit/frame.png --report build/tests-out/orbit/state.json
```

`--headless` 关闭窗口、音频及网络，需要 `--frames` 指定正整数步数。删除 `--headless` 可以读回真实窗口画面。
`--report` 写入游戏名、音频设备可用性和 `phos.observe` 状态。交互模式只需 `--cart`，双击时优先读取内嵌游戏，其次读取程序旁的 `game.phos`。

## 发行包开发

```bash
phosphor-shell --new mygame --id mygame --name "My Game" --author "你"   # 只给名字：建到 carts/ 下
phosphor-shell --cart carts/mygame                       # 改完存盘直接跑，卡带不需要编译
phosphor-shell --pack carts/mygame                       # 产出 dist/mygame.phos
phosphor-shell --check-cart carts/mygame                 # 不运行它，先静态检查一遍
```

新卡带内置接收信号的短局范例。右移一次再按 A 可接到第一枚信号。Start 暂停，结束后按 A 重开。

## 发行包调试

在 `phosphor-shell.exe` 所在目录将下面的代码保存为 `check.py`，用 Python 3.10 或更高版本执行 `python check.py`。控制客户端只依赖标准库，默认创建临时配置、存档和最近记录。改成自己的卡带时一并调整按键和断言。

```python
from devkit.phos import Host

with Host(cart="carts/bumble", extra=("--seed", "1")) as host:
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
    host.send("screenshot", path="tests-out/bumble-win.png")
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

发行包直接运行 `carts/` 下的 Lua 文件。源码仓库中的长期改动写入 `package/carts/`。

**5. 打包分发**

```bash
phosphor-shell --pack carts/mygame                # dist/mygame.phos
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
不写配置与存档；脚本在既有沙箱里执行（100ms 看门狗，不会被死循环卡住）。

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
**改 API 时两者同步更新**（`--check-api` 可核对）。

## 自动化与 agent

人类试玩用窗口，脚本与 CI 用控制通道：

```bash
phosphor-shell --cart carts/mygame --control 7654 --headless
```

连上 `127.0.0.1:7654` 后按 NDJSON 收发（协议全集见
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
旧的全局函数 `debug_state()` 仍兼容。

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
打包会跳过嵌套的 `.phos` 文件。

仓库的自动测试将截图、日志、临时存档和试包写到 `build/tests-out/<专项>/`。
发行包内单独开发时，手动测试也可指定 `--save-dir`、`--recent` 和 `--config`，
与日常游戏数据隔离。

## 保持注解不漂移

`devkit/phos.lua` 与实装会各自过时，一条命令就能查出漂移：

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

**改了 API 后运行 `--check-api`**，用于核对注解与实现是否漂移。

## 常见问题排查

| 现象 | 查看 |
|------|------|
| 卡带没出现在卡带架上 | 目录里有没有 `manifest.lua`（或是不是 `.phos`）；用 `phosphor-shell --scan carts` 看主机认到了什么、报了什么 |
| 退出码 `1` | 命令行参数写错了，`--help` 是权威列表 |
| 退出码 `2` | 卡带装载/校验失败（manifest 缺字段、入口脚本不存在、`--check-cart` 报错、打包校验不过） |
| 退出码 `3` | 主机内部错误，可用 `--log host.log` 记录日志 |
| 改了卡带没生效 | 改动未作用到运行中的那份（开发仓库里内容目录由构建时从源码同步而来，存盘即生效） |
| 字体/语言不对 | 那是设置项与主题的事，见 [content-packs.md](content-packs.md) |
