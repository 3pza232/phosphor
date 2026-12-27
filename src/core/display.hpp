#pragma once

#include "core/layered_screen.hpp"
#include "core/screen.hpp"

namespace phos {

/// 显示数据由 compose_frame 组装，窗口和离屏截图共享同一份合成参数。
struct Display {
    Screen screen;  // 文本读回与无图层画面
    Screen base;    // 合成前底图
    Screen chrome;  // 主机顶层装饰

    // 卡带 init 可立即启用图层。窗口首帧可能早于第一次逻辑更新和底图快照。
    void resize_grid(int width, int height) {
        screen.resize(width, height);
        base.resize(width, height);
    }
};

} // namespace phos
