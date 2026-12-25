#include "shell/showcase.hpp"

#include "core/text.hpp"
#include "shell/finish.hpp"

#include <algorithm>
#include <cmath>
#include <sstream>

namespace phos::shelf {
namespace {

using finish::mix;

// 封面使用 160×44 子格。每格取两种颜色与象限掩码，保留字符屏幕的读回语义。
struct Dusk {
    Color sky, horizon, sun, water;
};

constexpr Dusk kCovers[] = {
    {{39, 32, 97}, {248, 104, 134}, {255, 207, 121}, {51, 159, 201}},
    {{15, 42, 91}, {37, 177, 187}, {186, 255, 219}, {63, 112, 216}},
    {{54, 25, 85}, {213, 90, 189}, {255, 180, 125}, {126, 97, 224}},
    {{25, 44, 91}, {111, 127, 234}, {255, 224, 171}, {54, 207, 195}},
};

constexpr int kArtRows = 22;
constexpr int kShore = 31;

int ridge(int x, int seed, int period) {
    const int step = x / period;
    auto height = [seed](int i) { return (i * i * 17 + i * 43 + seed * 23) % 13; };
    return (height(step) * (period - x % period) + height(step + 1) * (x % period)) / period;
}

Color landscape(int x, int y, const Dusk& ink, int seed) {
    constexpr Color night{12, 15, 42};
    const int dx = x - 119;
    const int dy = y - 18;
    const int d2 = dx * dx + dy * dy;
    if (y >= kShore) {
        const int depth = y - kShore;
        const int ripple = ((x + y * 17) / (2 + y % 7) * 37 + y * 31) % 19;
        const float light = 1.f - std::abs(dx + ripple - 9) / 23.f;
        Color lake = mix(ink.water, night, .35f + depth * .05f);
        if (ripple > 14) lake = mix(lake, ink.water, .32f);
        return mix(lake, ink.sun, light * (ripple > 10 ? .92f : .25f));
    }

    Color sky = mix(ink.sky, ink.horizon, y / 29.f);
    sky = mix(sky, ink.sun, .40f - d2 * .00072f);
    if (d2 < 145 && (dy < 1 || dy % 3 != 1))
        sky = mix(ink.sun, ink.horizon, (dy + 12) * .028f);
    else if (y < 17 && d2 > 180 && (x * 113 + y * 53 + x * y) % 117 == 0)
        sky = mix(ink.sun, Color::white, .45f);

    const int far = 29 - ridge(x, seed, 12) + (x * 13 % 5) / 3;
    const int near = 34 - ridge(x + 9, seed + 3, 9) - std::abs(dx) / 12;
    if (y >= far) sky = mix(ink.sky, ink.horizon, .28f);
    if (y >= near) sky = mix(night, ink.sky, .58f);
    if (y >= 33 - std::abs(dx) / 5 - ridge(x, seed, 6) / 3) sky = night;
    return sky;
}

void draw_cover(Screen& screen, const ui::Rect& area, const ui::Style& style, int seed,
                float time) {
    const auto& ink = kCovers[seed % 4];
    for (int y = 0; y < kArtRows; ++y) {
        for (int x = 0; x < area.w; ++x) {
            const float opacity = std::clamp((x - 24) / 24.f, .12f, 1.f);
            const auto sample = [&](int i) {
                return mix(style.bg, landscape(2*x + i%2, 2*y + i/2, ink, seed), opacity);
            };
            const Color base = sample(0);
            Color edge = base;
            uint8_t mask = 0;
            for (int i = 1; i < 4; ++i) {
                const Color c = sample(i);
                if (std::abs(c.r-base.r) + std::abs(c.g-base.g) + std::abs(c.b-base.b) > 28) {
                    edge = c;
                    mask |= 1 << i;
                }
            }
            // 仅调制色彩，时间变化不改变字符读回或焦点。
            float gain = 1.f;
            if (x >= 39 && y >= 16) {
                gain += .11f * std::sin(2.2f * time + .44f * x + 1.7f * y);
            } else if (x >= 39 && y < 8 && mask) {
                gain += .13f * std::sin(1.6f * time + x);
            }
            screen.put(area.x + x, area.y + 3 + y, Screen::quadrant_glyph(mask),
                       scale_color(edge, gain), scale_color(base, gain));
        }
    }
}

std::string number(int n) {
    return (n < 10 ? "0" : "") + std::to_string(n);
}

// 英文简介优先按单词折行。没有空格的语言与超长单词按格宽切分。
std::vector<std::string> description_lines(const std::string& description, Lang lang) {
    constexpr int width = 34;
    constexpr int limit = 4;
    if (lang != Lang::en) return text::wrap(description, width, limit);

    std::istringstream words(description);
    std::vector<std::string> lines;
    std::string word;
    while (words >> word) {
        if (text::display_width(word) > width) return text::wrap(description, width, limit);
        if (!lines.empty() && text::display_width(lines.back() + " " + word) <= width) {
            lines.back() += " " + word;
        } else if (lines.size() < limit) {
            lines.push_back(word);
        } else {
            lines.back() = text::truncate(lines.back(), width - 3) + "...";
            break;
        }
    }
    return lines;
}

void draw_details(Screen& s, const ui::Rect& a, const ShelfView& view, const ui::Style& style) {
    const auto& cart = view.carts->at(view.cursor);
    const auto name = display_name(cart, view.lang);
    const int x = a.x + 4;
    const int size = text::display_width(name) > 18 ? 1 : 2;
    s.print(x, a.y + 6, "VOL. " + number(view.cursor + 1), style.accent);
    s.print(x, a.y + 9, text::truncate(name, 36 / size), style.fg, kKeepBg, size);
    const std::string credits = cart.author + (cart.version.empty() ? "" : "   /   v" + cart.version);
    s.print(x, a.y + 13, text::truncate(credits, 33), style.dim);
    const auto& desc = cart.error.empty() ? cart.desc.get(view.lang == Lang::en) : cart.error;
    int y = a.y + 16;
    for (const auto& line : description_lines(desc, view.lang)) {
        s.print(x, y, line, style.fg);
        y += 2;
    }
}

void draw_case(Screen& s, const CartInfo& cart, int x, int y, int index,
               bool active, Lang lang, const ui::Style& style) {
    constexpr int width = 14;
    const auto tint = kCovers[index % 4].water;
    const Color shell = active ? style.accent : mix(style.bg, tint, .46f);
    const Color label = mix(style.bg, tint, active ? .25f : .13f);
    s.fill(x + 1, y, width - 2, 11, U' ', shell, shell);
    s.fill(x, y + 1, width, 9, U' ', shell, shell);
    s.fill(x + 1, y + 1, width - 2, 9, U' ', label, label);
    s.print(x + 2, y, number(index + 1), style.bg);
    s.print(x + 9, y, "///", style.bg);
    for (int dx = 3; dx < width - 3; ++dx)
        s.put(x + dx, y + 10, U'|', shell, style.bg);
    int step = 1;
    for (const auto& row : cart.icon_rows)
        step = std::max(step, (text::display_width(row) + 10) / 11);
    step = std::max(step, (static_cast<int>(cart.icon_rows.size()) + 6) / 7);
    ui::icon(s, cart.icon_rows, cart.icon_colors, x + 7, y + 5, step,
             active ? 1.f : .78f, style.accent, true);
    auto name = display_name(cart, lang);
    if (text::display_width(name) > width) name = text::truncate(name, width - 3) + "...";
    s.print(x + (width - text::display_width(name))/2, y + 12, name,
            active ? style.accent : style.dim);
}

} // namespace

void draw_showcase(Screen& screen, const ui::Rect& content, const ShelfView& view,
                   const ui::Style& style) {
    const int n = static_cast<int>(view.carts->size());
    draw_cover(screen, content, style, view.cursor, view.time);
    draw_details(screen, content, view, style);

    const int visible = std::min(5, n);
    const int first = std::clamp(view.cursor - 2, 0, n - visible);
    const int origin = content.x + (content.w - visible * 16) / 2 + 1;
    const int lift = static_cast<int>(2.f * std::min(1.f, std::abs(view.position - view.cursor)));
    for (int i = 0; i < visible; ++i) {
        const int index = first + i;
        const bool active = index == view.cursor;
        draw_case(screen, view.carts->at(index), origin + 16*i,
                  content.y + (active ? 26 + lift : 28), index, active, view.lang, style);
    }
}

} // namespace phos::shelf
