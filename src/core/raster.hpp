#pragma once

#include "core/color.hpp"

#include <vector>

namespace phos {

namespace geometry { class Grid; }

// 直通 RGBA8，行序自上而下。窗口可直接上传，截图走同一份像素。
struct Pixel {
    uint8_t r = 0, g = 0, b = 0, a = 0;
    static Pixel from(Color c, uint8_t alpha = 255) { return {c.r, c.g, c.b, alpha}; }
    void over(Pixel source);
};
static_assert(sizeof(Pixel) == 4);

struct RasterImage {
    int width = 0, height = 0;
    std::vector<Pixel> data;
    const Pixel& at(int x, int y) const { return data[y * width + x]; }
};

struct SpritePose {
    double scale = 1;
    bool flip = false;
    uint8_t opacity = 255;
    double anchor_x = 0, anchor_y = 0;
    double angle = 0, sx = 1, sy = 1;
    bool flip_y = false;
    Color multiply{};
    bool tinted = false;
    Color tint{};
    int previous_x = 0, previous_y = 0;
    uint8_t previous_weight = 0;  // 同一图集的上一帧，按预乘 alpha 混合
};

struct Vertex {
    double x, y, depth;
    double u = 0, v = 0;
};

struct Fog {
    Color color{};
    double start = 0, rate = 0;
};

// 离屏画布跨帧保留。深度缓冲只在第一次绘制三角形时分配，不参与图层快照。
class Raster {
public:
    static constexpr int kMaxWidth = 960;
    static constexpr int kMaxHeight = 540;
    Raster(int width, int height);
    /// 自顶向下的紧密 RGBA8。与逐像素绘到透明底相同，全透明像素的 RGB 归零。
    Raster(int width, int height, const uint8_t* rgba, size_t bytes);
    int width() const { return image_.width; }
    int height() const { return image_.height; }
    size_t depth_bytes() const { return depth_.capacity() * sizeof(double); }
    const RasterImage& image() const { return image_; }
    void clear(Pixel color = {});
    void plot(int x, int y, Pixel color, bool additive = false);
    void rect(int x, int y, int w, int h, Pixel color);
    void line(int x0, int y0, int x1, int y1, Pixel color, bool additive = false);
    void disc(int x, int y, int radius, Pixel color, bool falloff = false, bool additive = false);
    void light(const geometry::Grid& walls, int tile, int x, int y, int radius, Pixel color);
    void triangle(Vertex a, Vertex b, Vertex c, Color color,
                  const Raster* texture = nullptr, Fog fog = {});
    double depth(int x, int y) const;
    void sprite(const Raster& source, double x, double y, SpritePose pose,
                int sx, int sy, int w, int h);
    void blit(const Raster& source, int x, int y, int scale, bool flip, uint8_t opacity,
              int sx, int sy, int w, int h);

private:
    RasterImage image_;
    std::vector<double> depth_;
};

} // namespace phos
