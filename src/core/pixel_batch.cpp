#include "core/pixel_batch.hpp"

#include "core/surface.hpp"
#include "core/text.hpp"
#include "core/ui.hpp"

#include <algorithm>

namespace phos {

void PixelBatch::plot(int u, int v, Color color) {
    if (u < 0 || u >= 2 * kContentW || v < 0 || v >= 2 * kContentH) return;
    const auto at = Screen::cell_of(u, v);
    const int index = at.y * kContentW + at.x;
    Tile& tile = tiles_[index];
    if (!tile.mask) touched_[count_++] = static_cast<uint16_t>(index);
    tile.mask |= at.bit;
    tile.colors[(v & 1) * 2 + (u & 1)] = color;
}

void PixelBatch::sprite(int u, int v, const std::vector<std::string>& rows,
                        const ui::SpriteColors& colors, int scale, bool flip, const Color* tint) {
    scale = std::clamp(scale, 1, 8);
    int64_t y = v;
    for (const auto& row : rows) {
        if (y >= 2 * kContentH) break;
        if (y + scale > 0) {
            const auto chars = text::decode(row);
            int64_t x = u;
            for (size_t i = 0; i < chars.size() && x < 2 * kContentW; ++i, x += scale) {
                if (x + scale <= 0) continue;
                const Color* color = colors.find(chars[flip ? chars.size() - 1 - i : i]);
                if (!color) continue;
                for (int dy = 0; dy < scale; ++dy)
                    for (int dx = 0; dx < scale; ++dx)
                        plot(static_cast<int>(x) + dx, static_cast<int>(y) + dy, tint ? *tint : *color);
            }
        }
        y += scale;
    }
}

void PixelBatch::clear() {
    while (count_) tiles_[touched_[--count_]].mask = 0;
}

int PixelBatch::flush(Surface target) {
    int rejected = 0;
    for (int n = 0; n < count_; ++n) {
        const int index = touched_[n];
        const Tile& tile = tiles_[index];
        const int x = index % kContentW, y = index / kContentW;
        const uint8_t coverage = tile.mask;
        Color colors[4];
        uint8_t masks[4]{};
        int groups = 0;
        for (int i = 0; i < 4; ++i) {
            if (!(coverage & (1 << i))) continue;
            const Color c = tile.colors[i];
            int group = 0;
            while (group < groups && (c.r != colors[group].r || c.g != colors[group].g ||
                                      c.b != colors[group].b)) ++group;
            if (group == groups) colors[groups++] = c;
            masks[group] |= 1 << i;
        }

        int first = 0;
        const Cell& cell = target.at(x, y);
        if (cell.cols != 1 || cell.scale != 1) {
            rejected += groups;
            continue;
        }
        // 满格完全遮住原字形。笔数不足时，借底色表达第一组，给其他颜色留足字形槽。
        static_assert(Screen::kMaxInks >= 3, "four quadrants need three inks plus background");
        if (groups > Screen::kMaxInks) {
            target.put(x, y, U' ', colors[0], colors[0]);
            first = 1;
        } else if (coverage == 0x0f && cell.ch != U' ') {
            target.put(x, y, U' ', colors[0], kKeepBg);
        }
        for (int i = first; i < groups; ++i)
            if (!target.blend(x, y, Screen::quadrant_glyph(masks[i]), colors[i])) ++rejected;
    }
    clear();
    return rejected;
}

} // namespace phos
