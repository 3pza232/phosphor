#pragma once

#include "core/raster.hpp"
#include <memory>
#include <string>
#include <cstdint>

namespace phos {

/// 一个字形位图（8 位 alpha），坐标已按主字体基线对齐：
/// 绘制时应贴到 (笔位置 + xoff, 基线 + yoff)。
struct GlyphBitmap {
    int width = 0;
    int height = 0;
    int xoff = 0;     // 位图左上角相对笔位置的水平偏移
    int yoff = 0;     // 位图左上角相对基线的垂直偏移（负数在基线之上）
    int advance = 0;  // 该字形的推进宽度；全角字形据此在两格槽里居中
    std::vector<uint8_t> pixels;  // width * height
};

class GlyphProvider {
public:
    virtual ~GlyphProvider() = default;
    virtual const GlyphBitmap& glyph(char32_t cp, int size) = 0;
    virtual float ascent(float size) const = 0;
};

struct TextStyle {
    int size = 16, line_height = 0;
    enum class Align { left, center, right } align = Align::left;
    enum class Vertical { top, middle, bottom, baseline } valign = Vertical::top;
    Pixel ink{255,255,255,255}, stroke{}, shadow{};
    int outline = 0, dx = 0, dy = 0;
};

struct TextBounds { int x = 0, y = 0, w = 0, h = 0; };
struct TextMetrics {
    int width = 0, height = 0, ascent = 0, descent = 0;
    int line_height = 0, lines = 0, baseline = 0;
    TextBounds ink_bounds, bounds;
};

// dst 为空时仅度量。边框坐标相对于传入的对齐点。
TextMetrics pixel_text(GlyphProvider& font, const std::string& text, const TextStyle& style,
                       Raster* dst = nullptr, int x = 0, int y = 0);

} // namespace phos
