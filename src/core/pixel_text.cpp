#include "core/pixel_text.hpp"

#include "core/text.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace phos {
namespace {

void include(TextBounds& b, TextBounds r) {
    if (!r.w || !r.h) return;
    if (!b.w) { b = r; return; }
    const int right = std::max(b.x + b.w, r.x + r.w);
    const int bottom = std::max(b.y + b.h, r.y + r.h);
    b.x = std::min(b.x, r.x);
    b.y = std::min(b.y, r.y);
    b.w = right - b.x;
    b.h = bottom - b.y;
}

struct Letter { char32_t cp; int x, line; };

} // namespace

TextMetrics pixel_text(GlyphProvider& font, const std::string& text, const TextStyle& s,
                       Raster* dst, int x, int y) {
    if (text.size() > 4096 || s.size < 1 || s.size > 128 ||
        s.line_height < 0 || s.line_height > 256 || s.outline < 0 || s.outline > 4 ||
        s.dx < -64 || s.dx > 64 || s.dy < -64 || s.dy > 64)
        throw std::invalid_argument("pixel text exceeds length, size or style limits");
    TextMetrics m;
    m.ascent = int(std::round(font.ascent(float(s.size))));
    m.descent = s.size - m.ascent;
    m.line_height = s.line_height ? s.line_height : s.size;
    std::vector<int> widths(1);
    std::vector<Letter> letters;
    for (char32_t cp : text::decode(text)) {
        if (cp == U'\n') { widths.push_back(0); continue; }
        if (!text::char_width(cp)) continue;
        const auto* glyph = &font.glyph(cp, s.size);
        if (!glyph->width && !glyph->advance && cp != U' ') {
            cp = U'?';
            glyph = &font.glyph(cp, s.size);
        }
        letters.push_back({cp, widths.back(), int(widths.size()) - 1});
        widths.back() += std::max(1, glyph->advance);
        m.width = std::max(m.width, widths.back());
    }
    m.lines = int(widths.size());
    m.height = s.size + (m.lines - 1) * m.line_height;
    m.baseline = m.ascent;
    if (s.valign == TextStyle::Vertical::middle) m.baseline -= m.height / 2;
    if (s.valign == TextStyle::Vertical::bottom) m.baseline -= m.height;
    if (s.valign == TextStyle::Vertical::baseline) m.baseline = 0;
    for (auto& letter : letters) {
        const auto& g = font.glyph(letter.cp, s.size);
        int w = widths[letter.line];
        if (s.align == TextStyle::Align::center) letter.x -= w / 2;
        if (s.align == TextStyle::Align::right) letter.x -= w;
        letter.x += g.xoff;
        include(m.ink_bounds, {letter.x, m.baseline + letter.line*m.line_height + g.yoff,
                               g.width, g.height});
    }
    const auto ink = m.ink_bounds;
    if (!ink.w) return m;
    const int r = s.stroke.a ? s.outline : 0;
    m.bounds = {ink.x - r, ink.y - r, ink.w + 2*r, ink.h + 2*r};
    if (s.shadow.a) include(m.bounds, {ink.x + s.dx, ink.y + s.dy, ink.w, ink.h});
    if (!dst || int64_t(x) + m.bounds.x >= dst->width() ||
        int64_t(y) + m.bounds.y >= dst->height() ||
        int64_t(x) + m.bounds.x + m.bounds.w <= 0 ||
        int64_t(y) + m.bounds.y + m.bounds.h <= 0) return m;

    // 只分配画布可见区及描边/阴影可能移入的部分。重叠字形先合成覆盖率，再着色。
    const int pad = std::max({r, std::abs(s.dx), std::abs(s.dy)});
    const int left = std::max(-pad, x + ink.x), top = std::max(-pad, y + ink.y);
    const int right = std::min(dst->width() + pad, x + ink.x + ink.w);
    const int bottom = std::min(dst->height() + pad, y + ink.y + ink.h);
    if (left >= right || top >= bottom) return m;
    const int stride = right - left;
    std::vector<uint8_t> mask(size_t(stride) * (bottom - top));
    for (const auto& letter : letters) {
        const auto& g = font.glyph(letter.cp, s.size);
        const int ox = x + letter.x, oy = y + m.baseline + letter.line*m.line_height + g.yoff;
        for (int j = std::max(top, oy); j < std::min(bottom, oy + g.height); ++j)
            for (int i = std::max(left, ox); i < std::min(right, ox + g.width); ++i) {
                auto& v = mask[(j-top)*stride + i-left];
                v = std::max(v, g.pixels[(j-oy)*g.width + i-ox]);
            }
    }
    auto paint = [&](Pixel color, int dx, int dy, int radius) {
        if (!color.a) return;
        for (int j = top-radius; j < bottom+radius; ++j) {
            for (int i = left-radius; i < right+radius; ++i) {
                int coverage = 0;
                for (int v = std::max(j-radius, top); v <= std::min(j+radius, bottom-1); ++v)
                    for (int u = std::max(i-radius, left); u <= std::min(i+radius, right-1); ++u)
                        coverage = std::max(coverage, int(mask[(v-top)*stride + u-left]));
                if (!coverage) continue;
                auto p = color;
                p.a = uint8_t((coverage * color.a + 127) / 255);
                dst->plot(i + dx, j + dy, p);
            }
        }
    };
    paint(s.shadow, s.dx, s.dy, 0);
    if (r) paint(s.stroke, 0, 0, r);
    paint(s.ink, 0, 0, 0);
    return m;
}

} // namespace phos
