#include "render/renderer.hpp"

#include "core/composition.hpp"

namespace phos {

void Renderer::present(const FrameView& view) {
    if (!view.base) return;
    draw(*view.base);
    if (view.layers) draw_layers(*view.layers, view.content.x, view.content.y);
    if (view.overlay && view.chrome) draw_overlay(*view.chrome, view.content.x, view.content.y);
}

} // namespace phos
