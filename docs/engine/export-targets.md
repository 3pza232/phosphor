# Web 导出与其他平台

Windows x64 支持[单个 EXE 和游戏 ZIP](../devkit.md#导出独立游戏)。Web 单 HTML 为实验功能。Android 原生包与广告平台适配尚未交付。

## 导出离线网页

先完成仓库根目录的 `cmake --preset dev` 和 `cmake --build --preset dev`，准备好 `build/phosphor.exe`、Python 与 Pillow。在已激活 Emscripten SDK 的终端中执行下列命令。本次使用 Emscripten 4.0.23、CMake 与 Ninja，交叉编译单独放在 `build/web/`，不要在浏览器工具链中重配桌面目标。

```powershell
emcmake cmake -S . -B build/web -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/web --parallel 4
python -m pip install fonttools
python tools/export_web.py --cart package/devkit/examples/bankshot
```

用浏览器直接打开 `build/tests-out/exports/bankshot-web.html`。无需服务器，也可以将其作为独立页面部署。`--cart` 接受卡带目录、出厂卡带 ID 或 `.phos`。`--out` 指定卡带目录以外的 HTML，已有文件需要 `--force`。`--lang en` 选择英文，`--title` 覆盖网页标题。

- **工作台**　执行 `./build/phosphor-builder.exe --edit`，选中卡带，在「导出游戏」中选择「Web 网页」。工作台和命令行共用 `build/web/phosphor_web.js`、`.wasm` 与 `tools/web_player.html`。引擎变更后重新构建 Web 目标。
- **字体**　安装 fontTools 后按卡带中 Lua、地图、文本、JSON、CSV 的字符集裁剪中文字体。动态生成的字符可能缺失，可勾选完整中文字体或加 `--full-font`。没有 fontTools 或待扫描文本超过 16 MiB 时自动保留完整字体。打包 Builder 前安装 fontTools 才会随工具带上裁剪功能。
- **运行**　`src/web/entry.cpp` 通过 [Runtime](../../src/engine/runtime.hpp) 运行同一张 Lua 卡带。HTML 内嵌运行库、字体、许可和卡带，需要支持 WebAssembly、DecompressionStream 和 Canvas 2D 的浏览器。每秒 60 个逻辑步，一次最多补 4 步。按 80×45 网格映射指针，画面固定为 640×360。模拟方向键、A/B/X/Y、Enter 和 Shift，触屏可使用屏幕按钮。默认静音，点「静音」开启声音。失焦、后台和手动暂停时停止推进并释放按键。
- **存档**　浏览器允许时，每两秒及切换页面时将已修改的存档写到本地存储，按卡带 ID 和槽位区分。同源同 ID 可能共用存档。禁用存储、空间不足或本地文件策略受限时，只保证会话内可用。关闭进程可能丢失最近的更新。
- **局限**　不包含主机外壳、控制通道、桌面联机和输入法。触屏按钮不会自动覆盖所有键盘操作。贴图组在每次 `poll()` 时最多解码一张新图，大图仍可能阻塞该帧。完整游戏需在目标设备上逐张验收。

## 浏览器验收

```powershell
python -m pip install playwright
python tools/web_smoke.py --channel chrome
python tools/web_smoke.py --channel msedge
```

使用本机已安装的浏览器。测试离线打开《折光航道》，用键盘和模拟触屏验证暂停、失败、三次反射、通关、旋转屏幕和重开。《蜂球》覆盖鼠标瞄准、滚轮调力、首关清台和贴图复用。临时打包的 API 16 卡带还会验证贴图组去重、取消、失败释放及刷新后读档。输出位于 `build/tests-out/web/`。

`window.phosphor.observe()` 读取游戏自报状态。`window.phosphor.stats()` 返回最近最多 240 次呈现的耗时、暂停、音频设备和存储状态。报告统计逻辑推进、CPU 光栅化与 `putImageData` 调用，不含浏览器合成、实际显示等待和输入延迟。桌面浏览器触屏模拟无法反映真机性能。

## 后续目标

1. **浏览器兼容性。** 验证移动设备上的内存、音频手势、输入法、存档与长时间运行。640×360 的 RGBA 帧约 0.88 MiB，60 帧每秒仅一次整帧复制就约 52.7 MiB/s。按实测结果决定是否需要优化上传。
2. **可玩广告。** 从普通网页中抽取独立、无联机、无账号、无存档依赖的短关卡。把体积、点击、横竖屏、可见性、首次交互和声音规则放在各平台导出器内。普通网页能玩不代表广告 WebView 能运行。先以小型样例验证兼容性，再决定是否需要更小的 JS 播放器。
3. **Android 原生应用。** 复用 CMake 运行库，以 [Android GameActivity](https://developer.android.com/games/agdk/game-activity/get-started) 和 NDK 接入生命周期、输入和原生渲染表面。适配 APK assets 与内部存储，处理暂停、进程重建、音频焦点和多点触控。先做可安装的调试 APK 与真机回归，再做签名、AAB 和目标商店验收。

## 广告平台需要不同的输出

| 目标 | 交付与约束 |
|---|---|
| [Google Ads 应用广告系列](https://support.google.com/google-ads/answer/9948381?hl=en) | 上传 ZIP，按 5 MB、512 文件控制上限，声明方向并做自适应布局。即使所有内容可放进一个 HTML，上传时仍按 ZIP 交付 |
| [AppLovin 可玩广告](https://support.applovin.com/en/growth/promoting-your-apps/welcome-to-applovin/creative-specs-and-guidelines) | 单 HTML，最多 5 MB，内嵌资源，不发外部请求。兼容横竖屏、MRAID 2.0 就绪和点击跳转，首次交互前静音，隐藏后停声，不能首击自动跳商店。WebGL 失败要有可用界面 |

Google 的[应用广告素材文件类型说明](https://support.google.com/google-ads/answer/12771973?hl=en)没有列出独立的 `.wasm`、`.phos`、`.lua` 或 `.otf` 文件。不能把普通 Web 构建目录直接压缩后当成合规素材。是否支持目标运行时需通过广告校验器和真实 WebView 实测。[Google 交互广告说明](https://support.google.com/google-ads/answer/9981650?hl=en)给出了退出接口及平台按钮的选项。

本仓库 `package/theme/font/default/font-cn.otf` 为 16,414,944 字节，单独用 zlib 最高压缩等级仍约 13.46 MB，直接 Base64 编码约 21.89 MB。完整字体单项已经超过两种广告的预算。当前 Web 导出已支持按文本裁剪。投放前仍需检查动态文字、字体许可和平台校验结果。对最终压缩包或最终 HTML 的字节数验收，计入运行时、解码器、全部内嵌数据与素材声明。
