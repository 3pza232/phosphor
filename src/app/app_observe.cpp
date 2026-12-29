#include "app/app.hpp"

#include "core/composition.hpp"
#include "core/log.hpp"
#include "core/version.hpp"
#include "render/screen_image.hpp"

#include <cstdio>

namespace phos {

std::string App::mode_name() const {
    if (in_boot()) return "BOOT";
    if (playing()) return "PLAYING";
    switch (shell_.mode()) {
        case ShellMode::boot: return "BOOT";
        case ShellMode::shelf: return "SHELF";
        case ShellMode::settings: return "SETTINGS";
        case ShellMode::paused: return "PAUSED";
        case ShellMode::mods: return "MODS";
        case ShellMode::tape: return "TAPE";
        case ShellMode::cart_error: return "CART_ERROR";
    }
    return "UNKNOWN";
}


void App::fill_debug_info(DebugInfo& info) {
    info.fps = fps_;
    info.english = config_.language == "en";
    info.frame = frame_count_;
    info.logic_hz = kLogicFps;
    info.mode = mode_name();
    info.playing = playing();
    info.host_time = host_.time;
    info.grid_w = display_state_.display().screen.width();
    info.grid_h = display_state_.display().screen.height();
    info.content_w = kContentW;
    info.content_h = kContentH;
    info.panel_w = host_.panel_w;
    info.rng_seed = rng_seed_;
    info.update_ms = timing_.update_ms;
    info.draw_ms = timing_.draw_ms;
    info.merge_ms = timing_.merge_ms;

    if (cart()) {
        info.cart_id = cart()->info().id;
        info.cart_name = cart()->info().name.get(config_.language == "en");
        info.cart_version = cart()->info().version;
        info.cart_author = cart()->info().author;
        info.lua_mem_kb = cart()->lua_memory_kb();
    }
    info.cart_error = last_error_;

    info.skin_name = packs_.skin().name;
    info.boot_name = packs_.boots.empty()
                         ? "(built-in)"
                         : packs_.boots[static_cast<size_t>(packs_.boot_index)].name;
    info.shelf_style = config_.shelf_style;  // list / window / 某个 shelf 包 id（apply_shelf 维护）
    info.crt_level_name = crt_level_name(config_.crt_level);
    info.music_volume = shell_.music_volume();
    info.sfx_volume = shell_.sfx_volume();

    info.crt = &display_state_.crt();  // 仪表盘可直接调参，所以给的是可写指针

    // 卡带注册的可调参数（`phos.debug.number`）：调 get 取当前值，按**分组路径**搭一棵树供调试台
    // 递归渲染。文案按当前界面语言解析——切换语言后篮子文案跟着变
    const bool english = config_.language == "en";
    params_root_ = DebugGroup{};
    if (cart()) {
        for (size_t i = 0; i < cart()->debug_param_count(); ++i) {
            const Cartridge::DebugParamView view = cart()->debug_param(i);
            DebugGroup* node = &params_root_;
            for (const Localized& seg : view.group) {
                const std::string label = seg.get(english);
                DebugGroup* child = nullptr;
                for (DebugGroup& g : node->groups)
                    if (g.label == label) {
                        child = &g;
                        break;
                    }
                if (!child) {
                    node->groups.push_back(DebugGroup{});
                    node->groups.back().label = label;
                    child = &node->groups.back();
                }
                node = child;
            }
            DebugParam p;
            p.name = view.name.get(english);
            p.index = i;
            p.kind = view.kind;
            p.value = view.value;
            p.min = view.min;
            p.max = view.max;
            p.step = view.step;
            p.readable = view.ok;
            node->params.push_back(std::move(p));
        }
    }
    info.params_root = &params_root_;
    info.agent_stepping = control_time_driven();
    if (cart() && playing()) info.observe = [this] { return cart()->debug_state_json(); };

    // 键名表是动态的（卡带想用什么键就是什么键），所以这里遍历"见过的键名"，
    // 而不是某张写死在主机里的固定表
    for (const auto& name : input_.names()) {
        if (input_.down(name)) info.held_keys.push_back(name);
        if (input_.pressed(name))
            info.edge_keys.push_back(name + "+");
        else if (input_.released(name))
            info.edge_keys.push_back(name + "-");
    }
}


std::string App::window_title_for_state() const {
    if (control_port_ <= 0) return kProductName;
    return std::string(kProductName) + " - agent :" + std::to_string(control_port_) +
           (control_time_driven() ? " [stepping]" : " [live]");
}


void App::maybe_dump(const CliOptions& opts, long frame) const {
    if (opts.dump_every > 0 && frame % opts.dump_every == 0)
        std::printf("----- frame %ld -----\n%s", frame, display_state_.display().screen.to_text().c_str());
}


void App::merge_menu(const LayeredScreen& layers) {
    if (!layers.active()) return;
    menu_layers_ = &layers;
    auto& display = display_state_.display();
    display.base = display.screen;
    layers.merge_over(display.screen, host_.content_x, host_.content_y);
}

FrameView App::frame_view() const {
    auto view = compose_frame(display_state_.display(), host_.layers, content_rect(),
                              playing(), host_.layers.active() && (host_.panel_w > 0 || !toasts_.empty()));
    if (menu_layers_ && !playing()) {
        view.base = &display_state_.display().base;
        view.layers = menu_layers_;
        view.layered = true;
        if (shell_.mode() == ShellMode::shelf) {
            view.chrome = shell_.shelf_overlay();
            view.overlay = view.chrome != nullptr;
        }
    }
    view.cabinet = cabinet_.frame();
    return view;
}

bool App::write_screenshot(const std::string& path, int& width, int& height,
                           std::string& error) const {
    ScreenImageOptions options;
    options.font = &fonts_.cpu_font();
    options.cell_w = font_px_;  // 字号 = 格边长：截图与窗口同一份
    options.cell_h = font_px_;
    options.crt = frame_crt();
    // 截图必须与窗口所见一致：底 + 逐层叠画（像素级合成），
    // 而不是合成后的文本网格 —— 那条路一格只有一个字形，会把下层"顶掉"。
    // 组成与窗口 present 共用 compose_frame；CPU 路径的 chrome 叠加规则见 frame_cpu_overlay
    const FrameView view = frame_view();
    options.cabinet = view.cabinet;
    const auto image = render_screen_image(*view.base, fonts_.files(), options, error,
                                           view.layers, view.content.x, view.content.y,
                                           frame_cpu_overlay(view));
    if (!image) return false;
    if (!write_png(*image, path, error)) return false;
    width = image->width;
    height = image->height;
    return true;
}


void App::write_final_outputs(const CliOptions& opts) const {
    if (opts.dump_screen)
        std::printf("%s", display_state_.display().screen.to_text().c_str());

    if (!opts.screenshot) return;
    int width = 0, height = 0;
    std::string error;
    if (write_screenshot(*opts.screenshot, width, height, error))
        std::fprintf(stderr, "screenshot: %s (%dx%d)\n", opts.screenshot->c_str(), width, height);
    else
        std::fprintf(stderr, "WARN: screenshot failed: %s\n", error.c_str());
}


} // namespace phos
