#pragma once

#include "api/host_api.hpp"
#include "cart/cartridge.hpp"
#include "core/screen.hpp"
#include "core/ui.hpp"
#include "shell/shelf_view.hpp"

#include <memory>
#include <string>

namespace phos {

/// 卡带架脚本有独立的宿主上下文和时钟。切换样式与脚本失败都不影响正在运行的游戏。
class ShelfPlayback {
public:
    /// 卸下当前脚本并复位动画时钟（切选择 / 脚本出错回退时调用；无脚本时安全）
    ~ShelfPlayback() { reset(); }
    void reset();

    /// 装载一个卡带架样式包目录（shelf.lua 必须存在且定义 draw(ctx)）。
    /// 失败只填 error（脚本就地销毁，不留下半装载状态）；成功接管脚本并把时钟清零
    bool load(const std::string& dir, const HostContext& host, std::string& error);

    /// 推进脚本可选的 update(dt)。返回 false 时 error 为脚本错误；脚本留给调用方 reset
    bool tick(float dt, const HostContext& host, std::string& error);

    /// 画内容区：把 ShelfView + ui::Style + 主题面板色翻成只读 ctx 交给脚本。
    /// panel 由 App 提供（ui::Style 不含面板色，主题面板色来自 packs_.skin().panel）。
    /// 返回 false = 脚本报错（error 已填），调用方负责回退内置样式并收回画家
    bool draw(Screen& screen, const ui::Rect& content, const ShelfView& view,
              const ui::Style& style, Color panel, std::string& error);

    /// 是否有可用脚本（Shell 画家只在有脚本时挂上，两者始终同步）
    const LayeredScreen& layers() const { return context_.layers; }
    bool active() const { return script_ != nullptr; }

    void apply_palette(const Palette& palette) { if (script_) script_->apply_palette(palette); }

private:
    void sync_display(const HostContext& source);

    HostContext context_;
    std::unique_ptr<Cartridge> script_;
};

} // namespace phos
