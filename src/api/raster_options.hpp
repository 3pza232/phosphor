#pragma once

#include "api/raster_store.hpp"
#include <sol/sol.hpp>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <stdexcept>

namespace phos::api {

inline uint8_t alpha(sol::optional<double> value) {
    const double a = value.value_or(1);
    if (!std::isfinite(a)) throw std::invalid_argument("opacity must be finite");
    return static_cast<uint8_t>(std::clamp(a, 0., 1.) * 255 + .5);
}

inline std::shared_ptr<const Raster> source(const sol::object& o) {
    std::shared_ptr<const Raster> result;
    if (o.is<Canvas>()) result = o.as<const Canvas&>().data;
    else if (o.is<Image>()) result = o.as<const Image&>().data;
    if (!result) throw std::invalid_argument("expected a live canvas or image");
    return result;
}

inline SpritePose pose(sol::optional<sol::table> options, int w, int h) {
    SpritePose p;
    if (!options) return p;
    auto& t = *options;
    p.scale = t.get_or("scale", 1.);
    p.sx = t.get_or("sx", 1.);
    p.sy = t.get_or("sy", 1.);
    p.flip = t.get_or("flip", false);
    p.flip_y = t.get_or("flip_y", false);
    p.angle = t.get_or("angle", 0.);
    p.opacity = alpha(t.get_or("opacity", 1.));
    auto pivot = [&](const char* key, const char* legacy, int limit) {
        if (t[legacy].valid()) {
            const double n = t.get<double>(legacy);
            if (t[key].valid() || !(n >= 0 && n <= limit && n == std::floor(n)))
                throw std::invalid_argument("invalid or conflicting anchor");
            return n;
        }
        return t.get_or(key, 0.);
    };
    p.anchor_x = pivot("pivot_x", "anchor_x", w);
    p.anchor_y = pivot("pivot_y", "anchor_y", h);
    if (t["multiply"].valid()) p.multiply = t.get<Color>("multiply");
    if (t["tint"].valid()) {
        p.tinted = true;
        p.tint = t.get<Color>("tint");
    }
    return p;
}

} // namespace phos::api
