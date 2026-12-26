#pragma once

#include "core/palette.hpp"

#include <array>
#include <utility>

namespace phos::api {

// Lua 常量和 UI 字符串必须从同一张主题语义表取色。
inline auto semantic_colors(const Palette& palette) {
    auto slot = [&](PaletteSlot key) { return palette.slots[static_cast<size_t>(key)]; };
    const Color bg = slot(PaletteSlot::black), fg = slot(PaletteSlot::white);
    return std::array<std::pair<const char*, Color>, 7>{{
        {"background", bg}, {"text", fg}, {"muted", slot(PaletteSlot::gray)},
        {"surface", mix(bg, fg, .09f)}, {"accent", slot(PaletteSlot::cyan)},
        {"warning", slot(PaletteSlot::yellow)}, {"danger", slot(PaletteSlot::red)},
    }};
}

} // namespace phos::api
