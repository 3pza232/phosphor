# Web、试玩广告与 Android 导出

在 Editor 工作区选「当前工作区」或「Git 已提交」，按 Ctrl+E。导出窗口打开时会固定该副本。命令行直接读取 `--cart` 指定的源码或卡带包。桌面游戏见 [Windows EXE 与 ZIP](../devkit.md#导出独立游戏)。

Web 和 Android 是可选的实验目标。安装版自带运行库和模板，详见[安装版导出](../devkit.md#从命令行导出)。以下构建和证书位置适用于源码维护者。引擎升级后重新构建对应运行库，再导出卡带。以下命令从仓库根目录执行，默认输出位于各游戏项目内的 `build/<平台>/`。

Web 和 Android 的宿主静音保留卡带设置的音量，静音期间音效照常结束。暂停会冻结逻辑与音频，恢复首帧可通过 `phos.input.released` 结束暂停前持续的按键或拖拽。

微信和抖音小游戏另有[源码导出与验收步骤](mini-games.md)，需要单独构建 `phosphor-mini`。

## 导出离线网页

先完成仓库根目录的 `cmake --preset dev` 和 `cmake --build --preset dev`，准备好 CLI、独立播放器、Python 与 Pillow。在已激活 Emscripten SDK 的终端中执行下列命令。本次使用 Emscripten 4.0.23、CMake 与 Ninja，交叉编译单独放在 `build/web/`，不要在浏览器工具链中重配桌面目标。

```powershell
emcmake cmake -S . -B build/web -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/web --parallel 4
python -m pip install fonttools
python tools/export_web.py --cart package/devkit/examples/bankshot
```

用浏览器直接打开 `package/devkit/examples/bankshot/build/web/bankshot-web.html`。无需服务器，也可以将其作为独立页面部署。`--cart` 接受卡带目录、出厂卡带 ID 或 `.phos`。`--out` 指定项目 build 下或项目外的 HTML，已有文件需要 `--force`。`--lang en` 选择英文，`--title` 覆盖网页标题。

- **工作台**　在「导出游戏」中选择「Web 网页」及「普通网页 · 单 HTML」。工作台和命令行共用 `build/web/phosphor-web.js`、`.wasm` 与 `tools/web_player.html`。引擎变更后重新构建 Web 目标。
- **字体**　Web 和 Android 导出时，fontTools 按卡带中 Lua、地图、文本、JSON、CSV 的字符集裁剪中文字体。动态生成的字符可能缺失，可勾选完整中文字体或加 `--full-font`。没有 fontTools 时，Editor 会勾选并锁定完整字体选项，命令行自动回退时在标准错误中提示原因。待扫描文本超过 16 MiB 时也会保留完整字体。打包 Editor 前安装 fontTools 才会随工具带上裁剪功能。
- **运行**　`src/web/entry.cpp` 通过 [Runtime](../../src/engine/runtime.hpp) 运行同一张 Lua 卡带。HTML 内嵌运行库、字体、许可和卡带，需要支持 WebAssembly、DecompressionStream 和 Canvas 2D 的浏览器。C++ 帧缓冲和浏览器像素视图可复用，Wasm 内存变化时重建视图。每秒 60 个逻辑步，一次最多补 4 步。按 80×45 网格映射指针，默认 640×360，可用 `--resolution 1280x720` 调整。模拟方向键、A/B/X/Y、Enter 和 Shift，触屏可使用屏幕按钮。默认静音，点「静音」开启声音。失焦、后台和手动暂停时停止推进并释放按键。
- **存档**　普通网页通过 Web Locks 为同源同卡带 ID 保留一个持久写入者。每两秒、可见性变化及离页时把已改动的槽写入 localStorage。第二个标签可以读取已有记录，后续只在内存保存。缺少锁服务、存储不可用、配额不足、检测到外部改写或从往返缓存恢复时，页头显示「仅本局保存」。关闭原页后重新加载才能申请写入权，重载会丢失内存中的进度。旧版网页未参与加锁，应先关闭。强制结束进程可能丢失最近的更新。
- **局限**　不包含主机外壳、控制通道、桌面联机和输入法。触屏按钮不会自动覆盖所有键盘操作。贴图组在每次 `poll()` 时最多解码一张新图，大图仍可能阻塞该帧。完整游戏需在目标设备上逐张验收。

### 横竖屏与触控

Web 和两种试玩格式共用一套布局。游戏保持 16∶9，按安全区内可用宽高等比缩放。手柄在竖屏时放在下方，横屏时分到两侧。旋转、可视区域改变或 MRAID 容器调整尺寸时重排画面和触控键，释放尚未结束的按压，继续使用原游戏实例。测试时覆盖启动页、游戏中、暂停和下载入口，检查横屏转竖屏再转回后状态和输入是否正常。

## 试玩广告

选「Web 网页」后切换「导出格式」。命令行的 `--target` 默认为 `web`。AppLovin 示例从环境变量读取真实商品地址，留空可正常试玩且隐藏下载入口，格式错误会停止导出。

```powershell
python tools/export_web.py --cart package/devkit/examples/bankshot --target google
python tools/export_web.py --cart package/devkit/examples/bankshot --target applovin --store-url "$env:PHOS_STORE_URL"
```

| 格式 | 文件与点击行为 |
|---|---|
| [Google Ads](https://support.google.com/google-ads/answer/9981650?hl=en) | `bankshot-google.zip` 只含根目录的 `index.html`，声明横竖屏方向，使用平台提供的安装按钮 |
| [AppLovin](https://support.applovin.com/en/growth/promoting-your-apps/welcome-to-applovin/creative-specs-and-guidelines) | `bankshot-applovin.html` 等待 MRAID 就绪。提供商店链接且点按试玩后才显示「下载」，再次点击才通过 `mraid.open` 打开 Google Play 或 App Store 商品页。普通浏览器里没有 MRAID 时可以试玩，隐藏下载按钮 |

导出器先离线生成第 30 帧封面。广告内嵌运行库、字体和素材，默认静音，点按后才启动游戏。页面隐藏或 MRAID 报告不可见时暂停。存档只在本次会话有效。

导出器按最终 ZIP 或 HTML 的实际字节数检查 **5,000,000 字节**上限。超限不会覆盖旧文件。优先安装 fontTools、关闭完整字体并精简素材。命令行输出内嵌数据各项字节数、HTML 总量和成品大小。ZIP 中各项会再次压缩。

建议单独制作短关卡，验证无需键盘、账号或已有存档即可完成。请在目标广告 SDK 的 WebView 和平台校验器内复测 WebAssembly、解压、音频、方向与落地页。本地测试无法确认投放审核结果。

## 浏览器验收

```powershell
python -m pip install playwright
python tools/web_smoke.py --channel chrome
python tools/web_smoke.py --channel msedge
```

使用本机已安装的浏览器。测试离线打开《折光航道》，用键盘和模拟触屏验证暂停、失败、三次反射、通关、旋转屏幕和重开。《蜂球》覆盖鼠标瞄准、滚轮调力、首关清台和贴图复用。临时打包的 API 16 卡带还会验证贴图组去重、取消、失败释放及刷新后读档。广告测试在离线浏览器中验证首击前和游玩中的横竖屏切换、按键边界、画布比例、触控、包体限制和外部请求，并通过模拟 MRAID 检查就绪、可见性和下载按钮。输出位于 `build/tests-out/web/`。

`window.phosphor.observe()` 读取游戏自报状态。`window.phosphor.stats()` 返回最近最多 240 次呈现的耗时、暂停、音频设备和存储状态。报告统计逻辑推进、CPU 光栅化与 `putImageData` 调用，不含浏览器合成、实际显示等待和输入延迟。桌面浏览器触屏模拟无法反映真机性能。

## Android APK

先构建桌面开发版，准备 Python、Pillow、fontTools、CMake、Ninja 和 JDK 17。设置 `ANDROID_HOME` 指向 Android SDK，安装 Platform 35、Build Tools 35 或以上和 NDK。在 PATH 中提供 `java`、`javac` 和 `keytool`。本机使用 NDK 30.0.14904198，其他版本需调整首行路径。

```powershell
$ndk = "$env:ANDROID_HOME/ndk/30.0.14904198"
foreach ($abi in @("arm64-v8a", "x86_64")) {
    cmake -S . -B build/android/$abi -G Ninja `
        "-DCMAKE_TOOLCHAIN_FILE=$ndk/build/cmake/android.toolchain.cmake" `
        "-DANDROID_ABI=$abi" -DANDROID_PLATFORM=android-26 `
        -DANDROID_STL=c++_static -DCMAKE_BUILD_TYPE=Release
    if ($LASTEXITCODE) { throw "配置失败 $abi" }
    cmake --build build/android/$abi --parallel 4
    if ($LASTEXITCODE) { throw "编译失败 $abi" }
}
python tools/export_android.py --cart package/devkit/examples/bankshot --mode debug
python tools/export_android.py --cart package/devkit/examples/bankshot --keystore D:/keys/game.jks --alias game --resolution 1280x720
python tools/android_smoke.py
```

Editor 选「Android」也会生成包含两种架构的 APK。支持 `--title`、`--lang en`、`--icon`、`--full-font`、`--out` 和 `--force`。留空标题时取卡带标题。导出器检查卡带，用桌面播放器离线试跑 3 帧，打包后验证签名和对齐。

- **运行**　Android 8.0 及以上，目标 API 35。自有 [GameActivity](../../src/android/GameActivity.java) 通过 [JNI](../../src/android/entry.cpp) 调用 `phos::engine`，根据导出设置创建位图，默认 640×360。可用触控按键或直接触摸画面。旋转屏幕保留当前局面，切到后台暂停，系统回收进程后只有已保存的数据可以恢复。没有桌面外壳、控制通道和联机功能。
- **画面缓冲**　逻辑更新完成后，JNI 在绘制期间锁定 Activity 的 RGBA8 位图，按 Android 返回的行距直接写像素。失败路径也释放锁。与先生成 640×360 中间图再逐行复制相比，每个会话少用 900 KiB 像素缓冲，每帧少复制 921,600 字节。系统显示和纹理上传仍有自身开销。
- **签名**　默认 Release，必须提供密钥库和别名。Debug 默认复用源码仓库的 `build/android/debug.jks`。签名和更新约定见[分辨率和构建模式](../devkit.md#分辨率和构建模式)。打包后校验签名与对齐，临时签名失败不覆盖已有产物。
- **验收**　`android_smoke.py` 默认使用临时密钥测试正式包、错误密码及双架构调试包。安装 Android CLI 与 adb 后，可加 `--device emulator-5580`，将编号改成已运行的测试模拟器，安装或更新《折光航道》。脚本通过 Pillow 识别模拟器画面，触控暂停、切到主屏幕、恢复原进程并继续游戏。真机多点触控、旋转及声音需在目标设备上另测。
