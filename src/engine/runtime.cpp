#include "engine/runtime.hpp"

#include "api/host_api.hpp"
#include "cart/cartridge.hpp"
#include "core/audio.hpp"
#include "core/log.hpp"
#include "net/net.hpp"
#include "render/font.hpp"
#include "ui/theme.hpp"
#include "ui/toast.hpp"

#include <algorithm>
#include <utility>

namespace phos {

struct Runtime::State {
    Input input;
    Screen base{kContentW, kContentH}, merged{kContentW, kContentH}, overlay{kContentW, kContentH};
    Palette palette = builtin_palette();
    FontChain fonts;
    ui::Toasts toasts;
    bool capture = false, scene_audio_paused = false;
    std::unique_ptr<Audio> audio;
#ifndef PHOS_OFFLINE
    std::unique_ptr<Net> network;
#endif
    HostContext host;
    std::string error;
    std::unique_ptr<HostCartBinding> binding;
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
        if (s.audio->init(error)) h.audio = s.audio.get();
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
#ifndef PHOS_OFFLINE
        if (s.network) s.network->stop();
#endif
        if (s.host.audio) {
            s.audio->set_host_paused(false);
            s.audio->set_paused(false);
            s.audio->stop_all();
        }
        s.binding.reset();
    }
    s.scene_audio_paused = false;
    s.input = Input{};
    s.capture = false;
    s.toasts.clear();
    s.host.layers.reset(kContentW, kContentH);
    s.host.time = 0;
    s.host.frame = 0;
    s.host.panel_w = 0;
    s.host.ime_wanted = false;
    s.base = Screen(kContentW, kContentH);
    s.merged = s.base;
    s.overlay.clear_transparent();
}

bool Runtime::load(const std::string& path, unsigned seed) {
    unload();
    auto& s = *state_;
    s.error.clear();
    s.host.rng.seed(seed);
    s.binding = std::make_unique<HostCartBinding>(s.host, std::make_unique<Cartridge>(), nullptr);
    if (s.binding->cart()->load(path, s.host)) return true;
    s.error = s.binding->cart()->error();
    unload();
    return false;
}

bool Runtime::step() {
    auto& s = *state_;
    if (!s.binding) { s.error = "no cart loaded"; return false; }
    auto& h = s.host;
    auto& cart = *s.binding->cart();
    constexpr float dt = 1.f / kLogicFps;
#ifndef PHOS_OFFLINE
    if (s.network) s.network->tick();
#endif
    if (h.audio && s.scene_audio_paused != cart.scenes().wants_audio_pause()) {
        s.scene_audio_paused = cart.scenes().wants_audio_pause();
        h.audio->set_paused(s.scene_audio_paused);
    }
    h.time += dt;
    h.ime_wanted = false;
    s.toasts.update(dt);
    const auto& colors = h.colors()->slots;
    s.base.fill(0, 0, kContentW, kContentH, U' ', colors[size_t(PaletteSlot::white)],
                colors[size_t(PaletteSlot::black)]);
    s.overlay.clear_transparent();
    h.layers.clear_all();
    if ((!cart.scene_pause_world() && !cart.update(dt)) || !cart.scene_update(dt) ||
        !cart.draw() || !cart.scene_draw()) {
        s.error = cart.error();
        unload();
        return false;
    }
    s.merged = s.base;
    if (h.layers.active()) h.layers.merge_over(s.merged, 0, 0);
    for (auto* target : {&s.merged, &s.overlay}) {
        if (h.panel_w > 0)
            for (int y = 0; y < kContentH; ++y)
                target->put(h.panel_origin_x()-1, y, U'|', colors[size_t(PaletteSlot::dark_gray)]);
        if (!s.toasts.empty())
            s.toasts.paint(*target, ui::theme_from_palette(*h.colors()), {0,0,kContentW,kContentH});
    }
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
    auto& s = *state_;
    if (!s.binding || px < 1 || px > 64) {
        s.error = s.binding ? "cell size must be 1..64" : "no cart loaded";
        return false;
    }
    s.error.clear();
    ScreenImageOptions opts;
    opts.cell_w = opts.cell_h = px;
    opts.font = &s.fonts;
    opts.crt.glow = 0;
    return render_screen_into(target, s.base, {}, opts, s.error, &s.host.layers, 0, 0, &s.overlay);
}

bool Runtime::captures_escape() const { return state_->capture; }
bool Runtime::wants_ime() const { return state_->host.ime_wanted; }
bool Runtime::audio_available() const { return state_->host.audio != nullptr; }
void Runtime::set_volume(float gain) {
    if (auto* audio = state_->host.audio) audio->set_master_volume(gain);
}
void Runtime::pause_audio(bool pause) {
    if (auto* audio = state_->host.audio) audio->set_host_paused(pause);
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
const Screen& Runtime::screen() const { return state_->merged; }
const LayeredScreen& Runtime::layers() const { return state_->host.layers; }
const std::string& Runtime::error() const { return state_->error; }
std::string Runtime::observe() {
    auto& s = *state_;
    return s.binding ? s.binding->cart()->debug_state_json() : std::string{};
}

} // namespace phos
