#include "api/draw_region.hpp"

#include "api/ui_api.hpp"
#include "core/log.hpp"
#include "core/text.hpp"
#include "core/pixel_batch.hpp"
#include <stdexcept>

#include <algorithm>
#include <utility>

namespace phos {

namespace {

/// 区域锚定到的面的左边界与宽度：内容区（默认）或侧栏面板
int anchor_x(const HostContext& host, const std::string& anchor) {
    return anchor == "panel" ? host.panel_origin_x() : host.content_x;
}

int anchor_w(const HostContext& host, const std::string& anchor) {
    return anchor == "panel" ? host.panel_w : host.content_w;
}

} // namespace

DrawRegion::DrawRegion(HostContext& host, std::string anchor, std::string layer, int x, int y,
                       int w, int h)
    : host_(host), anchor_(std::move(anchor)), layer_(std::move(layer)), x_(x), y_(y), w_(w), h_(h) {
    // 与锚定面的可用范围求交：越界部分直接不要，而不是让每次绘制各自做边缘判断。
    // 求交只做一次，字段给出的就是"实际能画的区域"。
    const int limit_w = anchor_w(host_, anchor_);
    const int limit_h = host_.content_h;
    const int left = std::max(x_, 0);
    const int top = std::max(y_, 0);
    // 右/下边界用 64 位：脚本可能传接近 INT_MAX 的 w/h，int 相加会溢出（UB）
    const int right =
        static_cast<int>(std::min<long long>(static_cast<long long>(x_) + w_, limit_w));
    const int bottom =
        static_cast<int>(std::min<long long>(static_cast<long long>(y_) + h_, limit_h));
    x_ = left;
    y_ = top;
    w_ = std::max(0, right - left);
    h_ = std::max(0, bottom - top);
}

Screen& DrawRegion::screen() const {
    if (Layer* layer = resolved_layer()) return layer->cells;
    return *host_.screen;
}

Layer* DrawRegion::resolved_layer() const {
    if (layer_.empty()) return nullptr;
    if (Layer* layer = host_.layers.find(layer_)) return layer;
    // 层没了（注销过、或名字写错）：回落到内容区。画在别处比什么都不画更难查，
    // 所以留痕——只留一次
    if (!warned_missing_layer_) {
        warned_missing_layer_ = true;
        log::warn("phos.ui.region: layer \"" + layer_ + "\" 不存在，回落到内容区");
    }
    return nullptr;
}

// 局部 → 绝对：锚定面起点 + **区域自身的偏移** + 区域内坐标。
// 少了中间那项，整块区域会落到面的左上角，而不是区域自己的位置。
// 层缓冲自带原点（内容区局部），所以那一路上"锚定面起点"是 0
int DrawRegion::abs_x(int x) const {
    const int base = resolved_layer() ? 0 : anchor_x(host_, anchor_);
    return base + x_ + x;
}
int DrawRegion::abs_y(int y) const {
    const int base = resolved_layer() ? 0 : host_.content_y;
    return base + y_ + y;
}

int DrawRegion::room_w() const {
    // w_ 是构造时与当时面宽的交集：面板之后被 phos.panel.resize 改窄，它就会偏大
    const int room = anchor_w(host_, anchor_) - x_;
    return w_ < room ? w_ : room;
}

int DrawRegion::clip_w(int x, int w) const {
    const int avail = room_w() - x;
    if (avail <= 0) return 0;
    return w < avail ? w : avail;
}

int DrawRegion::flush(PixelBatch& batch) const {
    if (!layer_.empty() && !host_.layers.find(layer_))
        throw std::invalid_argument("pixels: target layer no longer exists");
    return batch.flush(surface_of());
}

Surface DrawRegion::surface_of() const {
    // 区域矩形只由 bounds() 换算：Surface 与原语裁剪共用同一份坐标，避免两处各算一遍
    const ui::Rect area = bounds();
    return Surface(screen(), area.x, area.y, area.w, area.h);
}

ui::Style DrawRegion::style() const { return cart_style(host_); }

ui::Rect DrawRegion::bounds() const {
    return ui::Rect{abs_x(0), abs_y(0), room_w(), h_};
}

void DrawRegion::clear(Color fg, Color bg) { surface_of().clear(fg, bg); }

void DrawRegion::put(int x, int y, char32_t ch, Color fg, Color bg, uint8_t scale) {
    surface_of().put(x, y, ch, fg, bg, scale);
}

void DrawRegion::print(int x, int y, std::string_view text, Color fg, Color bg, uint8_t scale) {
    surface_of().print(x, y, text, fg, bg, scale);
}

void DrawRegion::fill(int x, int y, int w, int h, char32_t ch, Color fg, Color bg) {
    surface_of().fill(x, y, w, h, ch, fg, bg);
}

void DrawRegion::blit(int x, int y, const std::vector<std::string>& rows, Color fg, Color bg) {
    surface_of().blit(x, y, rows, fg, bg);
}

bool DrawRegion::blend(int x, int y, char32_t ch, Color fg) {
    return surface_of().blend(x, y, ch, fg);
}

void DrawRegion::back(int x, int y, Color bg) { surface_of().back(x, y, bg); }

void DrawRegion::back_rect(int x, int y, int w, int h, Color bg) {
    surface_of().back_rect(x, y, w, h, bg);
}

void DrawRegion::plot(int x2, int y2, Color fg) { surface_of().plot(x2, y2, fg); }

void DrawRegion::frame(std::string_view title) {
    ui::frame(screen(), bounds(), title, style());
}

void DrawRegion::divider(int y) {
    if (y < 0 || y >= h_) return;
    const ui::Rect area = bounds();
    const ui::Style s = style();
    ui::divider(screen(), area.x, area.y + y, area.w, s.dim, s.bg);
}

void DrawRegion::bar(int x, int y, int w, float ratio) {
    if (y < 0 || y >= h_) return;
    const ui::Rect area = bounds();
    ui::bar(screen(), area.x + x, area.y + y, clip_w(x, w), ratio, style());
}

void DrawRegion::menu(int x, int y, int w, const std::vector<std::string>& items, int selected,
                      int h) {
    if (items.empty()) return;
    const int height = h > 0 ? h : static_cast<int>(items.size());
    if (y + height <= 0 || y >= h_) return;
    const ui::Rect area = bounds();
    ui::menu(screen(), ui::Rect{area.x + x, area.y + y, clip_w(x, w), height}, items, selected,
             style());
}

void DrawRegion::body(int x, int y, int w, std::string_view text, int max_lines) {
    if (y < 0 || y >= h_) return;
    const ui::Rect area = bounds();
    ui::text_block(screen(), area.x + x, area.y + y, clip_w(x, w), text,
                   max_lines > 0 ? max_lines : 1, style());
}

void DrawRegion::sprite(int x, int y, const std::vector<std::string>& rows,
                        const ui::SpriteColors& colors, int step, float brightness, bool solid) {
    if (rows.empty()) return;
    int art_w = 0;
    for (const auto& row : rows)
        art_w = std::max(art_w, text::display_width(row));  // 按显示列算：中文占两格
    const int art_h = static_cast<int>(rows.size());
    // ui::icon 以中心定位；这里按左上角语义换算。step/brightness 由 Lua 绑定层
    // （api::parse_step / parse_brightness）归一化，core 对直接调用者仍兜底
    const ui::Rect area = bounds();
    ui::icon(screen(), rows, colors, area.x + x + art_w / 2, area.y + y + art_h / 2, step,
             brightness, style().accent, solid);
}

void DrawRegion::sprite(int x, int y, const std::vector<std::string>& rows,
                        const std::map<std::string, Color>& colors, int step, float brightness,
                        bool solid) {
    ui::SpriteColors palette;
    for (const auto& [key, color] : colors)
        palette.set(std::string_view(key), color);
    sprite(x, y, rows, palette, step, brightness, solid);
}

void DrawRegion::sprite(int x, int y, const std::vector<std::string>& rows,
                        const std::map<char, Color>& colors, int step, float brightness,
                        bool solid) {
    if (rows.empty()) return;
    int art_w = 0;
    for (const auto& row : rows)
        art_w = std::max(art_w, text::display_width(row));
    const int art_h = static_cast<int>(rows.size());
    const ui::Rect area = bounds();
    ui::icon(screen(), rows, colors, area.x + x + art_w / 2, area.y + y + art_h / 2, step,
             brightness, style().accent, solid);
}

void DrawRegion::line(int x1, int y1, int x2, int y2, char32_t ch, Color fg, Color bg) {
    const ui::Rect clip = bounds();
    if (clip.w <= 0 || clip.h <= 0) return;
    ui::line(screen(), abs_x(x1), abs_y(y1), abs_x(x2), abs_y(y2), ch, fg, bg, &clip);
}

void DrawRegion::outline(int x, int y, int w, int h, char32_t ch, Color fg, Color bg) {
    const ui::Rect clip = bounds();
    if (clip.w <= 0 || clip.h <= 0) return;
    ui::outline(screen(), abs_x(x), abs_y(y), w, h, ch, fg, bg, &clip);
}

void DrawRegion::circle(int cx, int cy, int r, char32_t ch, Color fg, Color bg) {
    const ui::Rect clip = bounds();
    if (clip.w <= 0 || clip.h <= 0) return;
    ui::circle(screen(), abs_x(cx), abs_y(cy), r, ch, fg, bg, &clip);
}

} // namespace phos