#pragma once

#include "core/color.hpp"
#include "core/defaults.hpp"

#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace phos {

class Surface;
namespace ui { class SpriteColors; }

// 单位为半格。批内最后一次写入决定该子位的颜色，未写入的子位透出原画面。
// 存储随对象分配，逐帧只遍历和复位触及的格。对象不持有屏幕或 Lua 引用。
class PixelBatch {
public:
    void plot(int u, int v, Color color);
    void sprite(int u, int v, const std::vector<std::string>& rows,
                const ui::SpriteColors& colors, int scale = 1, bool flip = false,
                const Color* tint = nullptr);
    void clear();
    int flush(Surface target);

private:
    struct Tile {
        std::array<Color, 4> colors;
        uint8_t mask = 0;
    };
    static constexpr int kCapacity = kContentW * kContentH;
    static_assert(kCapacity <= UINT16_MAX);
    std::array<Tile, kCapacity> tiles_{};
    std::array<uint16_t, kCapacity> touched_{};
    int count_ = 0;
};

} // namespace phos
