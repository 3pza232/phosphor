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

HostCartBinding::HostCartBinding(HostContext& host, std::unique_ptr<Cartridge> cart,
                                 std::function<void()> on_release)
    : host_(host), cart_(std::move(cart)), on_release_(std::move(on_release)) {
    host_.reset_script();
    install_host_entries();
}

HostCartBinding::~HostCartBinding() {
    host_.reset_script();
    if (on_release_) on_release_();
}

void HostCartBinding::install_host_entries() {
    if (!cart_) return;
    // cart_files 只在 Cartridge::assemble 里装（那时才打开包）；这里装不依赖 Lua 装配的入口
    host_.cart = cart_.get();
    host_.cart_info = &cart_->info();
    host_.save = cart_->save();
    host_.scenes = &cart_->scenes();
}

const Palette* HostContext::colors() const {
    return cart_info && cart_info->palette ? &*cart_info->palette : palette;
}

void HostContext::reset_script() {
    if (audio && scene_audio_paused) audio->set_paused(false);
    scene_audio_paused = false;
    if (audio) audio->release_cart_samples();
    cart = nullptr;
    cart_info = nullptr;
    cart_files = nullptr;
    save = nullptr;
    scenes = nullptr;
    input_actions.clear();
    cart_ui.screens.clear();
    cart_ui_json.clear();
    last_ui_screen = "cart";
    last_ui_focus.clear();
    pending_ui_focus.clear();
    pending_ui_activate.clear();
}

void HostCartBinding::replace_cart(std::unique_ptr<Cartridge> cart) {
    host_.reset_script();
    if (on_release_) on_release_();
    cart_ = std::move(cart);
    install_host_entries();
}

} // namespace phos
