#include "ui/frame.hpp"

#include "core/screen.hpp"
#include "core/surface.hpp"
#include "core/text.hpp"
#include "ui/layout.hpp"

#include <algorithm>
#include <cmath>

namespace phos::ui {

namespace {

Color resolve_fg(const Node& node, const Theme& theme) {
    if (node.props.has_fg) return node.props.fg;
    if (node.props.danger) return theme.danger;
    if (node.props.accent) return theme.accent;
    if (node.props.dim) return theme.text_dim;
    return theme.text;
}

Color resolve_bg(const Node& node, const Theme& theme) {
    if (node.props.has_bg) return node.props.bg;
    return theme.surface;
}

/// 单行按宽度裁剪：省略号优先，绝不切出半个宽字
std::string fit_line(std::string_view value, int width, Overflow mode) {
    if (width <= 0) return {};
    if (text::display_width(value) <= width) return std::string(value);
    if (mode != Overflow::ellipsis || width < 2) return text::truncate(value, width);
    return text::truncate(value, width - 1) + "\xE2\x80\xA6";
}

int line_width(std::string_view value, int scale) { return text::display_width(value) * scale; }

int aligned_x(const Node& node, int width) {
    switch (node.props.align_h) {
        case Align::center: return node.inner.x + std::max(0, (node.inner.w - width) / 2);
        case Align::end: return node.inner.x + std::max(0, node.inner.w - width);
        default: return node.inner.x;
    }
}

int aligned_y(const Node& node, int height) {
    if (node.props.align_v != Align::center) return node.inner.y;
    return node.inner.y + std::max(0, (node.inner.h - height) / 2);
}

} // namespace

namespace {

void paint_node(Screen& screen, Node& node, const Theme& theme, const State& state,
                const std::string& screen_id, const std::string& focus);

/// 整棵子树平移（scroll 绘制时把子项移到临时视口坐标系，画完再移回）
void shift_subtree(Node& node, int dx, int dy) {
    node.rect.x += dx;
    node.rect.y += dy;
    node.inner.x += dx;
    node.inner.y += dy;
    for (Node& child : node.children) shift_subtree(child, dx, dy);
}

void paint_border(Screen& screen, const Node& node, const Theme& theme, bool focused) {
    const Rect rect = node.rect;
    if (rect.w < 2 || rect.h < 2) return;
    Glyphs g = theme.glyphs;
    // 每种线型只占一格，切换外观不会改变布局或焦点范围。
    switch (node.props.border) {
        case Border::line:
        case Border::corners: g = {U'─', U'│', U'┌', U'┐', U'└', U'┘'}; break;
        case Border::double_line: g = {U'═', U'║', U'╔', U'╗', U'╚', U'╝'}; break;
        case Border::rounded: g = {U'─', U'│', U'╭', U'╮', U'╰', U'╯'}; break;
        case Border::heavy: g = {U'━', U'┃', U'┏', U'┓', U'┗', U'┛'}; break;
        default: break;
    }
    const bool corners = node.props.border == Border::corners;
    const Color color = node.props.border_color.value_or(focused ? theme.border_focus : theme.border);
    const Color bg = node.props.opaque ? resolve_bg(node, theme) : kKeepBg;
    Surface surface(screen, rect.x, rect.y, rect.w, rect.h);
    for (int x = 1; !corners && x < rect.w - 1; ++x) {
        surface.put(x, 0, g.h, color, bg);
        surface.put(x, rect.h - 1, g.h, color, bg);
    }
    for (int y = 1; !corners && y < rect.h - 1; ++y) {
        surface.put(0, y, g.v, color, bg);
        surface.put(rect.w - 1, y, g.v, color, bg);
    }
    surface.put(0, 0, g.tl, color, bg);
    surface.put(rect.w - 1, 0, g.tr, color, bg);
    surface.put(0, rect.h - 1, g.bl, color, bg);
    surface.put(rect.w - 1, rect.h - 1, g.br, color, bg);
    if (!node.props.title.empty() && rect.w >= 6) {
        const std::string title = " " + text::truncate(node.props.title, rect.w - 5) + " ";
        const int spare = rect.w - text::display_width(title);
        const int x = node.props.title_align == Align::center ? spare / 2 :
                      node.props.title_align == Align::end ? spare - 2 : 2;
        surface.print(x, 0, title, node.props.title_color.value_or(color), bg);
    }
}

void paint_text(Screen& screen, const Node& node, const Theme& theme) {
    const int scale = node.props.scale > 0 ? node.props.scale : 1;
    const int width = node.inner.w;
    if (width <= 0 || node.props.text.empty()) return;
    Surface surface(screen, node.inner.x, node.inner.y, node.inner.w, node.inner.h);
    const Color fg = resolve_fg(node, theme);
    const Color bg = node.props.opaque ? resolve_bg(node, theme) : kKeepBg;

    std::vector<std::string> lines;
    if (node.props.overflow == Overflow::wrap && width / scale >= 1) {
        const size_t cap = node.props.lines > 0 ? static_cast<size_t>(node.props.lines) : 1024;
        lines = text::wrap(node.props.text, static_cast<size_t>(std::max(1, width / scale)), cap);
    } else {
        lines.push_back(fit_line(node.props.text, std::max(1, width / scale),
                                 node.props.overflow));
    }
    int y = aligned_y(node, static_cast<int>(lines.size()) * scale);
    for (const std::string& line : lines) {
        const int x = aligned_x(node, line_width(line, scale));
        surface.print(x - node.inner.x, y - node.inner.y, line, fg, bg,
                      static_cast<uint8_t>(scale));
        y += scale;
    }
}

void paint_list(Screen& screen, const Node& node, const Theme& theme, const State& state,
                const std::string& screen_id, const std::string& focus) {
    const auto screen_it = state.screens.find(screen_id);
    const WidgetState* widget = nullptr;
    if (screen_it != state.screens.end()) {
        const auto it = screen_it->second.widgets.find(node.id);
        if (it != screen_it->second.widgets.end()) widget = &it->second;
    }
    const int cursor = widget ? widget->cursor : 0;
    const int scroll = widget ? widget->scroll : 0;
    const int visible = std::max(1, node.inner.h);
    Surface surface(screen, node.inner.x, node.inner.y, node.inner.w, node.inner.h);
    const bool focused = node.id == focus;
    const Color bg = node.props.opaque ? resolve_bg(node, theme) : kKeepBg;
    for (int row = 0; row < visible; ++row) {
        const int index = scroll + row;
        if (index >= static_cast<int>(node.props.items.size())) break;
        const bool selected = index == cursor;
        const bool disabled = static_cast<size_t>(index) < node.props.disabled.size() &&
                              node.props.disabled[static_cast<size_t>(index)];
        const Color fg = disabled ? theme.disabled
                                  : (selected && focused ? theme.selection_fg : resolve_fg(node, theme));
        const bool highlight = selected && focused && theme.highlight_row;
        const Color row_bg = highlight ? theme.selection_bg : bg;
        if (highlight)
            screen.fill(node.inner.x, node.inner.y + row, node.inner.w, 1, U' ', fg, theme.selection_bg);
        surface.put(node.props.indent, row,
                    selected ? theme.glyphs.cursor : U' ', focused ? theme.accent : fg, row_bg);
        const std::string& item = node.props.items[static_cast<size_t>(index)];
        const int text_x = node.props.indent + node.props.text_gap;
        const int width = std::max(0, node.inner.w - text_x);
        surface.print(text_x, row, fit_line(item, width, Overflow::ellipsis), fg, row_bg);
    }
}

void paint_node(Screen& screen, Node& node, const Theme& theme, const State& state,
                const std::string& screen_id, const std::string& focus) {
    const bool focused = !node.id.empty() && node.id == focus;

    if (node.props.opaque) {
        Surface surface(screen, node.rect.x, node.rect.y, node.rect.w, node.rect.h);
        surface.fill(0, 0, node.rect.w, node.rect.h, U' ', resolve_fg(node, theme),
                     resolve_bg(node, theme));
    }
    if (node.props.border != Border::none) paint_border(screen, node, theme, focused);

    switch (node.kind) {
        case Kind::scroll: {
            // 视口裁剪：子项先画进"视口大小的临时屏"，再把非空格搬回主屏。
            // 这样任意子项（含嵌套容器/宽字/缩放块）都被天然裁在视口内，
            // 不需要给每个绘制函数都加一个 clip 参数
            if (node.inner.w <= 0 || node.inner.h <= 0) break;
            Screen viewport(node.inner.w, node.inner.h);
            viewport.clear_transparent();
            const int dx = -node.inner.x;
            const int dy = -node.inner.y;
            for (Node& child : node.children) {
                shift_subtree(child, dx, dy);
                paint_node(viewport, child, theme, state, screen_id, focus);
                shift_subtree(child, -dx, -dy);
            }
            for (int y = 0; y < viewport.height(); ++y) {
                for (int x = 0; x < viewport.width(); ++x) {
                    const Cell& cell = viewport.at(x, y);
                    if (cell.ch != U' ' || cell.alpha != 0)
                        screen.set(node.inner.x + x, node.inner.y + y, cell);
                }
            }

            // 滚动条：只画位置指示（没有鼠标拖拽），让"还有内容"一眼可见。
            // 轨道/滑块用主题字形，颜色取次要文字色，不抢内容
            if (node.props.scrollbar) {
                int content_w = 0;
                int content_h = 0;
                for (const Node& child : node.children) {
                    content_w = std::max(content_w, child.rect.x + child.rect.w);
                    content_h = std::max(content_h, child.rect.y + child.rect.h);
                }
                const int content_w_rel = content_w - node.inner.x + node.props.scroll_x;
                const int content_h_rel = content_h - node.inner.y + node.props.scroll;
                const int max_scroll_y = std::max(0, content_h_rel - node.inner.h);
                const int max_scroll_x = std::max(0, content_w_rel - node.inner.w);
                const Color track = theme.text_dim;
                const Color thumb = theme.text;
                const auto bar_cell = [&](int x, int y, bool on) {
                    screen.put(x, y, on ? theme.glyphs.scroll_thumb : theme.glyphs.scroll_track,
                               on ? thumb : track);
                };
                if (max_scroll_y > 0 && node.inner.h > 1) {
                    const int x = node.inner.x + node.inner.w - 1;
                    const int track_h = node.inner.h;
                    const int thumb_h = std::clamp(
                        track_h * node.inner.h / (node.inner.h + max_scroll_y), 1, track_h);
                    const int span = track_h - thumb_h;
                    const int pos = max_scroll_y > 0
                                        ? span * node.props.scroll / max_scroll_y
                                        : 0;
                    for (int i = 0; i < track_h; ++i)
                        bar_cell(x, node.inner.y + i, i >= pos && i < pos + thumb_h);
                }
                if (max_scroll_x > 0 && node.inner.w > 1) {
                    const int y = node.inner.y + node.inner.h - 1;
                    const int track_w = node.inner.w;
                    const int thumb_w = std::clamp(
                        track_w * node.inner.w / (node.inner.w + max_scroll_x), 1, track_w);
                    const int span = track_w - thumb_w;
                    const int pos = max_scroll_x > 0
                                        ? span * node.props.scroll_x / max_scroll_x
                                        : 0;
                    for (int i = 0; i < track_w; ++i)
                        bar_cell(node.inner.x + i, y, i >= pos && i < pos + thumb_w);
                }
            }
            break;
        }
        case Kind::text: paint_text(screen, node, theme); break;
        case Kind::divider: {
            if (node.inner.w <= 0) break;
            Surface surface(screen, node.inner.x, node.inner.y, node.inner.w, node.inner.h);
            const Color color = node.props.has_fg ? node.props.fg : theme.border;
            const Color bg = node.props.opaque ? resolve_bg(node, theme) : kKeepBg;
            surface.put(0, 0, theme.glyphs.h, color, bg);
            surface.print(1, 0, std::string(static_cast<size_t>(std::max(0, node.inner.w - 1)),
                                            theme.glyphs.h),
                          color, bg);
            break;
        }
        case Kind::spacer: break;
        case Kind::list:
            paint_list(screen, node, theme, state, screen_id, focus);
            break;
        case Kind::option:
        case Kind::button: {
            if (node.inner.w <= 0) break;
            Surface surface(screen, node.inner.x, node.inner.y, node.inner.w, node.inner.h);
            const Color fg = node.props.enabled ? (focused ? theme.selection_fg : resolve_fg(node, theme))
                                                : theme.disabled;
            const Color bg = focused && theme.highlight_row ? theme.selection_bg :
                             node.props.opaque ? resolve_bg(node, theme) : kKeepBg;
            if (focused && theme.highlight_row)
                screen.fill(node.inner.x, node.inner.y, node.inner.w, 1, U' ', fg, theme.selection_bg);
            if (focused)
                surface.put(node.props.indent, 0, theme.glyphs.cursor, theme.accent, bg);
            const int text_x = node.props.indent + node.props.text_gap;
            surface.print(text_x, 0,
                          fit_line(node.props.text, std::max(0, node.inner.w - text_x),
                                   Overflow::ellipsis),
                          fg, bg);
            break;
        }
        case Kind::table: {
            if (node.inner.w <= 0 || node.inner.h <= 0) break;
            const auto widths = table_column_widths(node.props, node.inner.w);
            if (widths.empty()) break;
            Surface surface(screen, node.inner.x, node.inner.y, node.inner.w, node.inner.h);
            const Color bg = node.props.opaque ? resolve_bg(node, theme) : kKeepBg;
            const Color row_fg = node.props.has_fg ? node.props.fg : theme.text;
            const int columns = static_cast<int>(widths.size());
            const auto column_x = [&](int index) {
                int x = 0;
                for (int i = 0; i < index; ++i) x += widths[static_cast<size_t>(i)] + 2;
                return x;
            };
            int y = 0;
            const auto paint_row = [&](const std::vector<std::string>& cells, Color fg) {
                for (int i = 0; i < columns; ++i) {
                    const int width = widths[static_cast<size_t>(i)];
                    if (width <= 0) continue;
                    const std::string cell =
                        i < static_cast<int>(cells.size()) ? cells[static_cast<size_t>(i)]
                                                          : std::string();
                    const Align align = i < static_cast<int>(node.props.col_align.size())
                                            ? node.props.col_align[static_cast<size_t>(i)]
                                            : Align::start;
                    const std::string shown = fit_line(cell, width, node.props.overflow);
                    const int gap = std::max(0, width - text::display_width(shown));
                    int left = 0;
                    if (align == Align::center) left = gap / 2;
                    else if (align == Align::end) left = gap;
                    surface.print(column_x(i) + left, y, shown, fg, bg);
                }
                ++y;
            };
            if (!node.props.columns.empty()) {
                paint_row(node.props.columns, theme.text_dim);
                for (int x = 0; x < node.inner.w; ++x)
                    surface.put(x, y, theme.glyphs.table_rule, theme.border, bg);
                ++y;
            }
            for (const auto& row : node.props.rows) paint_row(row, row_fg);
            break;
        }
        case Kind::stat: {
            if (node.inner.w <= 0) break;
            Surface surface(screen, node.inner.x, node.inner.y, node.inner.w, node.inner.h);
            const Color bg = node.props.opaque ? resolve_bg(node, theme) : kKeepBg;
            const int label_w = node.props.label_w > 0 ? node.props.label_w : theme.metrics.label_w;
            surface.print(0, 0,
                          fit_line(node.props.text, std::max(0, node.inner.w - label_w - 1),
                                   Overflow::ellipsis),
                          theme.text_dim, bg);
            const int value_w = text::display_width(node.props.value);
            surface.print(std::max(0, node.inner.w - value_w - 1), 0,
                          fit_line(node.props.value, node.inner.w, Overflow::ellipsis),
                          node.props.accent ? theme.accent : resolve_fg(node, theme), bg);
            break;
        }
        case Kind::checkbox: {
            if (node.inner.w <= 0) break;
            Surface surface(screen, node.inner.x, node.inner.y, node.inner.w, node.inner.h);
            const auto it = state.screens.find(screen_id);
            bool checked_value = false;
            if (it != state.screens.end()) {
                const auto widget = it->second.widgets.find(node.id);
                if (widget != it->second.widgets.end()) checked_value = widget->second.checked;
            }
            const Color fg = node.props.enabled ? (focused ? theme.selection_fg : resolve_fg(node, theme))
                                                : theme.disabled;
            const Color bg = focused && theme.highlight_row ? theme.selection_bg :
                             node.props.opaque ? resolve_bg(node, theme) : kKeepBg;
            if (focused && theme.highlight_row)
                screen.fill(node.inner.x, node.inner.y, node.inner.w, 1, U' ', fg, theme.selection_bg);
            if (focused)
                surface.put(node.props.indent, 0, theme.glyphs.cursor, theme.accent, bg);
            const int box_x = node.props.indent + node.props.text_gap;
            surface.print(box_x, 0, checked_value ? "[x]" : "[ ]", focused ? theme.accent : fg, bg);
            surface.print(box_x + 4, 0,
                          fit_line(node.props.text, std::max(0, node.inner.w - box_x - 4),
                                   Overflow::ellipsis),
                          fg, bg);
            break;
        }
        case Kind::field: {
            if (node.inner.w <= 0) break;
            const auto it = state.screens.find(screen_id);
            std::string value = node.props.text;
            if (it != state.screens.end()) {
                const auto widget = it->second.widgets.find(node.id);
                if (widget != it->second.widgets.end() && widget->second.input)
                    value = widget->second.input->value();
            }
            Surface surface(screen, node.inner.x, node.inner.y, node.inner.w, node.inner.h);
            const Color bg = node.props.opaque ? resolve_bg(node, theme) : kKeepBg;
            const bool empty = value.empty();
            const std::string shown = empty ? node.props.text : value;
            const Color fg = empty ? theme.text_dim : resolve_fg(node, theme);
            surface.put(node.props.indent, 0, U'>', focused ? theme.accent : theme.text_dim, bg);
            surface.print(node.props.indent + 2, 0,
                          fit_line(shown, std::max(0, node.inner.w - node.props.indent - 2),
                                   Overflow::ellipsis),
                          fg, bg);
            if (focused && !empty) {
                const int caret = node.props.indent + 2 + text::display_width(value);
                if (caret < node.inner.w) surface.put(caret, 0, U'_', theme.accent, bg);
            }
            break;
        }
        case Kind::bar: {
            if (node.inner.w < 2) break;
            Surface surface(screen, node.inner.x, node.inner.y, node.inner.w, node.inner.h);
            const Color bg = node.props.opaque ? resolve_bg(node, theme) : kKeepBg;
            // ratio 来自调用方/脚本：非有限（NaN/inf）不得进入 int 转换（UB），一律按 0；其余钳到 0..1
            const float ratio = std::isfinite(node.props.ratio)
                                    ? std::clamp(node.props.ratio, 0.0f, 1.0f)
                                    : 0.0f;
            const int span = node.inner.w - 2;
            const int filled = static_cast<int>(ratio * static_cast<float>(span) + 0.5f);
            // 填充色可由 fg 覆盖：血条/油条/经验条需要不同颜色，但形状仍是同一个组件
            const Color fill = node.props.has_fg ? node.props.fg : theme.accent;
            surface.put(0, 0, U'[', theme.border, bg);
            surface.put(node.inner.w - 1, 0, U']', theme.border, bg);
            for (int i = 0; i < span; ++i) {
                const bool on = i < filled;
                surface.put(1 + i, 0, on ? U'#' : U'-', on ? fill : theme.disabled, bg);
            }
            break;
        }
        case Kind::hint: {
            if (node.inner.w <= 0 || node.props.items.empty()) break;
            Surface surface(screen, node.inner.x, node.inner.y, node.inner.w, node.inner.h);
            const auto fg = node.props.has_fg ? node.props.fg : theme.text_dim;
            const auto bg = node.props.opaque ? resolve_bg(node, theme) : kKeepBg;
            int row = 0, used = 0;
            std::string line;
            auto emit = [&] {
                surface.print(0, row++, fit_line(line, node.inner.w, Overflow::ellipsis), fg, bg);
                line.clear();
                used = 0;
            };
            for (size_t i = 0; i < node.props.items.size(); i += 2) {
                std::string item = "[" + node.props.items[i] + "]";
                if (i + 1 < node.props.items.size()) item += " " + node.props.items[i + 1];
                const int width = text::display_width(item);
                if (!line.empty() && node.props.overflow == Overflow::wrap &&
                    row + 1 < node.inner.h && used + 2 + width > node.inner.w) emit();
                if (!line.empty()) {
                    line += "  ";
                    used += 2;
                }
                line += item;
                used += width;
            }
            emit();
            break;
        }
        default: break;
    }

    if (node.kind != Kind::scroll)
        for (Node& child : node.children)
            paint_node(screen, child, theme, state, screen_id, focus);
}

} // namespace

void Frame::paint(Screen& screen) {
    paint_node(screen, root_, theme_, state_, screen_id_, focused_id_);
}

} // namespace phos::ui
