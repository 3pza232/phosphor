#include "api/host_modules.hpp"
#include "core/geometry.hpp"
#include "core/sprites.hpp"

#include <sol/sol.hpp>

#include <algorithm>
#include <cmath>
#include <memory>
#include <stdexcept>

namespace phos {
namespace {

auto hit_result(const std::optional<geometry::Hit>& hit) {
    const auto h = hit.value_or(geometry::Hit{0, 0, 0});
    return std::make_tuple(hit.has_value(), h.t, h.nx, h.ny, h.column, h.row);
}

struct Camera {
    double x, y, zoom, cx, cy;
    auto screen(double u, double v) const {
        return std::make_pair((u - x) * zoom + cx, (v - y) * zoom + cy);
    }
    auto world(double u, double v) const {
        return std::make_pair((u - cx) / zoom + x, (v - cy) / zoom + y);
    }
};

} // namespace

void register_geometry_api(sol::state& lua) {
    sol::table phos = lua["phos"];
    auto math = phos.create_named("math");
    math["ease"] = [](const std::string& curve, double t) { return ease(easing(curve), t); };
    math["clamp"] = [](double x, double lo, double hi) {
        if (!(lo <= hi)) throw std::invalid_argument("clamp expects min <= max");
        return std::clamp(x, lo, hi);
    };
    math["lerp"] = [](double a, double b, double t) { return a + (b - a) * t; };
    math["smoothstep"] = [](double lo, double hi, double value) {
        if (!(lo < hi)) throw std::invalid_argument("smoothstep expects min < max");
        const auto t = std::clamp((value - lo) / (hi - lo), 0., 1.);
        return t * t * (3 - 2 * t);
    };
    math["distance"] = [](double x, double y, double u, double v) {
        return std::hypot(x - u, y - v);
    };
    math["normalize"] = [](double x, double y) {
        const double length = std::hypot(x, y);
        return length > 0 ? std::make_pair(x / length, y / length) : std::make_pair(0., 0.);
    };
    math["rotate"] = [](double x, double y, double angle) {
        const double s = std::sin(angle), c = std::cos(angle);
        return std::make_pair(x * c - y * s, x * s + y * c);
    };
    math["project"] = [](double x, double y, double z, double focal, double cx, double cy) {
        if (!(focal > 0 && z > 0 && std::isfinite(z) && std::isfinite(focal)))
            throw std::invalid_argument("project expects positive depth and focal length");
        return std::make_tuple(cx + x * focal / z, cy + y * focal / z, z);
    };
    lua.new_usertype<Camera>("phos.Camera", sol::no_constructor,
        "x", &Camera::x, "y", &Camera::y,
        "zoom", sol::property([](const Camera& c) { return c.zoom; }, [](Camera& c, double z) {
            if (!std::isfinite(z) || z <= 0) throw std::invalid_argument("zoom must be positive");
            c.zoom = z;
        }),
        "screen", &Camera::screen, "world", &Camera::world);
    sol::table gfx = phos["gfx"];
    gfx["camera"] = [](double w, double h) {
        if (!(w > 0 && h > 0)) throw std::invalid_argument("expected positive viewport");
        return Camera{0, 0, 1, w * .5, h * .5};
    };

    gfx["frame"] = [](double time, double fps, int count, sol::optional<bool> loop) {
        const double frame = std::floor(time * fps);
        if (!(fps > 0 && time >= 0 && count > 0 && std::isfinite(frame)))
            throw std::invalid_argument("frame expects nonnegative time and positive fps/count");
        const bool repeat = loop.value_or(true);
        const int index = static_cast<int>(repeat ? std::fmod(frame, count)
                                                  : std::min(frame, count - 1.));
        return std::make_pair(index + 1, !repeat && frame >= count);
    };

    auto collision = phos.create_named("collision");
    collision["boxes"] = [](double x, double y, double w, double h,
                            double u, double v, double a, double b) {
        return geometry::overlap({x,y,w,h}, {u,v,a,b});
    };
    collision["circles"] = [](double x, double y, double r, double u, double v, double s) {
        return geometry::circles({x,y}, r, {u,v}, s);
    };
    collision["segment_box"] = [](double x, double y, double dx, double dy,
                                  double left, double top, double width, double height) {
        const auto hit = geometry::segment({x,y}, {dx,dy}, {left,top,width,height});
        return std::make_tuple(hit.has_value(), hit ? hit->t : 0, hit ? hit->nx : 0, hit ? hit->ny : 0);
    };
    using geometry::Grid;
    lua.new_usertype<Grid>("phos.Grid", sol::no_constructor,
        "blocked", &Grid::blocked,
        "cast", [](const Grid& grid, double x, double y, double dx, double dy) {
            return hit_result(grid.cast({x,y}, {dx,dy}));
        });
    collision["grid"] = [](sol::table rows, sol::optional<std::string> marker) {
        const auto solid = marker.value_or("#");
        if (solid.size() != 1 || static_cast<unsigned char>(solid[0]) >= 128)
            throw std::invalid_argument("grid expects one ASCII wall marker");
        const size_t count = rows.size();
        if (count > 512) throw std::invalid_argument("grid too tall");
        std::vector<std::string> lines;
        for (size_t i = 1; i <= count; ++i) {
            lines.push_back(rows.get<std::string>(i));
            if (lines.back().size() > 512) throw std::invalid_argument("grid too wide");
        }
        return std::make_shared<Grid>(lines, solid[0]);
    };
}

} // namespace phos
