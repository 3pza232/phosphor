#include "api/host_api.hpp"

#include "api/assets_api.hpp"
#include "api/audio_api.hpp"
#include "api/host_modules.hpp"
#include "api/layer_api.hpp"
#include "api/net_api.hpp"
#include "api/save_api.hpp"
#include "api/scene_api.hpp"
#include "api/score_api.hpp"
#include "api/ui_api.hpp"
#include "cart/cartridge.hpp"
#include "core/audio.hpp"
#ifndef PHOS_OFFLINE
#include "net/net.hpp"
#endif
#include "ui/toast.hpp"

#include <sol/sol.hpp>

namespace phos {

void register_host_api(sol::state& lua, HostContext& host) {
    lua.create_named_table("phos");
    register_display_api(lua, host);
    register_graphics_api(lua, host);
    register_geometry_api(lua);
    register_physics_api(lua);
    register_effects_api(lua, host);
    register_input_api(lua, host);
    register_text_api(lua, host);
    register_runtime_api(lua, host);
    register_save_api(lua, host);
    register_scene_api(lua, host);
    register_score_api(lua, host);
    register_ui_api(lua, host);
    register_audio_api(lua, host);
    register_assets_api(lua, host);
    register_layer_api(lua, host);
    register_net_api(lua, host);
}

HostCartBinding::HostCartBinding(HostContext& host, Kind kind)
    : host_(host), kind_(kind), script_(std::make_unique<Cartridge>()) {
    host_.reset_script();
    reset_game_state();
}

void HostCartBinding::reset_game_state() {
    host_.time = 0;
    host_.panel_w = 0;
    host_.ime_wanted = false;
    if (host_.capture_escape) *host_.capture_escape = false;
    if (host_.input) host_.input->reset_session();
    host_.layers.reset(host_.content_w, host_.content_h);
}

HostCartBinding::~HostCartBinding() {
    script_.reset();
    host_.reset_script();
    if (host_.toasts) host_.toasts->clear();
#ifndef PHOS_OFFLINE
    if (host_.net) host_.net->stop();
#endif
    if (host_.audio) {
        host_.audio->set_paused(false);
        host_.audio->duck(1.f, 0.f);
        host_.audio->stop_all();
    }
    reset_game_state();
}

const Palette* HostContext::colors() const {
    return cart_info && cart_info->palette ? &*cart_info->palette : palette;
}

void HostContext::detach_script() {
    cart = nullptr;
    cart_info = nullptr;
    cart_files = nullptr;
    save = nullptr;
    scenes = nullptr;
}

void HostContext::reset_script() {
    if (audio && scene_audio_paused) audio->set_paused(false);
    scene_audio_paused = false;
    if (audio) audio->release_cart_samples();
    detach_script();
    input_actions.clear();
    cart_ui.screens.clear();
    cart_ui_json.clear();
    last_ui_screen = "cart";
    last_ui_focus.clear();
    pending_ui_focus.clear();
    pending_ui_activate.clear();
}

} // namespace phos
