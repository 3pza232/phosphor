#include "engine/runtime.hpp"

#include "api/host_api.hpp"
#include "cart/cartridge.hpp"
#include "engine/host_cart.hpp"
#include "core/audio.hpp"
#include "core/log.hpp"
#include "net/net.hpp"
#include "render/font.hpp"
#include "engine/cart_frame.hpp"
#include "ui/toast.hpp"

#include <algorithm>
#include <utility>

namespace phos {

struct Runtime::State {
    Input input;
    Screen base{kContentW, kContentH}, merged, overlay{kContentW, kContentH};
    Palette palette = builtin_palette();
    FontChain fonts;
    ui::Toasts toasts;
    bool capture = false, merged_valid = false;
    std::unique_ptr<Audio> audio;
#ifndef PHOS_OFFLINE
    std::unique_ptr<Net> network;
#endif
    HostContext host;
    std::string error;
    std::optional<HostCartBinding> binding;
};

Runtime::Runtime(std::string save_dir, std::vector<std::string> fonts, std::string language,
                 RuntimeServices services)
    : state_(std::make_unique<State>()) {
    auto& s = *state_;
    auto& h = s.host;
    h.save_dir = std::move(save_dir);
    h.language = std::move(language);
    h.input = &s.input;
    h.screen = &s.base;
    h.palette = &s.palette;
    h.toasts = &s.toasts;
    h.capture_escape = &s.capture;
    std::string error;
    h.cell_px = std::clamp(services.cell_px, 1, 64);
    if (services.audio) {
        s.audio = std::make_unique<Audio>();
        s.audio->set_host_muted(services.muted);
#ifdef __EMSCRIPTEN__
        if (services.pull_audio) s.audio->init_pull();
#endif
        if (s.audio->active() || s.audio->init(error)) h.audio = s.audio.get();
        else log::warn(error);
    }
#ifndef PHOS_OFFLINE
    if (services.network) {
        s.network = std::make_unique<Net>();
        h.net = s.network.get();
    }
#endif
    for (const auto& path : fonts)
        if (!s.fonts.add(path, error)) log::warn(error);
    if (!s.fonts.empty()) h.pixel_font = [&s]() -> GlyphProvider& { return s.fonts; };
}

Runtime::~Runtime() = default;

void Runtime::unload() {
    auto& s = *state_;
    if (s.binding) {
        if (s.host.audio) s.audio->set_host_paused(false);
        s.binding.reset();
    } else {
        // 未装卡时外部宿主也可以注入输入。
        s.input.reset_session();
    }
    s.merged_valid = false;
    s.host.frame = 0;
    s.base.fill(0, 0, kContentW, kContentH, U' ', Color::white, Color::black);
    s.merged = {};
    s.overlay.clear_transparent();
}

bool Runtime::load(const std::string& path, unsigned seed) {
    unload();
    auto& s = *state_;
    s.error.clear();
    s.host.rng.seed(seed);
    s.binding.emplace(s.host);
    if (s.binding->cart()->load(path, s.host)) {
        // init 允许绘制。第 0 帧也应有完整的侧栏和提示，无需偷偷推进一次逻辑。
        cart_frame::paint_overlay(s.host, s.overlay, 0, 0);
        return true;
    }
    s.error = s.binding->cart()->error();
    unload();
    return false;
}

bool Runtime::step() {
    auto& s = *state_;
    if (!s.binding) { s.error = "no cart loaded"; return false; }
    auto& h = s.host;
    constexpr float dt = 1.f / kLogicFps;
    cart_frame::begin(h, s.overlay, dt);
    if (!cart_frame::update(h, dt) || !cart_frame::draw(h)) {
        s.error = s.binding->cart()->error();
        unload();
        return false;
    }
    cart_frame::paint_overlay(h, s.overlay, 0, 0);
    s.merged_valid = false;
    ++h.frame;
    s.input.next_frame();
    return true;
}

std::optional<ScreenImage> Runtime::render(int px) {
    ScreenImage result;
    if (!render_into(result, px)) return std::nullopt;
    return result;
}

bool Runtime::render_into(ScreenImage& target, int px) {
    return render_frame(&target, {}, px);
}

bool Runtime::render_into(RgbaBuffer target, int px) {
    return render_frame(nullptr, target, px);
}

bool Runtime::render_frame(ScreenImage* owned, RgbaBuffer target, int px) {
    auto& s = *state_;
    if (!s.binding || px < 1 || px > 64) {
        s.error = s.binding ? "cell size must be 1..64" : "no cart loaded";
        return false;
    }
    s.error.clear();
    if (owned) {
        owned->width = kContentW * px;
        owned->height = kContentH * px;
        owned->rgba.resize(size_t(owned->width) * owned->height * 4);
        target = {owned->rgba.data(), owned->rgba.size(), size_t(owned->width) * 4};
    }
    ScreenImageOptions opts;
    opts.cell_w = opts.cell_h = px;
    opts.crt.glow = 0;
    return render_screen_pixels(target, s.base, s.fonts, opts, s.error, &s.host.layers, 0, 0,
                                frame_view().overlay ? &s.overlay : nullptr);
}

bool Runtime::captures_escape() const { return state_->capture; }
bool Runtime::wants_ime() const { return state_->host.ime_wanted; }
bool Runtime::audio_available() const { return state_->host.audio != nullptr; }
#ifdef __EMSCRIPTEN__
void Runtime::pull_audio(float* samples, unsigned frames) {
    if (auto* audio = state_->host.audio) audio->pull(samples, frames);
}
#endif
void Runtime::set_volume(float gain) {
    if (auto* audio = state_->host.audio) audio->set_master_volume(gain);
}
void Runtime::pause_audio(bool pause) {
    if (auto* audio = state_->host.audio) audio->set_host_paused(pause);
}
void Runtime::mute_audio(bool muted) {
    if (auto* audio = state_->host.audio) audio->set_host_muted(muted);
}

std::string Runtime::title() const {
    const auto& host = state_->host;
    return host.cart_info ? host.cart_info->name.get(host.language == "en") : std::string{};
}

FrameView Runtime::frame_view() const {
    const auto& s = *state_;
    FrameView view;
    if (!s.binding) return view;
    view.base = &s.base;
    view.layered = s.host.layers.active();
    view.layers = view.layered ? &s.host.layers : nullptr;
    view.chrome = &s.overlay;
    view.overlay = s.host.panel_w > 0 || !s.toasts.empty();
    view.content = {0, 0, kContentW, kContentH};
    return view;
}

Input& Runtime::input() { return state_->input; }
const Screen& Runtime::screen() const {
    auto& s = *state_;
    if (!s.host.layers.active() && !s.host.panel_w && s.toasts.empty()) return s.base;
    // Player、Web 和 Android 直接消费底图及各层。仅字符观察者需要折叠成一张网格。
    if (!s.merged_valid) {
        s.merged = s.base;
        if (s.host.layers.active()) s.host.layers.merge_over(s.merged, 0, 0);
        cart_frame::paint_overlay(s.host, s.merged, 0, 0);
        s.merged_valid = true;
    }
    return s.merged;
}
const LayeredScreen& Runtime::layers() const { return state_->host.layers; }
const std::string& Runtime::error() const { return state_->error; }
std::string Runtime::observe() {
    auto& s = *state_;
    return s.binding ? s.binding->cart()->debug_state_json() : std::string{};
}

} // namespace phos
