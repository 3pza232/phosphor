#pragma once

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

} // namespace phos::api
