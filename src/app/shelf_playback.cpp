#include "app/shelf_playback.hpp"

#include "api/host_api.hpp"

#include <memory>
#include <utility>

namespace phos {

void ShelfPlayback::sync_display(const HostContext& source) {
    context_.screen = source.screen;
    context_.input = source.input;
    context_.palette = source.palette;
    context_.language = source.language;
    context_.content_x = source.content_x;
    context_.content_y = source.content_y;
    context_.content_w = source.content_w;
    context_.content_h = source.content_h;
    context_.cell_px = source.cell_px;
    context_.glyph_metrics = source.glyph_metrics;
    context_.pixel_font = source.pixel_font;
    context_.frame = source.frame;
    context_.fps = source.fps;
}

void ShelfPlayback::reset() {
    context_.reset_script();
    script_.reset();
    context_.time = 0;
}

bool ShelfPlayback::load(const std::string& dir, const HostContext& host, std::string& error) {
    reset();
    sync_display(host);
    context_.rng = host.rng;
    context_.layers.reset(host.content_w, host.content_h);
    script_ = std::make_unique<Cartridge>();
    if (script_->load_shelf(dir, context_)) return true;
    error = script_->error();
    reset();
    return false;
}

bool ShelfPlayback::tick(float dt, const HostContext& host, std::string& error) {
    sync_display(host);
    context_.time += dt;
    if (!script_ || script_->update(dt)) return true;
    error = script_->error();
    return false;
}

bool ShelfPlayback::draw(Screen& screen, const ui::Rect& content, const ShelfView& view,
                         const ui::Style& style, Color panel, std::string& error) {
    if (!script_) return false;  // 无脚本：由 App 走内置样式（本类不拥有回退方案）

    // 把架子状态翻成只读 ctx：颜色取自卡带架所用的 ui::Style + 主题面板色，
    // 内容包照搬上色，引擎不替内容定色
    ShelfDrawContext ctx;
    ctx.carts = view.carts;
    ctx.cursor = view.cursor;
    ctx.content_x = content.x;
    ctx.content_y = content.y;
    ctx.content_w = content.w;
    ctx.content_h = content.h;
    ctx.english = view.lang == Lang::en;
    ctx.fg = style.fg;
    ctx.accent = style.accent;
    ctx.frame = style.frame;
    ctx.dim = style.dim;
    ctx.bg = style.bg;
    ctx.panel = panel;
    ctx.time = context_.time;

    context_.layers.clear_all();
    if (script_->shelf_draw(ctx)) return true;
    error = script_->error();
    return false;
}

} // namespace phos
