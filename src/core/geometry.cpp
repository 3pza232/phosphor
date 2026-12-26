#include "core/geometry.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>

namespace phos::geometry {
namespace {

void validate(Point p) {
    if (!std::isfinite(p.x) || !std::isfinite(p.y))
        throw std::invalid_argument("expected finite coordinates");
}

void validate_box(Box b) {
    validate({b.x, b.y});
    validate({b.x + b.w, b.y + b.h});
    if (!(b.w > 0 && b.h > 0)) throw std::invalid_argument("expected positive box size");
}

} // namespace

bool overlap(Box a, Box b) {
    validate_box(a);
    validate_box(b);
    return a.x <= b.x + b.w && b.x <= a.x + a.w && a.y <= b.y + b.h && b.y <= a.y + a.h;
}

bool circles(Point a, double ra, Point b, double rb) {
    validate(a);
    validate(b);
    if (!std::isfinite(ra + rb) || ra < 0 || rb < 0)
        throw std::invalid_argument("expected finite nonnegative radii");
    return std::hypot(a.x - b.x, a.y - b.y) <= ra + rb;
}

std::optional<Hit> segment(Point start, Point delta, Box box) {
    validate(start);
    validate(delta);
    validate_box(box);
    Hit hit{0, 0, 0};
    double exit = 1;
    auto slab = [&](double x, double dx, double lo, double hi, int nx, int ny) {
        if (dx == 0) return x >= lo && x <= hi;
        const double near = ((dx > 0 ? lo : hi) - x) / dx;
        const double far = ((dx > 0 ? hi : lo) - x) / dx;
        if (near > hit.t) hit = {near, dx > 0 ? -nx : nx, dx > 0 ? -ny : ny};
        exit = std::min(exit, far);
        return hit.t <= exit;
    };
    if (!slab(start.x, delta.x, box.x, box.x + box.w, 1, 0) ||
        !slab(start.y, delta.y, box.y, box.y + box.h, 0, 1)) return std::nullopt;
    return hit;
}

Grid::Grid(const std::vector<std::string>& rows, char solid) {
    if (rows.empty() || rows.size() > 512 || rows.front().empty() || rows.front().size() > 512)
        throw std::invalid_argument("grid must be 1..512 by 1..512");
    width_ = static_cast<int>(rows.front().size());
    height_ = static_cast<int>(rows.size());
    cells_.reserve(width_ * height_);
    for (const auto& row : rows) {
        if (row.size() != rows.front().size()) throw std::invalid_argument("unequal grid rows");
        for (unsigned char c : row) {
            if (c >= 128) throw std::invalid_argument("grid expects ASCII rows");
            cells_.push_back(c == solid);
        }
    }
}

bool Grid::blocked(int x, int y) const {
    return x < 0 || y < 0 || x >= width_ || y >= height_ || cells_[y * width_ + x];
}

std::optional<Hit> Grid::cast(Point start, Point delta) const {
    validate(start);
    validate(delta);
    if (start.x < 0 || start.y < 0 || start.x >= width_ || start.y >= height_)
        throw std::invalid_argument("grid cast starts outside map");
    int x = int(start.x), y = int(start.y);
    if (blocked(x, y)) return Hit{0, 0, 0, x, y};
    const int sx = delta.x > 0 ? 1 : -1, sy = delta.y > 0 ? 1 : -1;
    constexpr double inf = std::numeric_limits<double>::infinity();
    const double dx = delta.x == 0 ? inf : std::abs(1 / delta.x);
    const double dy = delta.y == 0 ? inf : std::abs(1 / delta.y);
    double tx = delta.x == 0 ? inf : ((sx > 0 ? x + 1 : x) - start.x) / delta.x;
    double ty = delta.y == 0 ? inf : ((sy > 0 ? y + 1 : y) - start.y) / delta.y;
    // 穿角时先检查相邻两格，避免对角相接的墙漏光。边界按实心处理。
    while (std::min(tx, ty) <= 1) {
        if (tx <= ty && blocked(x + sx, y)) return Hit{tx, -sx, 0, x + sx, y};
        if (ty <= tx && blocked(x, y + sy)) return Hit{ty, 0, -sy, x, y + sy};
        if (tx == ty) {
            x += sx;
            y += sy;
            if (blocked(x, y)) return Hit{tx, -sx, 0, x, y};
            tx += dx;
            ty += dy;
        } else if (tx < ty) {
            x += sx;
            tx += dx;
        } else {
            y += sy;
            ty += dy;
        }
    }
    return std::nullopt;
}

} // namespace phos::geometry
