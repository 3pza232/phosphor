# 在其他程序中运行 PHOSPHOR 卡带

需要直接玩一张卡带时，在 `build/` 下执行 `./phosphor-shell.exe --cart carts/snake` 即可。
需要自己控制事件循环、输入和显示时，用 CMake 链接 `phos::engine`。仓库中的 [独立运行测试](../../tests/engine_smoke.cpp) 只依赖这个目标。

## 最小工程

把本仓库放在父项目的 `phosphor/` 子目录，将下面两段分别保存为 `CMakeLists.txt` 和 `main.cpp`。
使用支持 C++17 的工具链，已在 Windows MinGW-w64 上验证。作为子目录引入时只构建运行库及其依赖，跳过桌面程序、窗口库、机壳和内容同步。

```cmake
cmake_minimum_required(VERSION 3.28)
project(my_game LANGUAGES C CXX)
add_subdirectory(phosphor)
add_executable(my_game main.cpp)
target_link_libraries(my_game PRIVATE phos::engine)
```

```cpp
#include "engine/runtime.hpp"
#include "core/font_files.hpp"
#include <iostream>

int main() {
    phos::Runtime game("saves", phos::font_files_in_scheme("theme/font/default"), "zh");
    if (!game.load("carts/snake", 1)) {
        std::cerr << game.error();
        return 1;
    }
    for (int i = 0; i < 60; ++i) {
        game.input().set_key("a", i == 5);
        if (!game.step()) {
            std::cerr << game.error();
            return 2;
        }
    }
    auto frame = game.render(8);
    if (!frame) {
        std::cerr << game.error();
        return 3;
    }
    std::cout << frame->width << " x " << frame->height << "\n" << game.observe();
}
```

从父项目执行 `cmake -S . -B build -G Ninja`，再执行 `cmake --build build --target my_game`。
运行时相对路径按当前工作目录解析。请在工作目录准备 `theme/font/default/` 和 `carts/snake/`，源文件可取自仓库的 `package/`，存档目录需要可写。可以给构造函数传入自己的字体文件列表和独立存档目录。

## 接入约定

在 `build/` 执行 `python ../tools/host_parity_smoke.py`，可用同一张临时卡带对照 Shell 和独立 Player 的长按、按键边沿、固定种子、逻辑时间和存档重载。测试比较每段输入后的局面。Shell 插卡时可能跳过部分绘制，重载后主机帧号继续累加。游戏计时应在 `update(dt)` 中推进。

- `load(path, seed)` 读取目录或 `.phos` 卡带，默认种子 1。重新加载先卸载旧卡带，加载失败时没有活动卡带。`unload()` 可主动卸载。卸载会清空按键边沿、文本、指针捕获、游戏图层和侧栏，保留窗口焦点状态。需要在装载后再注入新卡带的第一批输入。首次 `step()` 前可以查看 `init()` 留下的第 0 帧，包括侧栏分隔线。
- 在 `step()` 之前写入 `input()`。每次调用推进 1/60 秒，更新游戏和场景、绘制、清理本帧输入边沿。按住的按键要由调用方释放。实际游戏循环应按经过的时间累计步数。
- 宿主暂停时停止调用 `step()`，调用一次 `input().suspend()` 并停止注入输入。暂停不会推进逻辑帧。恢复后的第一步会为上一步仍按住的键各报告一次松开。重复暂停通知不影响结果，期间的文本、指针增量和未处理的新按下会丢弃。
- `render(cell_px)` 返回含像素层的 RGBA 帧，按行存储，左上角为原点。内容区为 80×45 格，取 8 得到 640×360。格宽为 1..64，默认 16。可直接把 `frame->rgba.data()` 交给自己的显示后端。每次渲染需要可用字体。
- 连续渲染时可在循环外创建 `phos::ScreenImage frame`，每帧调用 `game.render_into(frame, 8)` 复用内存。返回 `false` 时跳过呈现并读取错误。下次调用会改写图像，尺寸变化可能使旧指针失效。
- 若宿主已锁定可写的 RGBA8 位图，可调用 `game.render_into(phos::RgbaBuffer{data, bytes, stride}, 8)`。缓冲区按行自顶向下排列，行距至少为宽度 × 4 字节，最小容量为 (高度 − 1) × 行距 + 宽度 × 4。调用只写有效像素，允许非对齐首地址，返回后不保留指针。缓冲区不能与场景数据重叠。无论成功或失败，宿主均需释放锁。
- `screen()` 在没有图层、侧栏和提示时直接借用底图。其余情况在当前逻辑步第一次读取时合成字符网格，后续读取复用同一结果。返回的引用只借用到下一次推进、加载、卸载或析构。直接呈现时用 `frame_view()` 或 `render_into()`，可省去字符合成。`layers()` 可访问分层数据。`observe()` 读取卡带提供的观测 JSON。`step()` 失败后读取 `error()` 并重新加载。
- 当前为源码级 CMake 接入。外部程序负责显示、事件和计时。需要直接运行的成品可使用[独立游戏导出](../devkit.md#导出独立游戏)。

## 窗口与可选服务

默认关闭音频和联机。需要时在构造阶段通过第四个参数启用。联机服务在卡带请求开房或加入时才连接。
成功创建音频设备后 `audio_available()` 为真，`set_volume(0.8f)` 调节总音量，`pause_audio(true)` 让宿主暂停混音。
场景栈的音频暂停独立处理。`mute_audio(true)` 只静音输出，继续消费音频请求并保留卡带音量。需要从初始化起静音时设置 `services.muted = true`。卸载卡带时关闭网络会话、停止声音并清除卡带采样。

```cpp
phos::RuntimeServices services;
services.audio = true;
services.network = true;
services.cell_px = 12;
phos::Runtime game("saves", phos::font_files_in_scheme("theme/font/default"), "zh", services);
```

`title()` 取当前语言的卡带标题。用 `captures_escape()` 判断是否把 Esc 交给游戏，按 `wants_ime()` 设置输入法。
`frame_view()` 提供按层呈现所需的网格和像素数据引用。请在下一次推进、切卡或卸载前完成读取。
需要拥有整帧字节时，使用 `render()` 返回的独立图像。
[单卡桌面入口](../../src/player/main.cpp) 演示了固定步长、鼠标坐标换算、输入法切换、GL 呈现、暂停和截图。
