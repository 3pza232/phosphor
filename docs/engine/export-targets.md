# 跨平台导出评估

当前可交付目标是 Windows x64 的 ZIP 或单个 EXE。以下是移植设计与验收建议，尚未实现 Android、Web 或广告平台导出。平台规则可能变化，投放前应核对目标账号、素材类型和当前校验器。

## 共用边界

保留 Lua 卡带、资源访问接口、固定步长和 `phos::engine`。以 [Runtime](../../src/engine/runtime.hpp) 为边界，分别绑定平台的帧调度、触摸、文件、音频、生命周期和呈现。独立游戏无需机壳、调试台、卡带架和桌面控制通道。

- 先用已有的 `Runtime::render` 提供 RGBA 图像验证一致性，再测是否需要优化上传。640×360 的 32 位 RGBA 帧约 0.88 MiB，60 帧时仅一次整帧复制就约 52.7 MiB/s，未计光栅化与额外缓存。不能用 Windows 逻辑帧耗时推算手机帧率。
- 保持 80×45 逻辑网格。把触摸映射到游戏区，处理安全区、横竖屏、黑边、取消触点和失焦。对纯键盘游戏提供可按卡带布局的触控按钮。广告需专门设计竖屏玩法或布局。
- 分发目标按能力裁剪。当前网络实现依赖原生套接字与线程，贴图组用 `std::async`。浏览器和广告版要有异步任务的单线程实现，不能仅关闭运行时开关就假定可以链接或运行。

## 建议路径

1. **普通网页。** 通过 Emscripten 编译 C++ 和 Lua，先验证《折光航道》的地图加载、触控、三次反射及胜负重开。让浏览器调度每帧，限制后台恢复后的补帧次数。把只读资源放入虚拟文件系统，另测浏览器持久化、音频手势解锁、WebGL 丢失与降级。见 [Emscripten 平台约束](https://emscripten.org/docs/porting/guidelines/api_limitations.html)。
2. **可玩广告。** 从普通网页中抽取独立、无联机、无账号、无存档依赖的短关卡。把体积、点击、横竖屏、可见性、首次交互和声音规则放在各平台导出器内。普通网页能玩不代表广告 WebView 能运行。先以小型样例验证兼容性，再决定是否需要更小的 JS 播放器。
3. **Android 原生应用。** 复用 CMake 运行库，以 [Android GameActivity](https://developer.android.com/games/agdk/game-activity/get-started) 和 NDK 接入生命周期、输入和原生渲染表面。适配 APK assets 与内部存储，处理暂停、进程重建、音频焦点和多点触控。先做可安装的调试 APK 与真机回归，再做签名、AAB 和目标商店验收。

## 广告平台需要不同的输出

| 目标 | 交付与约束 |
|---|---|
| [Google Ads 应用广告系列](https://support.google.com/google-ads/answer/9948381?hl=en) | 上传 ZIP，按 5 MB、512 文件控制上限，声明方向并做自适应布局。即使所有内容可放进一个 HTML，上传时仍按 ZIP 交付 |
| [AppLovin 可玩广告](https://support.applovin.com/en/growth/promoting-your-apps/welcome-to-applovin/creative-specs-and-guidelines) | 单 HTML，最多 5 MB，内嵌资源，不发外部请求。兼容横竖屏、MRAID 2.0 就绪和点击跳转，首次交互前静音，隐藏后停声，不能首击自动跳商店。WebGL 失败要有可用界面 |

Google 的[应用广告素材文件类型说明](https://support.google.com/google-ads/answer/12771973?hl=en)没有列出独立的 `.wasm`、`.phos`、`.lua` 或 `.otf` 文件。不能把普通 Web 构建目录直接压缩后当成合规素材。是否支持目标运行时需通过广告校验器和真实 WebView 实测。[Google 交互广告说明](https://support.google.com/google-ads/answer/9981650?hl=en)给出了退出接口及平台按钮的选项。

本仓库 `package/theme/font/default/font-cn.otf` 为 16,414,944 字节，单独用 zlib 最高压缩等级仍约 13.46 MB，直接 Base64 编码约 21.89 MB。完整字体单项已经超过两种广告的预算。建议按关卡、语言和实际动态文本选字，数字与标点也要覆盖，检查字体许可并保留必要声明。对最终压缩包或最终 HTML 的字节数验收，计入运行时、解码器、全部内嵌数据与素材声明。
