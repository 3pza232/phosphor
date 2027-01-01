#include "engine/cart_frame.hpp"

#include "api/host_api.hpp"
#include "api/scene.hpp"
#include "api/script_session.hpp"
#include "core/audio.hpp"
#ifndef PHOS_OFFLINE
#include "net/net.hpp"
#endif
#include "ui/theme.hpp"
#include "ui/toast.hpp"

namespace phos::cart_frame {

void begin(HostContext& host, Screen& overlay, float dt) {
#ifndef PHOS_OFFLINE
    if (host.net) host.net->tick();
#endif
    if (host.audio)
        host.audio->set_paused(host.scenes->wants_audio_pause(), Audio::PauseSource::scene);
    // Pixel views publish at draw time. Retire the previous snapshot when the view disappears.
    if (host.pixel_ui_snapshot) {
        host.cart_ui_json.clear();
        host.pixel_ui_snapshot = false;
    }
    host.time += dt;
    host.ime_wanted = false;
    if (host.toasts) host.toasts->update(dt);
    const auto& slots = host.colors()->slots;
    host.screen->fill(host.content_x, host.content_y, host.content_w, host.content_h, U' ',
                      slots[size_t(PaletteSlot::white)], slots[size_t(PaletteSlot::black)]);
    overlay.clear_transparent();
    host.layers.clear_all();
}

bool update(HostContext& host, float dt) {
    auto& cart = *host.cart;
    // 模态场景只冻结世界。世界的 update 也可能改变场景栈。
    return (cart.scene_pause_world() || cart.update(dt)) && cart.scene_update(dt);
}

bool draw(HostContext& host) {
    return host.cart->draw() && host.cart->scene_draw();
}

void paint_overlay(const HostContext& host, Screen& target, int x, int y) {
    if (host.panel_w > 0) {
        const int divider = x + host.panel_origin_x() - host.content_x - 1;
        const Color ink = host.colors()->slots[size_t(PaletteSlot::dark_gray)];
        for (int row = 0; row < host.content_h; ++row)
            target.put(divider, y + row, U'|', ink);
    }
    if (host.toasts && !host.toasts->empty())
        host.toasts->paint(target, ui::theme_from_palette(*host.colors()),
                           {x, y, host.content_w, host.content_h});
}

} // namespace phos::cart_frame
