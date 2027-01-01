# 微信与抖音小游戏工程（实验）

源码工具可从同一张卡带导出两个独立的小游戏工程目录。首个验收对象是 Bankshot。当前支持离线横屏、屏幕方向键与 A/B/X/Y、前后台暂停恢复。Editor 与安装版命令行共用源码导出器，支持引擎混音和本地存档。详见[导出位置与小游戏](../devkit.md#导出位置与小游戏)。

## 生成与复测

按[离线网页构建说明](export-targets.md#导出离线网页)准备桌面 CLI、Emscripten、`build/web` 和 fontTools。在仓库根目录执行：

```powershell
cmake --build build/web --target phosphor-mini --parallel 4
python tools/export_mini.py --cart package/devkit/examples/bankshot --target wechat
python tools/export_mini.py --cart package/devkit/examples/bankshot --target douyin
```

分别将 Bankshot 项目下的 `build/wechat/bankshot-wechat` 和 `build/douyin/bankshot-douyin` 作为小游戏项目导入对应开发者工具。选择包含 `game.js` 的目录。默认渲染 640×360，可用 `--resolution 960x540` 修改，触控位置仍按逻辑网格计算。用 `--appid` 指定项目 ID，留空则在工具内选择。用 `--out` 指定新目录，已有工程不会被覆盖。`--lang en` 启用英文。导出时按原始文件合计检查 4,000,000 或 20,000,000 字节的单包预算。

1. 离线检查需要 Python Playwright 与 Chrome。运行 `python tools/mini_smoke.py`，用替身提供平台 API，实际执行导出入口、Wasm 和卡带，通过屏幕按键走完一局。两平台起始和通关截图在 `build/tests-out/mini-smoke/`。
2. 在每个开发者工具中单独编译，确认中文和按键显示。先按 B 发射，未命中后按 B 重试。依次按 A、右、右、A、B，让光束经三次反射点亮目标。确认显示「航道接通」和 HIT 03，按 B 重玩。在飞行中切后台再恢复，检查是否跳步或残留按压。
3. 两个 IDE 和各自客户端的结果分别记录。离线检查不覆盖平台编译、资源过滤、模拟器与真机 API 差异。

## 开发者工具实测

2026-12-31，微信 2.02.2612020 Stable 与抖音 V4.5.6 分别从「小游戏」导入 Bankshot，使用测试号。两个横屏模拟器均通过屏幕按键完成未命中、重试、三次反射通关和重玩。切后台恢复只完成了离线验证。真机包尚未验证。

旧微信工程若出现在「小程序」列表，检查 `project.config.json` 中的 `compileType`。改成 `game` 后核对运行窗口顶部的「小游戏模式」。列表可能保留首次导入的类别。同一目录无法重复导入时，可将修复后的工程导出到新目录再从「小游戏」导入。

## 音频与存档

[小游戏宿主](../../tools/mini_host.js)用微信 createWebAudioContext 和抖音 getAudioContext 播放 48 kHz 双声道。每步拉取 800 帧，静音块不创建播放节点，后台停掉排队片段。系统音量不变。开发者工具独立探针测得短音频片段均触发结束回调。音质、连续播放的延迟与真机兼容性仍需测试。

存档先写 Wasm 内存文件系统。启动前从平台同步存储读取 0 到 9 号槽。每两秒及隐藏时根据原子替换后的 inode 写回有变化的槽。启动时读失败或回写前检测到外部变更的槽，本次不再回写。平台没有跨实例事务，检查与写入之间仍可能出现竞争。写失败保留脏状态再试。平台限制独立于卡带写入返回值。两个模拟器重编译后分别读回 0 号与 2 号槽计数。离线回归另测中文、额度不足和读取失败。

## 项目约定

[导出器](../../tools/export_mini.py)设置 `deviceOrientation = landscape`，保留 16∶9 游戏区。[共享宿主](../../tools/mini_host.js)在首个 Canvas 显示游戏和按键，复用第二个 Canvas 上传像素。逻辑按 60 Hz 推进，单帧最多补四步。隐藏时释放输入，恢复时清空积压时间。

| 约定 | 微信 | 抖音 |
|---|---|---|
| 项目入口 | 选择「小游戏 → 导入」，按[微信官方示例](https://github.com/wechat-miniprogram/minigame-demo/blob/master/project.config.json)设置 `compileType` 为 `game`。旧值 `minigame` 在开发者工具 2.02.2612020 会显示「小程序模式」 | [项目目录规范](https://developer.open-douyin.com/docs/resource/zh-CN/mini-game/develop/guide/dev-guide/bytedance-mini-game)，按[工具说明](https://developer.open-douyin.com/docs/resource/zh-CN/mini-game/develop/dev-tools/mini-app-developer-instrument)选择小游戏，项目配置独立生成 |
| Wasm | [WXWebAssembly](https://developers.weixin.qq.com/minigame/dev/guide/performance/perf-webassembly.html)，基础库 2.13.0 起，Brotli 需 2.14.0 起 | [TTWebAssembly](https://developer.open-douyin.com/docs/resource/zh-CN/mini-game/guide/minigame/optimization)，基础库 3.7.0.0 起支持包内 Wasm 和 Brotli |
| 当前普通项目预算 | [主包 4M，总包 30M](https://developers.weixin.qq.com/minigame/dev/guide/base-ability/code-package.html) | [不分包 20MB，分包后主包 4MB，常规总包 20MB](https://developer.open-douyin.com/docs/resource/zh-CN/mini-game/develop/guide/basic-function/subpackages/introduction) |
| 性能时钟 | [Performance.now](https://developers.weixin.qq.com/minigame/dev/api/base/performance/Performance.now.html) | [tt.getPerformance](https://developer.open-douyin.com/docs/resource/zh-CN/mini-game/develop/api/javascript-api/foundation/performance/tt-get-performance) |

两家性能接口的文档单位均为微秒。传给 Emscripten 的 `performance.now()` 要用毫秒，分别核对模拟器和真机的单位。动画回调时间戳须单独校验。平台规则可能调整，最终核对相应工具实际编译后的包体和资源清单。

生成的目录包含以下内容。

```text
project.config.json    平台项目配置
game.json              运行配置
game.js                启动选定的 wx 或 tt 适配器
runtime/
  host.js              共享时钟、显示、输入、生命周期和文件映射
  engine.js            Emscripten 模块
  engine.wasm          未压缩运行库
assets/
  game.bin             原样存放卡带，映射为 /game.phos
  font.ttf             映射为 /font.ttf
  cjk.bin              裁剪后的字体，映射为 /font-cn.otf
licenses.txt           随附许可
```

微信资源白名单中没有 `.phos` 和 `.otf`，两家都列出了 `.bin`。用二进制资源承载原有数据，启动时从包内读取，无需请求网络或动态下载游戏脚本。必须核对打包后文件确实存在，开发者工具能读取源目录不足以证明预览包完整。

## 早期运行库实验（273325c）

复用 [Web 入口](../../src/web/entry.cpp)、[卡带打包](../../tools/export_game.py)与[字体裁剪](../../tools/export_web.py)。复用原始 Emscripten 对象文件，单独链接小游戏版本。Web 保持原有构建参数。两端均用 [Module.instantiateWasm](https://emscripten.org/docs/api_reference/module.html#Module.instantiateWasm) 将包内路径和 imports 交给平台加载器。失败时显式终止启动、展示阶段与错因，不能只等待成功回调。

本机 Node 24.13.1 的隔离 JS 上下文移除 DOM、浏览器下载和标准 WebAssembly 全局变量。外部测试加载器按包内相对路径调用 V8，Brotli 在测试加载器解压。使用 Emscripten 内存文件系统加载卡带、字体。该实验不模拟平台编译器、真实 Canvas、文件系统权限、音频或 GPU。

- 原 Web 产物分别在缺少 TextDecoder、BigInt64Array、performance 时启动失败。基于本地工具链增加 `-sTEXTDECODER=1 -sWASM_BIGINT=0 -sDYNAMIC_EXECUTION=0` 后，保留毫秒时钟即可在无前两项的测试环境中运行。兼容版 JS 和 Wasm 合计增加 5,773 字节。
- 16 张出厂卡带、9 个 SDK 示例均通过装载和绘制。Bankshot 用按键跑完瞄准、失败、再发射、飞行和三次反射获胜，普通和 Brotli 两种载入的末帧 RGBA 相同。其他样本只检查前三步后的画面，未遍历玩法。三种构建对同一个样本的输出摘要全部相同。
- 兼容版本仍包含批量内存、饱和转换等指令。备用方案使用 Binaryen 降级并经 `--mvp-features` 校验，Wasm 从 2,018,355 增至 2,081,425 字节。尚无证据要求两个平台都启用降级，先在 IDE 和真机定位具体不支持的功能。
- 开音频试验实际返回静音。现有 miniaudio 的浏览器路径依赖 window、AudioContext 和 createScriptProcessor，需单独核对[微信 WebAudio](https://developers.weixin.qq.com/minigame/dev/api/media/audio/wx.createWebAudioContext.html)与[抖音音频](https://developer.open-douyin.com/docs/resource/zh-CN/mini-game/develop/guide/basic-function/audio)。首个验证包允许明确标注静音，正式可玩验收需单测声音、暂停及恢复。

### 包体与内存

单位为字节，包含兼容版 JS、Wasm、卡带、两份字体和许可。未含新宿主、配置和平台编译开销。右列只对 Wasm 做 Brotli 质量 9 压缩。

| 样本 | 原始合计 | 压缩 Wasm 后合计 |
|---|---:|---:|
| Prism | 2,195,319 | 680,936 |
| Bankshot | 2,195,928 | 681,545 |
| Leviathan | 2,308,934 | 794,551 |
| Bumble，25 个样本中最大 | 3,174,422 | 1,660,039 |

完整中文字体单独占 16,414,944 字节。默认裁剪，允许补充动态字符集。大项目需在导出前核算主包，超预算给出分项与分包建议。不能静默回退完整字体。Wasm 线性内存观测值均为 20.25 MiB，进程总内存还包括 JS、图形缓冲和其他分配。

## 早期实施计划（历史记录）

1. 并行验证两个最小工程。用相同 Bankshot、真实平台路径加载、二进制读包和屏幕 Canvas。分别记录冷启动、首帧和错误提示。固定 640×360 RGBA 每帧 921,600 字节，60 帧每秒约 55 MB。优先试单纹理复用并以实际帧耗决定渲染方式，内存增长后重建像素视图。
2. 公共宿主按 60 Hz 固定步长推进，限制追帧，保留触控 ID、安全区和 80×45 坐标映射。后台暂停并释放输入，恢复时清掉积压时间。按项目、卡带 ID 及槽位隔离存档，验证写入失败、重启读回和声音。
3. 做成共享 Python 导出器，接入[安装版 CLI](../../tools/installed_tools.py)和 [Editor](../../tools/editor_export.py)。Editor 只新增一个「小游戏」入口，内部选择平台，继续沿用工作区或 Git 快照。源码、安装版、命令行共享预检和错误定位，MCP 如扩展则调用同一实现。
4. 验收分层记录离线结构检查、两个 IDE 导入与编译、各自客户端扫码实跑。用 Bankshot 验证完整一局，用含中文和存档的游戏验证读写，再用 Bumble、Leviathan 检查包体和长尾。离线测试不能替代 IDE，IDE 通过不能替代真机。发布资质、商业能力及审核另行确认。
