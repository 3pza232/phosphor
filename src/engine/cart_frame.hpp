#pragma once

namespace phos {
class Screen;
struct HostContext;

/// Shell 和单卡 Runtime 共用的游戏帧。仅用于绑定成功的卡带。
/// 宿主负责输入、帧号、呈现和错误后的卸载。分开更新与绘制，便于 Shell
/// 分阶段计时，并在插卡闪烁时只推进逻辑。任一阶段失败后不可继续执行。
namespace cart_frame {
void begin(HostContext& host, Screen& overlay, float dt);
bool update(HostContext& host, float dt);
bool draw(HostContext& host);

/// 在字符合成结果或独立顶层上绘制分隔线和提示。原点是目标上的内容区左上角。
void paint_overlay(const HostContext& host, Screen& target, int x, int y);
} // namespace cart_frame
} // namespace phos
