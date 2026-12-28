#pragma once

#include "core/display.hpp"
#include "core/cabinet.hpp"
#include "core/ui.hpp"

namespace phos {

/// 一帧的非拥有视图。Shell 用 compose_frame 选择底图，独立 Runtime 始终传入未合成的底图。
/// 两者共用窗口呈现接口，各自管理字符网格的生命周期。
struct FrameView {
    CabinetFrame cabinet;  // 不参与显像管后处理
    const Screen* base = nullptr;          // 底图。空视图没有可呈现的底图。
    const LayeredScreen* layers = nullptr;  // 有层合成时指向层集；否则 nullptr
    const Screen* chrome = nullptr;         // 侧栏分隔线、通知等，按 overlay 决定是否叠画
    ui::Rect content;                       // 内容区几何（原点只取 content.x / content.y）
    bool layered = false;                   // 本帧是否走图层合成
    bool overlay = false;                   // 本帧是否该叠主机 chrome（如侧栏分隔线或消息提示）
};

/// 决策规则（单独可测的纯函数，也是 compose_frame 的唯一实现来源）
inline bool frame_uses_layers(bool playing, bool layers_active) {
    return playing && layers_active;
}
inline bool frame_uses_overlay(bool playing, bool chrome_visible) {
    return playing && chrome_visible;
}
/// 有层时底用 Display::base，否则用文本整屏 Display::screen
inline const Screen* frame_base(const Display& display, bool layered) {
    return layered ? &display.base : &display.screen;
}
inline const LayeredScreen* frame_layers(const LayeredScreen& layers, bool layered) {
    return layered ? &layers : nullptr;
}
/// 仅供 Shell 的 CPU 截图使用。无层时 screen 已含分隔线、不需要再叠 chrome；
/// 有层时 base 快照在写分隔线之前，必须补 chrome 才与窗口一致
inline const Screen* frame_cpu_overlay(const FrameView& view) {
    return view.layered && view.overlay ? view.chrome : nullptr;
}

/// 根据 Shell 的三块显示面、层集和内容区几何确定这一帧的组成。
/// playing / chrome_visible 是外部游戏状态；层是否真的在用由 LayeredScreen::active() 决定
FrameView compose_frame(const Display& display, const LayeredScreen& layers,
                        const ui::Rect& content, bool playing, bool chrome_visible);

} // namespace phos
