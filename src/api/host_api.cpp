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
#include "core/cart_info.hpp"
#include "core/audio.hpp"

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
    if (audio) audio->release_cart_samples();
    detach_script();
    input_actions.clear();
    cart_ui.screens.clear();
    cart_ui_json.clear();
    pixel_ui_snapshot = false;
    last_ui_screen = "cart";
    last_ui_focus.clear();
    pending_ui_focus.clear();
    pending_ui_activate.clear();
}

} // namespace phos
