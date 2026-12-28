# PHOSPHOR

**Lua 游戏机，支持字符、像素、混合绘制与三维投影。**

卡带控制自己的画面与配色。机台外壳、显像管、卡带架与开机动画可以单独替换。
从 [卡带开发指南](docs/devkit.md) 或 [外观包指南](docs/content-packs.md) 开始。

---

## 它是什么

| | |
|---|---|
| 形态 | 绿色免安装，解压完整发行包后运行 `phosphor.exe` |
| 画面 | `80×45` 字符网格、透明半格精灵、独立 RGBA 画布与图层，可叠加显像管后处理（扫描线、孔径格栅、辉光、色调） |
| 源码开发版 | [API 16](docs/api-reference.md#api-16-后台加载与场景资源组) 提供贴图预加载、动画混合、旋转盒碰撞及连续粒子发射。试玩[折光航道](package/devkit/examples/bankshot/) |
| 卡带工作台 | [PHOSPHOR Builder](docs/devkit.md#builder-观察模式) 默认只读观察文件动态、旁观游戏窗口、预览 Git 提交。`--edit` 打开可写工作台 |
| 性能 | [卡带预算与窗口计时](docs/engine/performance.md)，含 P95、P99、内存峰值和基线比较 |
| 引擎 | [API 15](docs/api-reference.md#api-15-精灵变换) 支持旋转与染色、画布文字、共享贴图与显式释放。C++ 项目可[单独接入卡带运行库](docs/engine/embedding.md) |
| 独立游戏 | [从源码导出 Windows 游戏](docs/devkit.md#导出独立游戏)，支持单个 EXE 或 ZIP、自定义图标、窗口标题及全屏启动 |
| 开发与测试 | API 14 支持画布鼠标坐标和存档容量查询。发行包内置 [Python 控制客户端](docs/devkit.md#发行包调试)，示例使用《蜂球》 |
| 鼠标 | [API 13](docs/api-reference.md#phosinput) 支持五键、滚轮、内容坐标和相对移动。卡带可按场景捕获与释放光标 |
| 透视绘制 | [API 12](docs/api-reference.md#api-12-透视相机与网格) 提供相机、模型变换、视锥裁剪、贴图、距离雾与深度拾取。第三人称示例见 [终末灾兽](package/carts/leviathan/) |
| 卡带 | 启动时扫描 `carts/` 下的卡带目录和 `.phos` 文件。Lua 脚本在沙箱中运行，不能直接访问文件系统，网络通信使用 `phos.net` |
| 外观 | [像素机壳](docs/content-packs.md#cabinet像素机壳)、主机主题、启动动画、系统音效、字体全是**内容包**，都可替换或新增（`--check-packs` 只读校验坏包）；界面语言内置中 / 英两套文案 |
| 界面 | 声明式界面（`phos.ui.render`）与场景栈：外壳与卡带共用同一套组件、焦点、主题与度量 |
| 卡带工具 | 引擎内建排行榜、声明式观测、共享词表、数值格式化、存档 v2（槽位）与静态检查（`--check-cart`） |
| 面向 agent | 可读字符层、截取合成画面，带控制通道可注入输入与精确步进、卡带可自报玩法状态（`phos.observe`，兼容 `debug_state`），声明式界面可读出控件树（`state.query.ui`） |
| 联机 | 局域网联机内建：卡带可开房 / 加入 / 收发消息 / 自动发现（`phos.net`；发现 / 加入有异步 API，不阻塞游戏循环） |

## 快速开始

**玩**：解压后双击 `phosphor.exe`，方向键选卡带，`Enter` 进入；`Esc` 返回。
从桌面/别的目录启动也没关系：内容根按 **exe 所在目录**解析（`--root <目录>` 可显式指定）。
存档在 `saves/<卡带 id>.sav`，可用「磁带码」导出成一串文本带走。

**做一张卡带**：

```bash
phosphor --new carts/mygame --id mygame --name "My Game" --author "你"
phosphor --cart carts/mygame                    # 改完存盘直接跑，卡带不需要编译
phosphor --check-cart carts/mygame              # 静态检查（manifest/入口/常见错误写法）
phosphor --pack carts/mygame                    # 产出 dist/mygame.phos
```

`--new` 生成可玩的接收信号范例，入口、规则、画面和右栏分文件组织。详见[模板说明](docs/devkit.md#模板文件)。

**让 agent 帮你做**：开控制通道，注入输入、精确步进、读屏判断——

```bash
phosphor --cart carts/mygame --control 7654 --headless
phosphor --check-api                            # 校验 API 注解与实现一致
phosphor --check-packs                          # 只读校验 theme/ 下的内容包（机壳/主题/色板/开机/卡带架/音效/字体）
```

## 从源码构建

```bash
cmake --preset dev
cmake --build --preset dev
cd build
./phosphor.exe
python ../tools/run_checks.py
```

日常运行入口是 `build/phosphor.exe`，测试输出统一在 `build/tests-out/`。
`dev` 和 `ci` 构建 Release 及单元测试，`release` 复用同一目录，只构建运行所需目标。
第三方依赖随仓库放在 `extern/`。分发时从仓库根执行 `python tools/package_release.py`，
仓库的 `dist/` 只保留当前主机发行 ZIP。解压后，所有出厂卡带均在 `carts/<id>/`，包含 Lua 源码和运行资源。单独分享卡带时可用 `--pack` 导出 `.phos`。同一 ID 只安装一种格式。

**内容改哪里**：改卡带/主题/文档改 `package/` 与 `docs/` 下的源文件，构建时同步进 `build/`。
改完内容包可跑 `phosphor --check-packs` 提前看坏包原因（只读，不初始化窗口/音频、不写配置/存档）。
若运行副本与上次同步记录的内容不同，构建会保留它并告警。先比对源码，合并需要的改动，
或移走已备份的副本后重新构建。打包时会校验源码与运行副本的一致性。

**排查内存类问题时**用自检构建：容器边界断言与栈保护让越界访问在**现场**停下并打印位置，
而不是过一会儿以"堆已损坏"的形式暴露在离元凶很远的地方。

```bash
cmake --preset sanity           # .cache/build/sanity/：自检构建，慢，只用于排查
cmake --preset debug            # .cache/build/debug/：Debug + 测试目标（assert 生效）
```

**开发脚本**（`tools/`；除注明外都在含 `phosphor.exe` 的构建目录里跑）：

| 脚本 | 用途 | 跑法 |
|---|---|---|
| `portable_smoke.py` | 绿色免安装契约：在临时 CWD 启动构建产物，验证内容根按 exe 目录解析、`--check-api` 回退、`--root` 覆盖 | `python ../tools/portable_smoke.py` |
| `check_includes.py` | 依赖铁律门禁：核查 `src/` 的 include 方向（对照 `docs/engine/architecture.md` 第一节）；纯源码检查，不需要构建目录，任意目录可跑 | `python tools/check_includes.py` |
| `player_smoke.py` | 独立游戏导出、跨目录启动、存档和窗口读回 | `python ../tools/player_smoke.py [--gl]` |
| `v16_smoke.py` | 资源组、动画混合、连续碰撞、粒子与折光航道完整对局 | `python ../tools/v16_smoke.py` |
| `builder_smoke.py` | 只读观察、并发替换、Git 预览与报告页 | `python ../tools/builder_smoke.py` |
| `studio_smoke.py` | 工作台建卡、绘图、保存及图形化导出 | `python ../tools/studio_smoke.py` |
| `engine_smoke.py` | 独立运行库、API 15、跨卡带音效及窗口字体缓存 | `python ../tools/engine_smoke.py [--gl]` |
| `perf_budget.py` | 逐张出厂卡带采样，按 p95 total 排序并提示超过半帧预算的卡带。`--baseline` 比较 update、draw、merge 和 total 的 p95，观测模式不同时跳过 | `python ../tools/perf_budget.py [--json] [--baseline old.json]` |
| `run_checks.py` | **一键跑全部门禁并汇总**：默认执行无头检查，具体清单见 `tools/run_checks.py`，`--gui` 再加开窗门禁（gl/window）。测试逻辑仍在各自脚本里，它只管调度与汇总 | `python ../tools/run_checks.py [--gui] [--json checks.json]` |
| `unit_smoke.py` | 纯逻辑单元测试：跑 `phosphor_tests`（C++，源码在 `tests/`），覆盖颜色/文本/配置/色板/主题/存档/UI 布局与焦点等不依赖 GL·Lua 的核心——无窗口无显卡即可跑（需构建时 `-DPHOSPHOR_BUILD_TESTS=ON`，或 `cmake --preset dev`）。单跑时未启用则**跳过**；但 `run_checks.py` 的 `unit` 门禁会检查产物，**缺失即判失败**（跳过不算通过，免得掩盖红灯） | `python ../tools/unit_smoke.py` |
| `control_test.py` | 控制通道契约：握手 / 单步精确 / 读屏 / 注入 / 热重载 / 退出 | `python ../tools/control_test.py` |
| `window_smoke.py` | 窗口路径冒烟：菜单→开局→按键→单步 →**实时浸泡**→干净退出（确定性部分全走单步，只有最后几秒实时；需要图形环境） | `python ../tools/window_smoke.py [--seconds 3] [--cart carts/x]` |
| `cart_verify.py` | 源码与单文件包静态检查、深浅主题试玩和按键断言 | `python ../tools/cart_verify.py --cart ashbound --keys a a --expect fight` |
| `cart_smoke.py` | 卡带冒烟：出厂卡带各跑一段，断言跑得完 / 不出错 / 有画面 / **同种子跑两遍逐字节一致**；不比对像素——画面本来就该随内容变 | `python ../tools/cart_smoke.py [--frames 3000] [--cart worms]` |
| `layer_smoke.py` | 图层契约：跑 devkit 的图层示例卡带，核对按 z 叠放、字形透出下层、浮窗盖住世界、整层显隐、按层读取；并核对没建层的卡带 `layers` 为空且 `merge_ms == 0` | `python ../tools/layer_smoke.py` |
| `draw_smoke.py` | 叠加与半格契约：跑 devkit 的叠加示例卡带，读像素核对"同格两笔的墨都在""`back_rect` 铺到字形之外""`plot` 的墨落在指定子位"，并核对叠画上限（需要 Pillow） | `python ../tools/draw_smoke.py` |
| `scene_smoke.py` | 场景栈契约：压栈 / 冻结世界 / 音频暂停 / 出栈恢复（卡带样板 `devkit/examples/scene`） | `python ../tools/scene_smoke.py` |
| `toolkit_smoke.py` | 卡带工具层契约：排行榜持久化、共享词表、数值格式化、存档槽位（样板 `devkit/examples/toolkit`） | `python ../tools/toolkit_smoke.py` |
| `check_packs_smoke.py` | 内容包校验契约：出厂内容根 0 error、--json 可解析、坏包退出码 2 且被点名 | `python ../tools/check_packs_smoke.py` |
| `cart_lint.py` | 卡带静态检查门禁：对出厂卡带与 devkit 示例跑 `--check-cart`（manifest / 入口 / 隐式全局 / `screen.size()` / 阻塞版 `discover()` 与 `join()` / 观测声明），错误即失败、警告列出跟踪 | `python ../tools/cart_lint.py` |
| `ui_smoke.py` | 声明式界面契约：跑 `devkit/examples/ui` 样板卡带，核对组件渲染、焦点顺序、事件语义（`index` / `checked` / `text`）与"侧栏 `input = false` 不抢按键"；agent 侧核对 `state.query.ui` 列表与按 id 激活 | `python ../tools/ui_smoke.py` |
| `shell_golden.py` | 外壳界面**文本基线**：驱动 7 个外壳屏，把 `screen.read` 结果与 `tests/golden/shell/` 逐字节比对；界面有意改变时用 `--write` 重生成（迁移/改布局前后都拿它对照） | `python ../tools/shell_golden.py [--write]` |
| `release_check.py` | 发布前检查：版本/CHANGELOG/工作树 + 门禁/API/内容包/文本/像素基线（性能仅报告） | `python tools/release_check.py` |
| `package_release.py` | 发行打包：只读收集 `build/` 的 exe / dll / `carts/ theme/ devkit/ mods/ docs/`，压成 `dist/phosphor-<version>-win64.zip`——zip 根含 `README.txt` 与逐文件 SHA-256 的 `MANIFEST.txt`，脚本打印总大小与 zip SHA-256；排除 tests/saves/config.json/recent.txt 与开发产物，同名不覆盖（`--force` 才覆盖） | `python tools/package_release.py` |
| `pixel_golden.py` | 画面**像素基线**（**非门禁**，Pillow）：11 个固定场景——CLI 直出的 snake/xiangqi 第 90 帧、开机第 131 帧、卡带架第 264 帧，以及控制通道驱动的设置/关于/设置搜索/存档管理/Mod/磁带码/UI 示例（外壳屏：设置/关于/设置搜索/存档/Mod 裁到 80×45 内容区以避开边灯呼吸相位；磁带码/UI 用整屏）；固定 seed/单步次数，状态隔离到 `tests-out/pixel-golden/`，截图缩到 320×180 与 `tools/golden/pixel/` 比：MAD ≤ 2 且明显差异像素 ≤ 0.5% 通过；字体/驱动的跨机差异可能误报，故不进 `run_checks`，界面有意改变时用 `--update` 维护基线 | `python ../tools/pixel_golden.py [--update]` |
| `gl_smoke.py` | GL 渲染路像素门禁：开窗用 `frame.read` 读回真实帧，核对"不是全黑""同格两笔""半格""逐层叠画"——`screenshot` 走 CPU 光栅化，覆盖不到着色器与图层叠画（需要图形环境与 Pillow） | `python ../tools/gl_smoke.py` |
| `net_smoke.py` | 联机契约：同机起两个 `phosphor` 进程，一个开房一个加入（走 `phos.net` 与局域网发现），核对连接、对端列表、消息互通、断开事件（headless 即可，无需图形环境） | `python ../tools/net_smoke.py` |
| `agent_play.py` | 通用 agent 玩家：开真窗口、在卡带架上挑一张卡带、按卡带自报的 `debug_state()` 操控它玩（策略用 `--policy` 接自己的文件，流速用 `--speed` 设，默认实机流速） | `python ../tools/agent_play.py [--shelf-cart bricks] [--cart carts/x] [--steps 40] [--speed 1]` |
| `agent_shell_demo.py` | 端到端操控系统界面：设置 / 插拔卡 / 暂停 / 磁带码 | `python ../tools/agent_shell_demo.py` |
| `clean.py` | 只清理当前构建目录的 `tests-out/`，保留玩家截图、设置、存档和测试程序 | `python ../tools/clean.py` |
| `make_icon.py` | 由 `theme/icon/phos_icon.jpg` 生成 exe 用的多尺寸 `.ico`（换 exe 图标时跑一次并把 `.ico` 提交；窗口图标不受影响）。路径按脚本位置解析，任意目录可跑，需 Pillow | `python tools/make_icon.py` |
| `phos.py` | 上面几个脚本共用的控制通道客户端库，不单独运行 | — |
| `sync_package.cmake` | 构建期把 `package/` 与 `docs/` 同步进构建目录（由 `assemble_package` 目标调用，规则与告警见文件头） | 随构建自动执行 |

## 持续集成

`.github/workflows/ci.yml` 在 Windows + MSYS2 MinGW64 上配置、构建、跑单元测试与 无头门禁；
性能预算（`tools/perf_budget.py`）与像素基线（`tools/pixel_golden.py`）作为**非门禁**步骤运行：
前者附到 job summary 并留 artifact，方便对比某个改动是否让某张卡带突然变慢；后者失败时把
实际截图留档，供人工判断是回归还是跨机差异。

## 目录

| 目录 | 内容 |
|---|---|
| `src/` | 主机源码（C++17） |
| `package/` | 随包分发的内容：`carts/` 出厂卡带、`devkit/` 工具链与模板、`theme/` 内容包、`mods/` 覆盖层 |
| `docs/` | **文档**：根级 = 发行文档（玩家手册 / 卡带作者手册 / API 参考 / 格式与内容包 / agent 接口）；`docs/engine/` = 引擎实现文档 |
| `docs/engine/` | 引擎实现文档：分层 / 代码规范 / 绘制模型 / 图层 / 联机 / 现状体检 / 演进路线（**不随发行包发布**） |
| `tools/` | 开发脚本（自测、演示、构建期同步） |
| `tests/` | C++ 纯逻辑单元测试（`phosphor_tests` 目标；由 `run_checks.py` 的 unit 门禁调用） |
| `build/` | 构建产物，本地运行目录：`carts/ devkit/ theme/ mods/ saves/ docs/` 与 exe 同级，全部是真实文件（不含任何路径联接） |

## 文档

文档分**两层**：`docs/` 根级随发行包发布（给玩家与作者），`docs/engine/` 是引擎实现文档、只在开发仓库里（给引擎开发者）。

### 使用文档（随发行包发布）

| 你想 | 去看 |
|---|---|
| 玩：启动、操作、设置、存档与磁带码 | [`docs/playing.md`](docs/playing.md) |
| 版本变化（1.0.1 起） | [CHANGELOG.md](CHANGELOG.md) |
| 制作卡带、发行包调试与常见问题 | [`docs/devkit.md`](docs/devkit.md) |
| 查 API：每个 `phos.*` 调用 | [`docs/api-reference.md`](docs/api-reference.md) |
| manifest 字段、生命周期、沙箱 | [`docs/cart-format.md`](docs/cart-format.md) |
| 主题 / 皮肤 / 启动动画 / 音效 / 字体 / Mod | [`docs/content-packs.md`](docs/content-packs.md) |
| 脚本与 agent 接口 | [`docs/agent-interface.md`](docs/agent-interface.md) |

入口：[`docs/README.md`](docs/README.md)。

### 引擎开发文档（不随发行包发布，只有改 `src/` 时才需要）

| 你想 | 去看 |
|---|---|
| 分层、目录职责、依赖方向 | [`docs/engine/architecture.md`](docs/engine/architecture.md) |
| 代码风格与命名约定 | [`docs/engine/code-style.md`](docs/engine/code-style.md) |
| 绘制模型（格 / 半格 / 叠加 / 底色） | [`docs/engine/drawing.md`](docs/engine/drawing.md) |
| 图层系统（合成 / 排序 / 按层读） | [`docs/engine/layers.md`](docs/engine/layers.md) |
| 联机实现（传输 / 发现 / 线程） | [`docs/engine/networking.md`](docs/engine/networking.md) |
| 现状体检：优势、缺陷清单、文档漂移 | [`docs/engine/audit.md`](docs/engine/audit.md) |
| 演进路线：阶段计划、UI 框架规格、验收指标 | [`docs/engine/roadmap.md`](docs/engine/roadmap.md) |

入口：[`docs/engine/README.md`](docs/engine/README.md)。

## 卡带专项测试

`package/carts/` 只放运行内容。地牢、塔防、炮兵的历史设计稿和专项脚本在
`tests/carts/<id>/`。用 `PHOS_BUILD_DIR` 指定测试运行包，避免误用旧构建。
从仓库根用 Lua 5.4 执行 `lua tests/carts/life_step.lua`、`lua tests/carts/repair.lua`、
`lua tests/carts/ashbound.lua` 和 `lua tests/carts/ballbattle.lua`，分别验证环面演化、
抢修与冷却、战斗成长与落火封印、营养潮奖励。局域网广播可用时，在 `build/` 运行
`python ../tools/artillery_lan.py`，用两个本机进程验证开房、加入、帧同步、胜负和回房。
