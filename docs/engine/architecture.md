# PHOSPHOR 架构规范

本文定义模块划分、依赖规则与目录结构。新代码的归属以本文为准。

---

## 四个核心部分

| 部分 | 自己负责 | 边界 |
|---|---|---|
| Shell · `phosphor-shell.exe` | 机壳、卡带架、输入设备、玩家存档、系统菜单和调试台 | 装配共享引擎模块，保留发行包的建卡、检查和打包命令。运行不依赖 Editor |
| Engine · `phos::engine` | 卡带加载、Lua API、模拟、绘制和资源生命周期 | 由宿主注入服务。独立 Player、Web、Android 可直接使用 `Runtime`，无需链接 Shell |
| 卡带 · 项目目录或 `.phos` | 清单、脚本、资源、规则和观察状态 | 以 `phos_api` 声明最低能力。只通过 Lua 接口使用宿主能力，游戏运行不依赖 Git、Python 或项目路径 |
| Editor · `phosphor-editor.exe` | 项目库、只读跟随、文件树、媒体预览、文本与地图编辑、导出 | 按需调用共享 CLI 和 Player。观察已运行的 Shell 只是可选功能，不参与游戏主循环 |

`phos_commands` 承载 Shell 和 `phosphor-cli` 共用的卡带命令。`phosphor-sdk` 构建目标组合 CLI、Player 和内容同步，不依赖 Shell。Python SDK 与每项目一个的 stdio MCP 服务复用这些命令，见[项目说明](../devkit.md#独立项目与-mcp)。项目只跟踪轻量启动器，SDK 路径、运行结果和 Editor 项目列表均属于本机状态。

自动观察只读。预览、试玩和导出固定工作区或提交的临时副本。文本与地图编辑共用 `tools/editor_files.py`，只在明确保存时写回并核对原文件。LuaLS 在独立进程运行，`editor_lsp.py` 通过 stdio 收发补全请求，界面只接收当前版本的候选。跟随差异与工作区文本各自持有独立视图。开发脚本写入 `.phosphor/`，不得进入可分发的游戏。控制通道仍用于需要逐帧操控 Shell 的验收，与独立项目 MCP 分开。

## 一、分层与依赖铁律

桌面程序和[独立卡带运行库](embedding.md)共用 `phos::engine`。`engine/Runtime` 是供外部程序选择的单卡宿主。
桌面 `app/` 与独立 Runtime 共用 [cart_frame](../../src/engine/cart_frame.hpp)。每个游戏逻辑步先收取网络事件、同步场景音频暂停、推进时钟并清空各层，再更新世界和栈顶场景，最后绘制世界与场景。任一层冻结世界时仍更新栈顶场景。出错后宿主立即结束该卡带会话。分隔线和提示使用同一绘制函数，字符视图与独立顶层各自传入内容区原点。

Editor 的[跟随扫描](../../tools/editor_follow.py)只在后台线程持有当前项目的脚本基线。主线程只接收有上限的事件批次，检查项目和跟随会话身份后才更新[时间线](../../tools/editor_timeline.py)。固定视图只影响自动导航。只读回看直接加载已有记录，不走手动试玩或导出路径。详见[跟随 Agent](../devkit.md#跟随-agent)。

Shell 管理机壳、全局帧号、装卡闪烁和分段计时。Runtime 管理单局帧号与离屏图像。装卡时 Shell 可以跳过个别绘制帧，因此游戏规则必须在 update 内推进。[双宿主对照](../../tools/host_parity_smoke.py) 在接管时钟后重载卡带，逐段检查输入、随机数、存档、暂停与场景恢复。
`player/` 是直接使用 `engine/Runtime` 的第二个桌面入口。窗口、路径与 OpenGL 后端由两个桌面入口共享 `phos_desktop`，单卡入口不链接机壳、控制通道或主机调试台。
`web/` 只依赖 `engine/` 和 `core/`，通过 Emscripten 输出 WebAssembly。浏览器负责调度、输入和显示，使用同一套 Lua 卡带与 CPU 光栅化接口。`android/` 通过 JNI 接入相同的 `Runtime`，Java 负责触屏、窗口和前后台事件，NDK 目标不链接桌面外壳。参见[构建及限制](export-targets.md)。

API 15 的精灵变换归 `core/raster`，文字度量和绘制归 `core/pixel_text`，由 `render/font` 供应字形。

```
┌───────────────────────────────────────────────────────────────────────┐
│ app      组装层：App 生命周期 / 主循环 / 各子系统接线（唯一知道全层） │
├───────────────────────────────────────────────────────────────────────┤
│ shell    外壳层：待机界面 / 系统菜单 / 氛围装饰                       │
├───────────────────────────────────────────────────────────────────────┤
│ api      Lua 桥：Host API（卡带与主机插件的唯一入口）                 │
├───────────────────────────────────────────────────────────────────────┤
│ cart · pack · storage · agent    直接依赖见下表                       │
├───────────────────────────────────────────────────────────────────────┤
│ ui       界面组件：布局 / 控件 / 焦点 / 主题（shell 与 api 共用）     │
├───────────────────────────────────────────────────────────────────────┤
│ net      局域网：TCP 房间 + UDP 发现（依赖 core / platform）          │
├───────────────────────────────────────────────────────────────────────┤
│ render   渲染：Screen / CrtParams → OpenGL / 离屏 PNG                 │
├───────────────────────────────────────────────────────────────────────┤
│ core     Screen / Surface / Input / text / audio（含旧 core/ui 原语） │
├───────────────────────────────────────────────────────────────────────┤
│ platform OS 封装：窗口 / socket / 重启自身                            │
└───────────────────────────────────────────────────────────────────────┘
```

> **组装层**：`app/`（`App`）是唯一允许知道全部层的模块——它持有 `shell` / `api` / `cart` /
> `pack` / `agent` / `net` 的对象并负责注入，因此 `app/app.hpp` 反向 include 这些层的头文件。
> 它不属于 `core`：`core/` 及其它下层模块一律**不得** include `app/`（门禁机械核查）。
> 图中 `core` 一行只指 core 自己的单元（`screen` / `surface` / `input` / `text` /
> `audio` / `crt` / 旧 `core/ui` 原语 …），它们不得向上 include。
>
> `Display` 持有三块字符网格。`core/composition` 生成 `FrameView`，
> `Renderer::present` 在 `render/present.cpp` 中按顺序绘制。core 不依赖 render。
> 从 1.6 起，`CabinetPlayback` 用独立 Lua 状态生成机壳。`CabinetFrame` 定义开孔和像素缩放，
> `App::frame_view` 挑选游戏或主机菜单图层。GL 用局部视口，CPU 将处理后的屏幕放入同一开孔。
> `HostContext::colors()` 优先读取游戏的 `CartInfo::palette`。主机脚本使用皮肤色板。
>
> API 12 的 `core/projection` 将模型变换到相机空间，裁剪六个视锥面并投影。
> `core/raster` 统一处理深度、贴图与雾。网格额度由 `api/projection_api` 按 Lua 状态管理。
> 第三人称跟拍、剖开遮挡楼体的策略和关节动画留在卡带内。
>
> API 11 的 `core/sprites` 和 `core/world_fx` 负责图集、地图、关键帧、粒子和缓存光照。
> `api/RasterStore` 在每个脚本内管理已分配的画布像素与共享 PNG。
>
> API 10 的 `core/raster` 负责 RGBA 画布和可选深度缓冲，`core/geometry` 负责碰撞与网格射线。
> `Layer` 只保存当前提交的颜色快照，帧首复用存储并重置可见标记。窗口用最近邻纹理，
> 截图按目标像素中心采样。字符导出只合并字符网格，像素世界的语义通过 `phos.observe` 提供。
>
> `ui` 只**向下**依赖 `core/`（Screen / Surface / Text / Color）；`shell` 与 `api` 是它的
> 消费者（外壳界面与卡带的 `phos.ui.render` 共用同一实现）。
>
> `net` 只**向下**依赖 `core/`（日志 / JSON）与 `platform/socket`；`api/net_api` 向上把
> `net` 包成 `phos.net`。设计见 `networking.md`。

### 允许的直接依赖

`tools/check_includes.py` 的 `DEPS` 是跨模块依赖清单。检查覆盖源码直接引用，包括相对路径。
脚本不展开宏和传递包含，也不验证对象的运行时所有权。

| 模块 | 可引用的其他项目模块 |
|---|---|
| core | 无 |
| agent、platform、render、ui | core |
| shell | core、ui |
| net | core、platform |
| storage | core |
| pack | core、api |
| cart | core、api、storage |
| api | core、storage、net、ui |
| engine | core、api、cart、net、render、ui |
| player | core、engine、platform、render |
| devkit | api、cart、core、pack、storage、ui |
| cli | agent、core、devkit、platform |
| web、android | core、engine |
| app、main.cpp | 全部 |

Lua 头限于 api、cart、pack、devkit。图形后端头限于 render 和 platform/window.cpp。
`cart` 实现 `api/script_session.hpp` 的脚本接口，`api` 只借用会话。包内文件与存档由 `storage` 提供，`engine/host_cart.cpp` 控制会话生命周期。
卡带元数据和存档容量限制分别在 `core/cart_info.hpp`、`core/save_limits.hpp` 定义。
主机和测试链接同一组静态库 `phos_core`、`phos_ui`、`phos_shell`，这三个目标不引入 Lua 头。

### 从现象定位改动点

| 现象 | 先沿哪条路径检查 | 如何验收 |
|---|---|---|
| 卡带状态或存档出错 | 复现按键 → 入口更新 → 规则模块 → 存档编码。用 `phos.observe` 对照操作前后和重载后的状态 | 单卡输入回归和独立存档目录 |
| 文字、进度条被裁掉 | 卡带分配的区域 → `ui/layout.cpp` 测量和排布 → `ui/frame_paint.cpp` 绘制 | 小尺寸单测、双语读屏和截图 |
| 像素遮字、切主题变色 | 卡带色板 → 画布提交与图层顺序 → `core/composition` → CPU 截图和 GL 呈现 | `theme_smoke.py` 和 `graphics_smoke.py --gl` |
| 启动动画中途回退 | 内容扫描 → 脚本初始化 → 逐帧更新与绘制 → 转入卡带架 | `--check-packs` 和 `theme_smoke.py` |
| 卡顿 | 先分开测更新、绘制和合成；检查是否在 draw 里反复生成静态资源 | `perf_budget.py` 同场景前后对比，另测镜头移动、爆破等瞬态 |

脚本路径在 `tools/`，从 `build/` 执行。新增规则优先放在对应卡带的规则模块。
多张卡带共用同一布局或合成缺陷时，先在引擎层建立最小复现。

## 二、模块职责

### app —— 组装层

`app.cpp` 负责启动、状态分派和逻辑帧。`app_loop.cpp` 管理无头与窗口循环、命令行插卡、
事件轮询和画面呈现。窗口会话结束时先解除剪贴板和字形度量回调，再销毁渲染器与窗口。
卡带、控制通道、意图、观测和设置分别由 `app_cart`、`app_control`、`app_intent`、
`app_observe` 和 `app_settings` 接入。下层模块不得反向引用 `app/`。

#### App 的分解（进行中）

`App` 是**组装点**：必须知道所有层才能把它们接起来，故成员偏多。
分解按"**每次只抽一个内聚子系统、每步跑全门禁**"推进，已抽出：

| 单元 | 职责 | 边界 |
|------|------|------|
| `pack/ContentLibrary` | 内容包"有什么、选中哪个"（皮肤/色板/开机动画/音效），含扫描、按 id 定位、由主题解析色板 | 纯数据 + 扫描；App 只负责把选中项**应用**出去（要动渲染/音频） |
| `App::CartTiming` | 卡带逐帧耗时（update / draw / 峰值 / 图层合成） | 纯数据；换卡 / 拔卡一次 `reset()` |
| `Display` | 屏幕、合成底图和顶层装饰 | 只保存字符网格 |
| `AgentSession` | agent 控制通道的**会话语义**（单步推进 / 待回包的请求 / 注入按键的定时释放） | 纯数据；与通道的 I/O（`ControlChannel`）分开 |
| `SoundState` | 事件音优先级/播放、采样解码缓存、音量应用 | sound_index/config 持久化仍归 ContentLibrary/App；不依赖 HostContext |
| `TapeGlue` | 磁带码视图与存档交互胶水：save_of/open/import/apply_save_dir | 界面状态机/绘制仍在 shell/tape_view；--save-dir 覆盖只赋值 |
| `BootSequence` | 开机已过时间/目标时长/完成判定（start 内 0.5s 下限） | 脚本装载/回退、模式切换、Esc 跳过仍归 App |
| `DisplayState` | 三块显示面（screen/base/chrome）与 CRT 当前参数；resize/reset_chrome/apply_crt 纯状态部分 | present/Renderer/窗口尺寸仍由 App 调用；不依赖 render 类型 |
| `AgentController` | agent 命令语义与状态：命令分发、状态快照、单步/取消/frame.read 会话胶水、观察 JSON | 协议 I/O 在 `agent/ControlChannel`；App 只构造 AgentServices 回调并采集 AgentState；DebugConsole 生命周期仍归 App |
| `ShelfPlayback` | 卡带架脚本和独立时钟 | 独立的 HostContext 同步显示参数，脚本失败时局部复位 |
| `FontState` | 字体方案状态与加载：方案表/名字列表/当前字体链/声明字号与 min-max；`scan/load_chain/effective_px/clamp_px` | 只注入字体目录与配置值，不碰 Renderer/Window；字号=窗口尺寸仍归 App |
| `HostCartBinding` | 互斥持有游戏卡带或开机脚本 | 替换和析构先由 Cartridge 断开宿主对其成员的引用。等 Lua 终结回调返回后，清理通知、网络、音频、输入和图层。绑定的析构必须早于宿主设备 |
| `SaveCatalog` | 枚举、删除存档和导出磁带码 | 只接收存档目录，通过回调提供给 Shell |

`App` 协调跨子系统的生命周期，向界面和控制通道注入操作回调。
`HostContext::reset_script` 统一解除脚本引用，清空动作映射、输入焦点、待激活控件和 UI 快照。
宿主服务与设备对象保留到主机关闭。卡带架排序使用 `core/cart_info.hpp` 的 `order_by_recent`。

### core —— 核心层

| 单元 | 职责 |
|------|------|
| `Screen` | 字符网格：游戏画面的**逻辑抽象**，与渲染完全解耦 |
| `Display` | 三块显示面（卡带纹理视图 `screen` / 合成前底图 `base` / 主机 chrome `chrome`），合成顺序由 `compose_frame` 描述 |
| `Surface` | 网格上的一块**可写矩形**（内容区 / 侧栏面板 / 卡带绘制区域）：越界裁剪、透明底、宽字符占格的**唯一一份规则** |
| `Input` | 统一输入队列。物理键盘与 agent 注入在此汇流（**没有手柄支持**），消费者无从分辨来源 |
| `Audio` | 音频子系统：软件混音（波形/包络/扫频/噪声/音序器/采样），三层音量 |
| `core/ui` | **旧**界面绘制原语：边框/菜单/进度条/正文/精灵/导航——低层保留给旧 API 与特效；新界面用 `ui/` 层（见下） |
| `effects` | 仪式感动效：插卡电压闪烁、拔卡画面收缩 |
| `crt` | 显像管参数与档位（扫描线/孔径格栅/辉光/亮度补偿） |
| `text` | 文本工具：UTF-8 码点解码、显示宽度（全角算 2 格）、截断/折行/补齐/居中、删除事件约定 |
| `text_input` | 界面文本输入缓冲：过滤、退格（按码点）、限长、计数——输入进入界面的唯一入口 |
| `font_files` | 字体方案目录里的字体文件枚举与**默认回退顺序**（纯路径，不加载字形）：内容包扫描与字体加载共用，二者不必互相依赖 |
| `ui::ScreenStack` | 通用屏幕栈：push/pop/reset、模态标记、on_enter/on_exit；Shell 浮层导航已接入 | 纯数据结构，不依赖 shell/app |
| `screen_text` / `screen_draw` / `screen_store` | Screen 的三个关注点：文本导出、写入/替换语义（friend Writer）、存储与只读视图；`Screen` 变薄门面 |
| `defaults` / `version` | 跨模块常量与产品信息的**单一来源** |

`App` 不在 core（见上「app —— 组装层」）：core 只放与设备/内容无关的模型与工具。

`Screen` 是逻辑与渲染之间的核心抽象：一个二维字符网格（字符 + 前景色 + 背景色）。
**渲染器只是网格的消费者之一**；文本导出器是另一个消费者（headless 模式下是唯一消费者）。
任何代码都不允许"往屏幕上画东西"，只能"往网格里写字"。

`Surface` 是网格上的**一块面**：卡带的内容区、侧栏面板、卡带的绘制区域都是它的实例。
三者真正的差别只有"原点在哪、写到哪为止"，写入规则（越界怎么裁、省略底色是什么意思、
宽字符占几格）必须一致，所以只写一份——分别实现会让同一句 `fill` 在三个面上给出三种行为，
"卡带能写到机身装饰上"那类漏洞就是这么来的。

### render —— 渲染层

读取 `Screen` 网格 → 字体图集采样 → 全屏 CRT 后处理：**扫描线 / 孔径格栅 / 字符辉光 /
亮度补偿 / 色调**（没有暗角与几何畸变）。

三条强度由机器档位给出（`core/crt.cpp` 的档位表）；palette 内容包可声明自己的扫描线强度
（`> 0` 时优先）与整体色调 `tint`，所以换主题会换质感。扫描线周期、暗线相位、亮度损失
系数这类结构常量集中在 `core/crt.hpp`，CPU 与 GL 两条光栅路径共用。渲染器自身不硬编码
任何"风格数值"。

### ui —— 界面组件层

**位置**：core 之上、shell / api 之下；只依赖 `core/`（`Screen` / `Surface` / `Text` /
`Color`），不碰 render / shell / api / Lua。外壳界面与卡带的 `phos.ui.render` 是它的两个
消费者——**同一套组件、布局、焦点与主题**。

**职责**：把"声明一棵元素树"变成"布局 + 焦点 + 输入 + 绘制"：

| 文件 | 职责 |
|------|------|
| `ui/element.*` | 元素种类（column / row / box / text / divider / spacer / list / stat / option / checkbox / field / bar / button / hint）、`Props`（盒模型 / 外观 / 文本 / 控件 / 定位）、`Node`（每帧重建，只描述） |
| `ui/layout.*` | 测量与排布：盒模型、grow 分配剩余空间、对齐、绝对定位；按视觉顺序收集可聚焦项 |
| `ui/frame.cpp` | 框架状态、按键和控件访问 |
| `ui/frame_input.cpp` | 排布、滚动定位、输入处理和焦点事件 |
| `ui/frame_paint.cpp` | 将排布后的节点绘制到屏幕 |
| `ui/theme.*` | 主题 token：颜色角色 + 边框 / 光标字形集 + 度量；两条派生：`theme_from_skin`（外壳）、`theme_from_palette`（卡带，与 `phos.color` 同源） |

**与旧 `core/ui` 原语的关系**：`core/ui.*` 的 9 个无状态绘制函数（`frame` / `menu` /
`bar` / `text_block` / `icon` / `navigate` …）**保留**为底层原语——旧卡带 API 与主机特效仍在
用；`ui/` 是它们之上的一层，控件自己用 `Surface` 写屏，不经过那些函数。`phos.ui` 的旧函数
（`frame` / `menu` / …）仍是原语的薄绑定，新卡带用 `phos.ui.render`。

**界面实现**　外壳与卡带共享 `ui::Node`。出厂卡带的用法可参考 [snake 的侧栏](../../package/carts/snake/panel.lua)。API 17 允许每次 `phos.ui.render` 覆盖界面颜色，节点还可单独指定边框线型、边框色、标题色与标题对齐。布局仍按一格边框计算。

**`ui/` 的改动要过外壳文本基线**：`tools/shell_golden.py` 对 8 个外壳屏做逐字节快照，
迁移或改布局前后都拿它对照（见 `tests/golden/shell/`）。

### api —— Lua 桥

`api/host_api.cpp` 负责模块注册与上下文重置。像素 UI 的 Lua 源码由 CMake 嵌入注册模块，各宿主无须读取外部脚本。`host_modules.hpp` 声明基础绑定。
显示与调色板在 `display_api.cpp`，按键、动作和输入框在 `input_api.cpp`，
文本度量、格式化与本地化在 `text_api.cpp`，系统信息、调试参数和观测在 `runtime_api.cpp`。
存档、音频、网络、图层和场景等能力各有自己的注册入口。

存档和联机共用 `core/json_lite.cpp` 的解析、转义和 UTF-8 校验工具，以及
`api/inspect.cpp` 的 JSON 到 Lua 映射。观测和联机发送在遍历 Lua 表时限制输出字节数，
前者可返回截断标记，后者必须拒绝超限消息。`api/save_api.cpp` 单独处理存档的类型约束、
共享子表计量与写入预算，提交前由 `storage/save_store.cpp` 校验最终数据。

`core/pixel_batch.cpp` 只处理半格数据与合成。批绘对象由 Lua 持有，
提交时从当前会话取绘制面，不能跨帧缓存屏幕指针。图案色表与 `ui.sprite` 共用参数解析。

### cart —— 卡带系统

`.phos` 文件读取（zip）、manifest 校验、Lua 沙箱装配、卡带生命周期管理、
存档读写（磁带码导出/导入）、覆盖层 Mod 的文件查找重定向。

### pack —— 内容包系统

统一的内容包加载器：皮肤/开机动画/配色/音效/字体共用同一套
"manifest 校验 → 资源装载 → 回退默认"机制。卡带加载器也是它的近亲，
但卡带因生命周期复杂而独立成 `cart/`。

`ContentLibrary`（`pack/content_library.hpp`）持有"本机有哪些内容包、各自选中哪一个"，
连同扫描规则与"索引 0 恒有效"的兜底（`palettes[0]` = raw、`sounds[0]` = SILENT，
skin / boot 列表为空时插入内置项）。App 只负责把选中项**应用出去**（要动渲染 / 音频设备，
是主机行为）——于是"列清单 / 按 id 定位 / 由主题解析色板"不再散落在 App 的各成员里。

字体方案的**文件枚举与默认回退顺序**在 `core/font_files`（纯路径，不加载字形）：`pack/` 用它
产出 `FontScheme::files`，`render/font` 按给定路径加载——两者因此不必互相依赖。`FontScheme` 与
`scan_font_schemes` 留在 `pack/`（内容包布局归 pack），render 不感知内容包目录。

### render/font —— 字体链与全角字符

**字体链**（`FontChain`）按 pack 产出的路径顺序加载（目录枚举与默认顺序在 `core/font_files`，render 不感知内容包布局）；封装 stb_truetype：在生效的字体方案（`theme/font/<方案>/`，
方案名取自配置 `font`，缺省 `default`）内按 `font.* → font-*` 依次取第一个含该字形的字体。
第三方头只出现在 `render/font.cpp` 内，
接口不暴露 stbtt 类型；`STB_TRUETYPE_IMPLEMENTATION` 也只在那个 TU 定义
（stb 的实现函数默认 `static`，放在别处会链接不到）。

**全角字符占两格**靠 `Cell::cols` 表达：`2` 是头格、`0` 是续格（自身无字形）。
渲染器跳过续格（整格由左邻的宽字形覆盖），`to_text()` 也不为续格产出字符，
于是"中文"在文本里保持相邻。

两条渲染路径共用同一套度量：

| 路径 | 字形来源 | 用途 |
|------|----------|------|
| `render/renderer.cpp`（GL） | ASCII 一次打包进静态区；其余码位**按需**光栅化并装入图集动态区（行式装箱，满了就告警并退占位符） | 窗口显示 |
| `render/screen_image.cpp`（CPU） | 逐格临场光栅化（同样的字体链） | 截图 |

> **画面模型**：字符网格 80×45 格 × 16px（= 1280×720），每格一个字形 + 真彩前景/背景
> （颜色不是瓶颈，分辨率与字形才是）；CRT 后处理作用于整帧。

### core/log —— 主机日志

`--log <file>` 时把主机事件写盘（时间戳 + 逻辑帧号），与 agent 的控制命令落在同一条
时间线上；`info` 只进文件，`warn`/`error` 同时打 stderr（不指定 `--log` 时行为与以往一致）。
卡带的 `phos.sys.log()` 也汇入同一文件。

### devkit —— 卡带工具链

`--pack`（目录 → `.phos`，含 manifest 与入口校验）、`--new`（从模板生成骨架）。
与运行时共用同一套卡带探测逻辑（`cart_files` + `parse_manifest`），
避免"打包器认为合法、运行时却加载失败"的分叉。

### agent —— 机器接口

命令行参数解析（headless / dump-screen / screenshot / frames 等）、
按需加载的 ImGui 调试台（反引号打开，支持运行时调参和逻辑帧采样）、
本地控制通道（NDJSON over TCP，含 `debug.set`）、日志落盘（`--log`）。
本模块**基本只读**（观测状态 + 注入输入）。**唯一会写游戏状态的入口，是卡带自己登记的可调参数**
（`phos.debug.number`）——人用面板拖、agent 用 `debug.set`，写的都是**卡带自己的变量**，
主机不为卡带内容背书，也不含任何玩法逻辑。面板关闭时释放 ImGui 上下文、字体与回调。

### shell —— 外壳

`ShellMode` 只描述系统界面内部的分支（卡带架 / 设置 / 暂停 / 错误…）；主机顶层面由 `App::Mode`
（boot / shelf / playing）表达，两者是不同粒度。层

开机动画播放、待机画面、卡带架、系统菜单（Esc 呼出）、机身装饰渲染。
shell 与卡带**地位平等**——它是主机自带的"系统卡带"，通过同一套 Screen/API 能力工作。

卡带架样式可由内容包（`shelf` 包）接管内容区绘制：`Shell` 持有一个可选的
painter 回调（`shelf::Painter`），`ShelfView.external` 标记"内容区由外部画家接管"；
App 在激活内容包时挂上回调、页面模式下每帧跑包的 Lua（组件上下文来自 `ShelfView`
+ 内容区配色），画家为空即回退内置样式。输入仍全归主机——包只画，不处理输入。

外壳模式由 `ShellMode` 枚举（`shell.hpp`）表达：`boot` / `shelf` / `settings` /
`paused` / `mods` / `tape` / `cart_error`。其中 **`mods`** 是卡带架按 `M` 打开的
覆盖层 Mod 管理器：单列勾选、**每行显示该 Mod 在 `mod.lua` 里的显示名**（缺省文件夹名），
确认后把禁用集合交回 App 写盘并（窗口路径）重启。

为保持文件职责单一，外壳按视图拆分：

| 文件 | 职责 |
|------|------|
| `shell/shell.cpp` | 外壳模式切换、暂停菜单、机身与公共装饰 |
| `shell/shell_shelf.cpp` | 卡带架输入、搜索和展示。换卡带列表或改查询时重建索引，导航与绘制使用同一映射 |
| `shell/shell_settings.cpp` | 设置页输入与意图，配置按键、存档管理和关于页的交互 |
| `shell/mods_dialog.cpp` | 模组勾选快照、滚动窗口、焦点与确认后的配置差异 |
| `shell/layout.hpp` | 全机统一的外壳布局常量（`ShellLayout`）：各模块共用一套边距，谁也不另写一份 |
| `shell/shelf_view.cpp` | 卡带架两种内置样式的渲染（列表 / 视窗轮播）；也可把内容区交给画家回调 |
| `shell/settings_view.cpp` | 设置项的布局、分区与取值显示 |
| `shell/tape_view.cpp` | 磁带码界面：状态、输入、滚动与绘制（`tape::ScreenState`），外壳只给它数据与画外框 |
| `shell/boot_view.cpp` | 没有启动动画包时的内置自检屏 |

### audio —— 音频层

miniaudio 封装：软件混音（波形 / 包络 / 扫频 / 噪声）、采样播放、曲式化音序器，
四路音量（主 / 音乐 / 音效 / 主机事件）。音源数据可来自音效内容包。
主线程分别保留宿主设置和当前音量，混音线程只读取当前值。关闭 Lua 后，`HostCartBinding`
恢复宿主最近设置，并清除脚本、场景和菜单三种暂停请求。调试台暂停和设备静音由外层宿主控制。

**线程模型（理解"为什么没有锁"的关键）**：

- **主线程只入队**：一切发声请求（合成音 / 音符 / 采样 / 采样登记 / 曲目 / 停止）都写进
  一个 SPSC 请求队列，`head` 由主线程写、`tail` 由音频线程写，靠原子发布。
  主线程负责解码和管理登记表，请求和声部持有独立的采样引用。卸载时用原子标记作废旧采样。
  主线程**绝不触碰声部表**——音频回调偶尔跑得久，也只是晚几十毫秒出声，
  游戏循环不会为"发一个音"而等待。
- **音频线程是声部表的唯一写入者**：每块混音开始前整批取走请求并落地；
  音序器（推进乐段、触发音符）同样跑在音频线程上，与请求共用一套落地逻辑。
- 64 格请求队列为停乐和全停保留最后两格，同类停止请求在饱和时合并。普通请求满载时丢弃并计入 `dropped_requests()`，避免阻塞游戏循环。
- **输出增益斜坡**：暂停/恢复、master 音量突变、`stop_all`/`stop_sample` 都走约 **6ms 线性斜坡**；
  斜坡状态由音频线程独占（普通成员，不加锁），主线程只写原子。暂停淡出期间音序器不推进，
  恢复从 0 淡入；不再用 memset 直接静音，避免硬切爆音。
- 跨线程可读的状态（是否在播、乐段序号、活跃声部数、各层音量）一律用原子量，
  状态查询读到的是快照，可能落后一块混音。

- **声部优先级/抢占**：`ToneSpec.priority`（0 氛围 / 10 普通音效 / 20 关键反馈 / 99 卡带上限 / 100 音乐内部档）。池满时只在音频线程比较：严格更低且非音乐、没在淡出的声部被 `start_voice_stop()` 6ms 淡出后让位；音乐永不被抢；被抢声部淡出期间用 8 个尾巴槽，未竞争时并发上限仍是 48。 主机事件音按 `host_event_priority` 分档（error=20、confirm/insert/eject/boot=10、key=0）。

### net —— 联机

局域网联机：TCP 星型房间 + 主机中继、UDP 局域网发现、RTT 心跳与保活，
是 `phos.net`（卡带与主机脚本唯一的联机入口）的引擎实现。
只做**传输**——连接、收发、发现、可观测；**不定义同步模型**（锁步 / 行动中继 /
主机权威由卡带自选，见 `networking.md` 第九节）。联机默认关闭：卡带不调用
`host`/`join` 就完全休眠（不占端口、不起线程）。底层 socket 落点在 `platform/socket.*`。

### platform —— 平台层

窗口（GLFW）、文件对话框、路径处理、**socket**（`platform/socket.*`：WinSock/POSIX
的唯一落点）、**重启自身**（`platform/relaunch.*`：Win32 用 `CreateProcessW` 另起一个新实例，
供"改动的 Mod 启用集需重启生效"用）等 OS 相关资源的唯一聚集地。

## 三、仓库目录结构

```
phosphor/
├── CMakeLists.txt
├── CMakePresets.json      # 构建预设，参见 release.md
├── .github/               # CI 在 Windows MinGW64 上构建并运行无头回归
├── .gitignore             # 忽略构建产物与运行期生成物
├── docs/                  # 文档：根级 = 发行文档（玩家 / 卡带作者 / API 参考）；
│                          #        engine/ = 引擎实现文档（你正在读的这些，不随发行包）
├── extern/                # 全部第三方依赖（glfw/glad/imgui/lua/sol2/stb/miniaudio/miniz）
├── src/                   # 主机源码
│   ├── main.cpp
│   ├── app/               # 组装层：App 生命周期 / 主循环 / 各子系统接线（唯一知道全层）
│   ├── engine/  core/  api/  cart/  storage/  ui/  net/  platform/  render/
│   ├── shell/  agent/  pack/  devkit/  cli/
│   └── player/  web/  android/
├── package/               # 程序包内容源（构建时同步到运行目录）
│   ├── carts/             # 每张出厂卡带一个目录，具体清单见各子目录的 manifest.lua
│   ├── theme/             # 出厂内容包：skin / cabinet / boot / shelf / palette / sound / font，另有 icon 窗口图标
│   ├── devkit/            # 模板卡带 / phos.lua 注解 / 说明
│   └── mods/  saves/      # 覆盖层与存档目录（各带 README 引导）
├── tools/                 # Editor、SDK、MCP、导出工具与验证脚本（Python）
└── build/                 # 构建输出（同时就是可直接运行的程序包目录）
```

## 三之二、构建目录（`build/`）里有什么

`build/` 同时承担两个角色：CMake 的输出目录 + 可直接运行的**程序包目录**。
按来源和是否可重建区分以下五类文件。

| 类别 | 内容 | 能不能删 |
|------|------|----------|
| CMake 产物 | `CMakeCache.txt`、`CMakeFiles/`、`build.ninja`、`cmake_install.cmake`、`compile_commands.json`、`lib*.a`、`phosphor-shell.exe` | 删了要重新构建 |
| 构建时同步 | `carts/`、`devkit/`、`theme/`、`mods/`、`saves/README.txt`、`docs/` —— 每次构建从 `package/` 与 `docs/` 同步而来（逐文件，规则见 `tools/sync_package.cmake`） | 可删，下次构建自动回来 |
| 运行期生成 | `config.json`（机台设置）、`saves/*.sav`（你的存档） | **保留**（删除会丢失设置与纪录） |
| 测试输出 | `tests-out/<专项>/` | 仓库根执行 `python tools/clean.py --dry-run` 预览已登记的临时目录，退出测试后用 `--apply` 删除。保留 SDK、安装验收、工具链、模拟器及未知目录 |
| 玩家文件 | `shots/`、`recent.txt` | 清理工具保留 |

修改卡带和内容包时编辑 `package/` 下的源码。同步器会跳过本地已改动的运行副本并告警，
此时应先比对和移回所需改动，避免测试与发行使用了不同代码。

`tools/phos.py` 的 Host 默认隔离设置、存档和最近记录。直接驱动程序时可分别传入
`--config`、`--save-dir` 和 `--recent` 指定测试路径。

## 四、程序包（分发形态）结构

Setup 从单独组装的安装树复制文件。完整清单见安装根目录的 `MANIFEST.txt`。`version.json` 记录提交、产品版本和 API 世代。

```text
PHOSPHOR/
├── shell/                 游戏机、carts、theme、mods
├── editor/                原生 Editor 入口
├── cli/                   CLI、Player、原生 MCP 入口
├── sdk/
│   ├── devkit/            卡带模板、示例、Lua 注解、Python 控制客户端
│   ├── project/           项目级启动器与验收计划
│   ├── runtime/           Editor、项目命令与 MCP 共享的冻结工具
│   ├── web/               JS、Wasm 与页面模板
│   └── android/           Java 入口与两种 ABI 运行库
├── docs/                  离线使用文档
└── licenses/              第三方许可
```

原生程序由 `platform/paths` 确定位置。Python 使用 `tools/product_paths.py`，从冻结入口自身推导安装根。`%LOCALAPPDATA%\PHOSPHOR` 保存个人数据、项目库和固定 MCP 入口。启动器按用户登记启动共享运行环境，MCP 一次绑定一个项目。详见[维护与安装](installation.md)。

外观包由 `src/pack/` 扫描；机壳、启动动画和卡带架分别由 `src/app/` 下的
`cabinet_playback`、`boot_sequence` 和 `shelf_playback` 接入。扫描成功不保证脚本能运行。
用 `--check-packs` 检查声明、引用和开机首帧，用 `tools/theme_smoke.py` 验证实际播放、
机壳开孔与游戏配色隔离。各包的入口和回退行为见 [外观包指南](../content-packs.md)。

## 五、构建约定

- CMake ≥ 3.28。桌面目标使用 Windows MinGW-w64 和预编译 GLFW。CI 只验证该组合。
  嵌入、Web 与 Android 的目标在桌面依赖装配前返回，各自的构建条件见目录首页
- C++17 标准锁定（`CXX_STANDARD_REQUIRED`）
- 开启 `CMAKE_EXPORT_COMPILE_COMMANDS`，供 clangd 提供 IDE 智能
- 第三方依赖一律从 `extern/` 引用（GLFW 使用 `lib-mingw-w64` 预编译库），不使用系统级安装
- Lua 源码作为静态库目标编译（排除 `lua.c` / `luac.c`）
- 构建后同步内容源到输出目录。本地修改过的运行副本会被跳过，开发时只编辑源码。

## 六、演进预留（现在不做，但不许堵死）

- 渲染后端抽象（**目标，未做**）：当前是具体的 `Renderer` 类，直接绑定 OpenGL 与内联
  shader；对外只有 `draw(Screen)` / `draw_layers` / `draw_overlay` / `read_frame` 这类
  网格级方法，没有"后端接口"这一层抽象。换 Vulkan 需先把"网格 → 顶点 / 纹理"的中间层抽出来
- API 注册表开放：为主机插件（Lua Plugin）预留
- Input 多源已完成于架构期（agent 需求倒逼），不得退化为直接读 GLFW
- 控制通道协议版本号从 v1 开始携带，便于日后兼容演进
- 联机传输后端：`net` 内部按"可换成可靠 UDP / 加中继服务器"设计，`phos.net` 接口不变；
  本世代为 TCP 房间 + UDP 发现（见 `networking.md`）
