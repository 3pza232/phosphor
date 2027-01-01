#include "engine/host_cart.hpp"

#include "api/host_api.hpp"
#include "cart/cartridge.hpp"
#include "core/audio.hpp"
#ifndef PHOS_OFFLINE
#include "net/net.hpp"
#endif
#include "ui/toast.hpp"

namespace phos {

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
        host_.audio->duck(1.f, 0.f);
        host_.audio->stop_all();
        host_.audio->reset_session();
    }
    reset_game_state();
}

} // namespace phos
