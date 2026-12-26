#pragma once

#include "core/raster.hpp"

namespace phos {

// 所有尺寸均为像素。机壳和开孔共享美术坐标，缩放后保持内容原始分辨率。
struct Aperture {
    int x = 0, y = 0, w = 0, h = 0;
    bool fits(const RasterImage& art) const {
        return x >= 0 && y >= 0 && w > 0 && h > 0 && w <= art.width && h <= art.height &&
               w * 2 >= art.width && h * 2 >= art.height &&
               x <= art.width - w && y <= art.height - h && w * 9 == h * 16;
    }
};

struct CabinetFrame {
    const RasterImage* art = nullptr;
    Aperture opening;

    Aperture bounds(int width, int height) const {
        if (!art) return {0, 0, width, height};
        auto scale = [](int n, int pixels, int base) { return (n * pixels + base / 2) / base; };
        return {scale(opening.x, width, opening.w), scale(opening.y, height, opening.h),
                scale(art->width, width, opening.w), scale(art->height, height, opening.h)};
    }
};

} // namespace phos
