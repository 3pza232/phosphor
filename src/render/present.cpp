#include "render/renderer.hpp"

#include "core/composition.hpp"

namespace phos {

void Renderer::present(const FrameView& view) {
    if (!view.base || view.base->width() <= 0 || view.base->height() <= 0) return;
    if (const auto* art = view.cabinet.art) {
        const int w = view.base->width() * cell_w_, h = view.base->height() * cell_h_;
        const auto frame = view.cabinet.bounds(w, h);
        const auto saved = crt_;
        crt_ = {};
        win_w_px_ = float(w);
        win_h_px_ = float(h);
        painting_case_ = true;
        draw_pixels(*art, 0, 0, view.base->width(), view.base->height());
        painting_case_ = false;
        crt_ = saved;

        // 物理帧缓冲可能由窗口系统缩放。上下边界分别取整，避免留下缝隙。
        auto sx = [&](int x) { return (x * fb_w_ + frame.w / 2) / frame.w; };
        auto sy = [&](int y) { return (y * fb_h_ + frame.h / 2) / frame.h; };
        viewport_ = {sx(frame.x), fb_h_ - sy(frame.y + h),
                     sx(frame.x + w) - sx(frame.x), sy(frame.y + h) - sy(frame.y)};
    }
    draw(*view.base);
    if (view.layers) draw_layers(*view.layers, view.content.x, view.content.y);
    if (view.overlay && view.chrome) draw_overlay(*view.chrome, view.content.x, view.content.y);
    viewport_ = {};
}

} // namespace phos
