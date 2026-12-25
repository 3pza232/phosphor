#include "shell/showcase.hpp"

#include "core/text.hpp"
#include "core/color.hpp"

#include <algorithm>
#include <cmath>
#include <sstream>

namespace phos::shelf {
namespace {

// 160×44 子格。静态的输电线与断楼轮廓，只有塔灯透过余辉闪烁。
constexpr int kArtRows = 22;

struct Skyline {
    Color black, haze, steel, sun, distant;
};

Color skyline(int x, int y, int seed, Landscape scene, const Skyline& colors) {
    const auto& [black, haze, steel, sun, distant] = colors;
    const int dx = x - 113, dy = y - 17;
    Color sky = mix(steel, haze, y / 28.f);
    const int radius = dx*dx + dy*dy;
    if (scene == Landscape::orbit) {
        const int tilt = 3*dy + dx;
        if (std::abs(tilt) < 4 && std::abs(dx)<33 && (tilt>=0 || radius>196)) return sun;
        if (radius<196) return dx + dy < -9 ? haze : steel;
        if (radius<226) return sun;
        return (x*17 + y*43 + x*y + seed)%137 == 1 ? haze : black;
    }
    if (scene == Landscape::peaks) {
        const int rough = (x*13 + seed)%5 / 2;
        if (y > 38 + (x/9)%3) return black;
        if (y > 18 + std::abs(x-144)*2/3 + rough) return steel;
        if (y > 14 + std::abs(x-94)*2/3 + rough) return distant;
        if (y > 32 + (x/7)%3) return haze;
        if (radius < 62) return sun;
        return mix(black, haze, y / 52.f);
    }
    if (scene == Landscape::tide) {
        const int u = std::abs(x - 132);
        if (y > 30) {
            const bool ripple = ((x+y*7)/(2+y%4)+y)%7 == 1;
            if (ripple && std::abs(dx)<5+(y-30)) return sun;
            return ripple ? distant : steel;
        }
        if (y > 27 + u/6 || (y>11 && u<=1+(y-11)/8) || (y==12 && u<4)) return black;
        if (y==10 && u<=1) return sun;
        if (x < 132 && std::abs(y-10)*6 < u && u < 54) return mix(sky,sun,.48f);
        return sky;
    }
    if (scene == Landscape::city) {
        const int block = x/8;
        const int roof = 26 - (block*block*7 + seed*3)%19;
        if (y>=roof && x%8!=0) {
            if (x%3==1 && y%4==0 && (x*y+seed)%7<2) return sun;
            return block%2 ? black : steel;
        }
        if (y>30) return black;
        if (y>15 + x/5%7) return distant;
    }
    if (dx*dx + dy*dy < 121 && (y < 18 || y % 3))
        sky = sun;
    if (y >= 29 - ((x / 5 * 17 + seed * 7) % 11)) sky = distant;
    if (y >= 33 - (x / 9 * 5 + seed) % 9) sky = steel;
    if (y >= 38 - (x / 13 * 7 + seed) % 6) sky = black;

    if (scene != Landscape::wires) return sky;
    for (int pole : {94, 137}) {
        const int u = std::abs(x - pole);
        const int v = y - (pole == 94 ? 12 : 4);
        if (v < 0) continue;
        if (u <= 1 || (u <= 7 && (v == 4 || v == 8)) ||
            (u % 5 == 0 && u <= 5 && (v == 3 || v == 7))) return black;
    }
    const int t = x - 94;
    const int sag = t < 0 ? 16 - t / 3 : t > 43 ? 8 + (t - 43) / 2
                                            : 16 + t * (32 - t) / 59;
    if (y == sag || y == sag + 4) return black;
    if (x >= 117 && x <= 120 && y > 22 && y < 34) return black;
    return sky;
}

void draw_cover(Screen& screen, const ui::Rect& area, const ui::Style& style, int seed,
                float time, Landscape scene) {
    const Skyline colors{style.bg, mix(style.bg, style.dim, .85f),
                         mix(style.bg, style.dim, .22f), mix(style.accent, style.fg, .46f),
                         mix(style.bg, style.dim, .45f)};
    for (int y = 0; y < kArtRows; ++y) {
        for (int x = 0; x < area.w; ++x) {
            const float opacity = std::clamp((x - 34) / 15.f, .0f, 1.f);
            const auto sample = [&](int i) {
                return mix(style.bg, skyline(2*x + i%2, 2*y + i/2, seed, scene, colors), opacity);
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
            if (scene == Landscape::wires && x == 68 && y == 1) {
                edge = mix(style.bg, style.accent, .7f + .28f * std::sin(time * 2.f));
                mask = 8;
            }
            screen.put(area.x + x, area.y + 3 + y, Screen::quadrant_glyph(mask),
                       edge, base);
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
    s.print(x, a.y + 6, "SLOT  /  " + number(view.cursor + 1), style.accent);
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
    const auto tint = style.dim;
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
    auto phosphor = cart.icon_colors;
    for (auto& [symbol, c] : phosphor) {
        const float value = (c.r * 3 + c.g * 5 + c.b * 2) / 2550.f;
        c = mix(label, active ? style.fg : style.dim, .15f + .85f * value);
    }
    ui::icon(s, cart.icon_rows, phosphor, x + 7, y + 5, step,
             1.f, style.accent, true);
    auto name = display_name(cart, lang);
    if (text::display_width(name) > width) name = text::truncate(name, width - 3) + "...";
    s.print(x + (width - text::display_width(name))/2, y + 12, name,
            active ? style.accent : style.dim);
}

} // namespace

void draw_showcase(Screen& screen, const ui::Rect& content, const ShelfView& view,
                   const ui::Style& style) {
    const int n = static_cast<int>(view.carts->size());
    draw_cover(screen, content, style, view.cursor, view.time, view.landscape);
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
