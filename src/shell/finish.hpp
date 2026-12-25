#pragma once

#include "core/color.hpp"

#include <algorithm>

namespace phos::finish {

inline Color mix(Color a, Color b, float t) {
    t = std::clamp(t, 0.f, 1.f);
    return rgb_clamped(a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t,
                       a.b + (b.b - a.b) * t);
}

} // namespace phos::finish
