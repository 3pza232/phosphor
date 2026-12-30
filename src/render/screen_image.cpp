#include "render/screen_image.hpp"

#include "render/font.hpp"

#define STB_IMAGE_IMPLEMENTATION
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image.h>
#include <stb_image_write.h>

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <limits>

namespace phos {

namespace {

float smoothstep(float edge0, float edge1, float x) {
    const float t = std::clamp((x - edge0) / (edge1 - edge0), 0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}

/// RGBA 画布视图
struct Canvas {
    unsigned char* data = nullptr;
    int width = 0;
    int height = 0;

    size_t stride = 0;

    unsigned char* at(int x, int y) {
        return data + size_t(y) * stride + size_t(x) * 4;
    }
};

/// 单元格底：整格填充背景色（与窗口渲染的每格背景四边形一致）
void fill_cell(Canvas& canvas, int x0, int y0, int cell_w, int cell_h, const Color& bg) {
    const int left = std::max(0, x0), right = std::min(canvas.width, x0 + cell_w);
    if (left >= right) return;
    for (int y = std::max(0, y0); y < std::min(canvas.height, y0 + cell_h); ++y) {
        auto* p = canvas.at(left, y);
        for (int x = left; x < right; ++x, p += 4) {
            p[0] = bg.r;
            p[1] = bg.g;
            p[2] = bg.b;
            p[3] = 255;
        }
    }
}

// 按目标像素中心取最近邻，匹配 GL_NEAREST。横向映射在各行复用，分块限制栈开销。
void composite(Canvas& canvas, const RasterImage& src, int x0, int y0, int w, int h) {
    const int left = std::max(0, -x0), right = std::min(w, canvas.width - x0);
    const int top = std::max(0, -y0), bottom = std::min(h, canvas.height - y0);
    if (left >= right || top >= bottom) return;
    constexpr int block = 1024;
    int columns[block];
    for (int start = left; start < right; start += block) {
        const int count = std::min(block, right - start);
        for (int i = 0; i < count; ++i)
            columns[i] = int((2LL * (start + i) + 1) * src.width / (2LL * w));
        for (int j = top; j < bottom; ++j) {
            const int sy = int((2LL * j + 1) * src.height / (2LL * h));
            const auto* row = src.data.data() + size_t(sy) * src.width;
            auto* dst = canvas.at(x0 + start, y0 + j);
            for (int i = 0; i < count; ++i, dst += 4) {
                Pixel p = row[columns[i]];
                if (!p.a) continue;
                if (p.a != 255) {
                    Pixel result{dst[0], dst[1], dst[2], 255};
                    result.over(p);
                    p = result;
                }
                dst[0] = p.r;
                dst[1] = p.g;
                dst[2] = p.b;
            }
        }
    }
}

/// 字形合成：core 为字形覆盖率，halo 取四邻域均值（对应窗口渲染的辉光抽样）
void blend_glyph(Canvas& canvas, const std::vector<unsigned char>& glyph, int gw, int gh,
                 int origin_x, int origin_y, const Color& fg, float glow) {
    auto sample = [&](int x, int y) -> float {
        if (x < 0 || x >= gw || y < 0 || y >= gh) return 0.0f;
        return glyph[static_cast<size_t>(y) * static_cast<size_t>(gw) + x] / 255.0f;
    };

    for (int gy = 0; gy < gh; ++gy) {
        const int y = origin_y + gy;
        if (y < 0 || y >= canvas.height) continue;
        for (int gx = 0; gx < gw; ++gx) {
            const int x = origin_x + gx;
            if (x < 0 || x >= canvas.width) continue;

            float alpha = sample(gx, gy);
            if (glow > 0) {
                const float halo = (sample(gx - 1, gy) + sample(gx + 1, gy) +
                                    sample(gx, gy - 1) + sample(gx, gy + 1)) * 0.25f;
                alpha = std::max(alpha, halo * glow);
            }
            if (alpha <= 0.0f) continue;

            unsigned char* p = canvas.at(x, y);
            for (int channel = 0; channel < 3; ++channel) {
                const float bg = p[channel] / 255.0f;
                const float fgv = channel == 0 ? fg.r : (channel == 1 ? fg.g : fg.b);
                const float mixed = bg + (fgv / 255.0f - bg) * alpha;
                p[channel] =
                    static_cast<unsigned char>(std::clamp(mixed, 0.0f, 1.0f) * 255.0f + 0.5f);
            }
        }
    }
}

/// 后处理：与窗口着色器同一套公式
/// （细扫描线 + 孔径格栅 + 亮度补偿 + 色调；坐标自下而上以对齐 GL 的 gl_FragCoord）
void post_process(Canvas& canvas, const CrtParams& crt) {
    // 纯 RGBA 输出无需再逐像素做恒等变换。
    if (crt.scanline == 0 && crt.mask == 0 && crt.tint.r == 255 &&
        crt.tint.g == 255 && crt.tint.b == 255) return;
    const float tint[3] = {crt.tint.r / 255.0f, crt.tint.g / 255.0f, crt.tint.b / 255.0f};
    const float loss = crt.scanline * kScanlineLossPerUnit + crt.mask * kMaskLossPerUnit;
    const float comp = crt.compensate ? 1.0f + loss : 1.0f;

    for (int y = 0; y < canvas.height; ++y) {
        // 与 GL 对齐：gl_FragCoord 是像素**中心**（底行 y≈0.5、顶行 ≈H-0.5）。少了这半个
        // 像素，当周期取整数（kScanlinePeriodPx=3）时 phase 只会落在 {0,1/3,2/3}，永远够
        // 不到暗线区间（0.68..），扫描线在 CPU 这条路上会彻底失效
        const float fy = static_cast<float>(canvas.height) - 0.5f - static_cast<float>(y);
        const float phase = crt_scanline_phase(fy);
        const float scan =
            1.0f - crt.scanline * smoothstep(kScanlineDarkStart, kScanlineDarkEnd, phase);

        for (int x = 0; x < canvas.width; ++x) {
            const int sub = x % static_cast<int>(kMaskPeriodPx);  // 孔径格栅：RGB 子像素各自全亮，其余通道压暗
            unsigned char* p = canvas.at(x, y);
            for (int channel = 0; channel < 3; ++channel) {
                const float mask = (sub == channel) ? 1.0f : (1.0f - crt.mask);
                const float value = (p[channel] / 255.0f) * scan * mask * comp * tint[channel];
                p[channel] =
                    static_cast<unsigned char>(std::clamp(value, 0.0f, 1.0f) * 255.0f + 0.5f);
            }
        }
    }
}

} // namespace

std::optional<ScreenImage> render_screen_image(const Screen& screen,
                                               const std::vector<std::string>& font_files,
                                               const ScreenImageOptions& options,
                                               std::string& error,
                                               const LayeredScreen* layers,
                                               int origin_x, int origin_y,
                                               const Screen* overlay) {
    ScreenImage image;
    if (!render_screen_into(image, screen, font_files, options, error, layers, origin_x, origin_y, overlay))
        return std::nullopt;
    return image;
}

bool render_screen_into(ScreenImage& image, const Screen& screen,
                        const std::vector<std::string>& font_files, const ScreenImageOptions& options,
                        std::string& error, const LayeredScreen* layers,
                        int origin_x, int origin_y, const Screen* overlay) {
    FontChain local;
    auto& fonts = options.font ? *options.font : local;
    std::string load_error;
    if (!options.font) {
        // 与窗口渲染同一套回退语义：坏的字体跳过，其余继续
        for (const std::string& path : font_files)
            if (!fonts.add(path, load_error)) load_error.clear();
    }
    const auto w = int64_t(screen.width()) * std::max(1, options.cell_w);
    const auto h = int64_t(screen.height()) * std::max(1, options.cell_h);
    if (w <= 0 || h <= 0 || w > std::numeric_limits<int>::max() ||
        h > std::numeric_limits<int>::max() || size_t(w) > image.rgba.max_size() / 4 / size_t(h)) {
        error = "invalid screen dimensions";
        return false;
    }
    image.width = int(w);
    image.height = int(h);
    image.rgba.resize(size_t(w) * size_t(h) * 4);
    const RgbaBuffer target{image.rgba.data(), image.rgba.size(), size_t(w) * 4};
    if (!render_screen_pixels(target, screen, fonts, options, error, layers, origin_x, origin_y, overlay))
        return false;
    if (const auto* art = options.cabinet.art) {
        const auto frame = options.cabinet.bounds(image.width, image.height);
        ScreenImage output{frame.w, frame.h, {}};
        output.rgba.resize(size_t(frame.w) * frame.h * 4);
        for (int y = 0; y < frame.h; ++y) {
            const int sy = (2 * y + 1) * art->height / (2 * frame.h);
            auto* row = output.rgba.data() + y * frame.w * 4;
            for (int x = 0; x < frame.w; ++x) {
                if (y >= frame.y && y < frame.y + image.height && x == frame.x) {
                    std::copy_n(image.rgba.data() + (y - frame.y) * image.width * 4,
                                image.width * 4, row + x * 4);
                    x += image.width - 1;
                    continue;
                }
                const auto p = art->at((2 * x + 1) * art->width / (2 * frame.w), sy);
                row[4*x] = p.r; row[4*x+1] = p.g; row[4*x+2] = p.b; row[4*x+3] = 255;
            }
        }
        image = std::move(output);
    }
    return true;
}

bool render_screen_pixels(RgbaBuffer target, const Screen& screen, FontChain& fonts,
                          const ScreenImageOptions& options, std::string& error,
                          const LayeredScreen* layers, int origin_x, int origin_y, const Screen* overlay) {
    if (fonts.empty()) {
        error = "no usable font file";
        return false;
    }
    const int cell_w = std::max(1, options.cell_w);
    const int cell_h = std::max(1, options.cell_h);
    const auto width = int64_t(screen.width()) * cell_w;
    const auto height = int64_t(screen.height()) * cell_h;
    // 最后一行只需容纳实际像素。先做除法再比较，避免极大行距乘以行数时回绕。
    if (!target.data || width <= 0 || height <= 0 || width > std::numeric_limits<int>::max() ||
        height > std::numeric_limits<int>::max() || uint64_t(width) * 4 > target.stride ||
        target.bytes < size_t(width) * 4 ||
        size_t(height - 1) > (target.bytes - size_t(width) * 4) / target.stride) {
        error = "invalid RGBA buffer";
        return false;
    }
    Canvas canvas{target.data, int(width), int(height), target.stride};
    for (int y = 0; y < canvas.height; ++y)
        std::fill_n(canvas.at(0, y), size_t(width) * 4, 0);

    // 一格的字形：先按**追加顺序**画笔迹，最后画 ch —— ch 是最前面那一笔。
    // 顺序必须与 GL 那条路（Renderer::emit_glyphs）一致：两条路画的是同一张图，
    // 截图与无头回归才有意义
    const auto draw_pens = [&](const Screen& grid, int cx, int cy, int x0, int y0, const Cell& cell) {
        const auto& inks = grid.inks(cx, cy);
        if (inks.empty() && (cell.ch == U' ' || !cell.scale)) return;
        const int sc = cell.cols && cell.scale ? cell.scale : 1;
        // 字形按 cell_h 光栅化；基线取主字体的 ascent（全角字形已按主字体基线对齐）。
        // 缩放块的头格把两者都放大到 sc 倍
        const float px = static_cast<float>(cell_h * sc);
        const float base = fonts.ascent(px);
        const auto one = [&](char32_t ch, const Color& fg) {
            if (ch == U' ') return;
            const auto& first = fonts.glyph(ch, int(px));
            const auto& bitmap = first.width > 0 && first.height > 0
                ? first : fonts.glyph(U'?', int(px));
            if (!bitmap.width || !bitmap.height) return;
            // 全角字形把"字身框"在两格槽里居中：字体的推进宽度只有一格（16px），
            // 不居中的话汉字会挤在左边、右边空出一格。半角直接用字体的推进位置
            int glyph_x = x0 + bitmap.xoff;
            if (cell.cols == 2) glyph_x += (cell_w * 2 * sc - bitmap.advance) / 2;
            blend_glyph(canvas, bitmap.pixels, bitmap.width, bitmap.height, glyph_x,
                        y0 + static_cast<int>(base) + bitmap.yoff, fg, options.crt.glow);
        };
        for (const Screen::Ink& ink : inks) one(ink.ch, ink.fg);
        // 被缩放块覆盖的格自身没有字形（大字已由头格画完）——即使 blend 往它上面写过一笔，
        // 这里也只画笔迹，不画它的字形（与 GL 那条路一致）
        if (cell.scale != 0) one(cell.ch, cell.fg);
    };

    // 底图、文字层和主机覆盖共用同一套宽字与缩放规则。续格不铺底，但仍可有笔迹。
    const auto draw_grid = [&](const Screen& grid, int ox, int oy, bool opaque) {
        for (int cy = 0; cy < grid.height(); ++cy) {
            for (int cx = 0; cx < grid.width(); ++cx) {
                const auto& cell = grid.at(cx, cy);
                const int x = (ox + cx) * cell_w, y = (oy + cy) * cell_h;
                const bool head = cell.cols && cell.scale;
                if (head && (opaque || cell.alpha))
                    fill_cell(canvas, x, y, cell_w * cell.cols * cell.scale, cell_h * cell.scale, cell.bg);
                draw_pens(grid, cx, cy, x, y, cell);
            }
        }
    };
    draw_grid(screen, 0, 0, true);
    if (layers) {
        for (const Layer* layer : layers->draw_order()) {
            if (!layer->visible) continue;
            const Screen& grid = layer->cells;
            if (layer->has_pixels)
                composite(canvas, layer->pixels, origin_x * cell_w, origin_y * cell_h,
                          grid.width() * cell_w, grid.height() * cell_h);
            draw_grid(grid, origin_x, origin_y, false);
        }
    }
    if (overlay) draw_grid(*overlay, origin_x, origin_y, false);
    post_process(canvas, options.crt);
    return true;
}

bool write_png(const ScreenImage& image, const std::string& path, std::string& error) {
    if (image.width <= 0 || image.height <= 0 ||
        image.rgba.size() < static_cast<size_t>(image.width) * image.height * 4) {
        error = "image is empty";
        return false;
    }

    const std::filesystem::path output(path);
    if (auto parent = output.parent_path(); !parent.empty()) {
        std::error_code ec;
        std::filesystem::create_directories(parent, ec);
        if (ec) {
            error = "cannot create directory: " + parent.string();
            return false;
        }
    }

    if (!stbi_write_png(path.c_str(), image.width, image.height, 4, image.rgba.data(),
                        image.width * 4)) {
        error = "cannot write PNG: " + path;
        return false;
    }
    return true;
}

} // namespace phos