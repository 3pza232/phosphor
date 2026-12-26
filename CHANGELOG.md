# CHANGELOG

本文件记录面向卡带作者与发行版的**可见变化**；逐条实现细节见提交历史与 `docs/engine/acceptance.md`。
版本号与 `phos_api` 世代以 `src/core/version.hpp` 和 `docs/api-reference.md` 为准。

## 1.6.0

- 新增独立像素机壳包、凸面与平面玻璃及无边框选择。F2 可切换，F5 重载。旧字符机壳仍可用。
- 默认开机和藏带室改用像素图层。画布上限提高到 960 × 540，单脚本总像素预算保持不变。
- 游戏从 `manifest.lua` 的 `colors` 取色。未声明的卡带使用内置固定色。换主机主题不再重染游戏。
- `state.query.viewport` 给出逻辑窗口尺寸和游戏区坐标。截图包含机壳，字符网格不含像素机壳。

## 1.5.0

- API 11 支持共享 PNG 图集、关键帧事件、按视口裁剪的瓦片地图、碰撞快照、缓存遮挡的光源与粒子池。
- 增加画布资源统计和色板缓存键。优化无缩放的不透明像素拷贝。
- DevKit 增加可玩的“余晖中继站”示例与源码、打包版的完整流程回归。

## 1.4.0

- API 10 增加独立 RGBA 画布、PNG 图集、逐帧动画索引、网格遮光和带深度的三角形。半格批绘现在也可提交到图层或区域。
- 新增摄像机、数学函数、碰撞与射线查询。合成音和采样支持左右声像，采样可调播放速度。
- 新增棱镜示例 `devkit/examples/prism`，补全声明式 UI 类型、支持语义色名和分组换行的操作提示，并加入截图和窗口的像素合成测试。

## 1.3.0

- API 9 新增 `phos.screen.pixels()`，支持透明多色半格精灵、镜像、染色和批量提交。《烬海行者》已接入。
- 建卡模板包含可试玩的短局、暂停、重开和观测。仓库新增 `tools/cart_verify.py` 验证源码与单文件包。
- 静态检查覆盖未加载模块的 Lua 语法，打包时自动排除卡带中的 `dev/` 目录。
- 卡带架导航和绘制复用搜索结果。修正窗口模式提前退出时的回调清理。

## 1.2.0

- 新增《潮汐邮差》和《烬海行者》。后者支持三栏存档、套装、四王连战和多周目。
- 统一开发、测试和发行的构建路径，发行包只收集运行所需文件。

## 1.1.1

- 《视界线外》增加回港仪表、辐射倒计时和行动消耗预览。

## 1.1.0

- 十套外观加入主题风景，调整十六种开机画面与浅色屏幕的 CRT 效果。
- API 8 提供主题语义色和混色。五张卡带适配浅色背景，操作提示按区域归并。
- 卡带专项测试和历史设计稿移至 `tests/carts/`。

- 默认机身采用暗绿磷光与琥珀指示灯。内置卡带架新增待机音乐，主机六种机械事件音跟随音效音量。
- 修正音序器的重复起音，连续延音只使用一个声部。五张重点卡带更换配乐。
- 《球球大作战》新增双模式、营养潮、冲刺与吸附。开局八秒内或结算时按 Y 可在两分钟竞赛与无尽生存之间切换。
- 《视界线外》新增独立自动续玩的短篇《回港窗口》。前往原篇可继续使用八章剧情的旧存档。
- 《荧光地牢》加入遮灯与闪光。《磁芯防线》加入与空袭共用冷却的局部超频。《炮兵对战》普通弹和集束弹支持定时空爆。联机请使用相同版本。

- 新版 P-1 开机动画、余电橱窗、卡片墙和 12 张卡带图标。设置改为双栏，显示主题与字形预览、快捷操作。
- 磁带码保存卡带 ID、类型和校验和，兼容旧文本码。导入损坏数据和切换槽位失败时保留原进度。旧主机不能读取新版磁带码。
- 新增 `phos.save.write_many` 批量提交接口。《视界线外》一次保存进度、设置和摘要。
- 分离主机显示数据与渲染、卡带架脚本与游戏会话。主机和单元测试共享 core、ui、shell 静态库。

## 1.0.1（2026-11-02）

### 新增

- 出厂卡带《视界线外 / BEYOND THE EVENT HORIZON》：8 章、59 场景、4 个真结局 + 2 个失败结算，
  约 2.1 万中文字符；站点探索 + 资源压力 + 电力配给/信号解调小游戏；极缓深空环境音。
- 该卡带只随发行包提供游戏内容（无 design/qa 开发文档）；源码版保留在 `build/carts/`。

### 修复

- 卡带历史面板：改用 `phos.ui.region` 裁剪，文字不再越出面板；最新一行固定底部，
  翻到顶部第一行完整；B 关闭不再闪退/重开。
- 开始界面提示溢出、对话底栏提示位置、选项出现时被 A 直接选掉、人名居中等问题。

## 1.0.0（2026-11-01）

### 平台与工程

- 内容根按 **exe 所在目录**解析（`--root` 可覆盖），绿色免安装；DevKit 资源缺失时回退 exe 目录。
- Windows + MSYS2 CI：构建、单测、14 项无头门禁（含 include 方向、API 一致性、内容包校验、便携启动）、
  性能预算与像素基线（非门禁）报告。
- 文本 golden（外壳 8 屏）+ 像素 golden（7 场景，含设置/Mod/磁带码/UI 示例）作为回归对照。
- `--check-cart`（manifest/入口/隐式全局/阻塞调用）与 `--check-packs`（六类内容包 error/warn，
  退出码 2）静态检查；`tools/release_check.py` 汇总发布前检查。
- 发行：`tools/package_release.py` 生成带清单/校验的 win64 zip；Debug/Sanity preset。

### 声明式 UI（`phos.ui` v2）

- 每帧声明元素树 + 引擎持有状态：column/row/box/text/divider/spacer/list/stat/option/checkbox/field/bar/
  button/hint/table/grid/scroll；padding/margin/gap/Box model；主题 token（颜色/字形/度量）。
- 焦点二维导航、按键重复（300ms + 3 帧/格）、模态捕获、`input=false` 只读屏。
- Scroll：纵向/横向（`scroll`/`scroll_x`）、视口裁剪、焦点自动跟随、位置指示条（可关）。
- Table：列宽基数 + 自适应列摊余量、列对齐、超长省略；Grid：`cols` 等宽分行、margin 语义。
- `phos.ui.toast`、`phos.ui.line/outline/circle` 几何原语（预裁剪/有界半径）、sprite 亮度；
  skin.lua 可选 `ui` 字形/度量覆盖（UI 主题包）。
- 外壳 7 屏（开机/卡带架/设置/暂停/Mod/磁带码/错误）全部由组件树绘制；`ui::ScreenStack` 表达浮层导航。
- `sprite`：UTF-8 字符键、solid 实心模式（按显示宽度填色）、brightness/step 语义定稿。

### 场景与卡带

- `phos.scene` 场景栈（push/pop、modal、pause_world、audio_pause、生命周期），11 张出厂卡带全部迁移；
  暂停/浮窗不再各自维护 paused 与音频开关。
- `phos.observe`（函数字段、查询时求值）、`phos.score`（TOP N/坏档容错）、`phos.lang.shared`、
  `phos.text.score|clock|percent`、`phos.save` 槽位 0..9。
- 异步联机 `discover_async`/`join_async`（不阻塞；`connect_failed` 带 reason）。

### 存档

- `PHOSPHOR-SAVE 2` 容器：magic + 版本 + 卡带 id + CRC32、原子写、旧档自动升级 + `.v1` 备份、
  坏档只读、跨卡带拒绝。
- 值类型保真：文本/数字/布尔/**表**（嵌套对象/数组，深度 ≤8，非法值拒绝）；磁带码仍走文本语义。

### 音频

- 暂停/恢复/停止/master 突变的 **6ms 线性斜坡**（消爆音）；声部优先级/抢占（48 + 8 尾巴）；
  music/sfx/ui 三路总线；ducking（`phos.audio.duck`）；`phos.audio.music_state()`。
- 主机事件音分档（错误/确认/插拔）走 UI 总线，不再被氛围音挤掉。

### 输入与外壳

- 窗口失焦释放全部按键；F2 设置、F1 关于、F3 存档管理、F5 内容包热重载、F12 截图（`screenshots/`）、
  反引号键打开调试台。
- 设置搜索（`/` 过滤、Esc 先退搜索）；关于页（版本/按键/内容根/致谢）。
- 内容包可选 `phos_api` 版本声明（过高版本跳过并 warning；check-packs 报错）。
- 动作映射 `phos.input.action`（动作→多键、默认同名、随卡带生命周期清理）。
- 按键重绑定：设置 F4（config.json 的 `input_bindings` 物理键→虚拟键；冲突覆盖提示）。
- 设置屏主题样张（当前主题色板/字形/文字/选中/BAR 即时预览）。
- 手柄：GLFW 标准布局 → 现有虚拟键（摇杆死区 0.35、热插拔、键盘/手柄共存、失焦释放）。
- 磁带码集中入口、存档管理入口（本版新增）；磁带码 Y 复制 / P 粘贴（系统剪贴板）。

### 修复

- 窗口模式按任意物理键崩溃（Window 移动构造/赋值后，handlers 里的键盘/手柄按键集指针仍指向旧对象，
  首次按键 0xC0000005）；控制通道注入与 headless 不受影响。

### 内部结构

- App 拆出 `app/` 组装层与 DisplayState/FontState/SoundState/ShelfPlayback/BootSequence/TapeGlue/
  AgentController（21 分支命令与状态快照）；core 不再反向 include 上层。
- Screen 拆为 screen_store/screen_draw/screen_text；HostContext 脚本字段由 `HostCartBinding` 拥有卡带生命周期。
- 存档 v2、`json_lite` 严格化（转义/代理对/数字/深度/非有限数拒绝）。
- `FrameView` 统一 present/CPU 截图的「面/层/覆盖物」决策（绘制列表/文本投影仍待做）。

### 已知限制

- 音频无 CI 设备/单测；流式采样、渲染三路径收口（FrameComposer）未完成。
- 像素 golden 非门禁（跨机字体差异）；JSON 解析仍保留宽松容错。
- towerdef 4096 字节/值上限在极后期高密度局可能逼近；`mods/towerdef-build-pause` 仍为整文件 fork。
