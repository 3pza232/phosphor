#include "core/physics.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <tuple>
#include <stdexcept>

namespace phos::physics {
namespace {
struct Axis { double x, y; };
struct Box {
    Axis u, v;
    explicit Box(double angle) : u{std::cos(angle), std::sin(angle)}, v{-u.y, u.x} {}
    double radius(const Body& b, Axis n) const {
        return .5 * (b.w * std::abs(n.x*u.x + n.y*u.y) + b.h * std::abs(n.x*v.x + n.y*v.y));
    }
};

struct Hit {
    int i = -1, j = -1;
    Axis n{};
    double t = 0, depth = 0;
};

// 将两盒投影到四条轴上，只有所有轴的重叠时间有交集才会相撞。
bool sweep(const Body& a, const Box& p, const Body& b, const Box& q, double limit, Hit& hit) {
    double enter = -std::numeric_limits<double>::infinity(), leave = limit;
    double depth = std::numeric_limits<double>::infinity();
    Axis impact{}, overlap{};
    for (Axis n : {p.u, p.v, q.u, q.v}) {
        const double d = (b.x-a.x)*n.x + (b.y-a.y)*n.y;
        const double v = (b.vx-a.vx)*n.x + (b.vy-a.vy)*n.y;
        const double r = p.radius(a,n) + q.radius(b,n);
        if (r - std::abs(d) < depth) {
            depth = r - std::abs(d);
            overlap = d < 0 ? Axis{-n.x,-n.y} : n;
        }
        if (std::abs(v) < 1e-10) {
            if (std::abs(d) >= r) return false;
            continue;
        }
        double start = (-r-d)/v, end = (r-d)/v;
        if (start > end) std::swap(start, end);
        if (start > enter) {
            enter = start;
            impact = v > 0 ? Axis{-n.x,-n.y} : n;
        }
        leave = std::min(leave, end);
        if (leave < enter || leave < 0) return false;
    }
    if (enter < 0 && depth <= 1e-8 &&
        (b.vx-a.vx)*overlap.x + (b.vy-a.vy)*overlap.y >= -1e-10) return false;
    hit.n = enter < 0 ? overlap : impact;
    hit.depth = std::max(0., depth);
    hit.t = std::max(0., enter);
    return true;
}

// 每个盒只占一条记录，长墙和高速运动也不需要展开所有经过的格子。
struct Span {
    double left, right, top, bottom;
    int index;
};

Hit first_hit(const std::vector<Body>& bodies, const std::vector<Box>& boxes,
              std::vector<Span>& spans, double dt, double cell) {
    Hit best;
    best.t = dt;
    auto test = [&](int i, int j) {
        if (i > j) std::swap(i,j);
        if (!bodies[i].mass && !bodies[j].mass) return;
        Hit h;
        if (sweep(bodies[i], boxes[i], bodies[j], boxes[j], best.t, h) &&
            (best.i < 0 || h.t < best.t || (h.t == best.t && std::tie(i,j) < std::tie(best.i,best.j)))) {
            best = h;
            best.i = i;
            best.j = j;
        }
    };

    // 对扫过的网格区间做单轴扫描。每次反弹会改变余下路径，重算区间但复用缓冲。
    // 保留闭区间边界，恰在步末接触的盒子仍进入精确检测。
    spans.clear();
    for (int i = 0; i < int(bodies.size()); ++i) {
        const auto& b = bodies[i];
        const double rx = boxes[i].radius(b, {1,0}), ry = boxes[i].radius(b, {0,1});
        const double x = b.x + b.vx * dt, y = b.y + b.vy * dt;
        spans.push_back({std::floor((std::min(x, b.x) - rx) / cell),
                         std::floor((std::max(x, b.x) + rx) / cell),
                         std::floor((std::min(y, b.y) - ry) / cell),
                         std::floor((std::max(y, b.y) + ry) / cell), i});
    }
    std::sort(spans.begin(), spans.end(), [](const Span& a, const Span& b) {
        return a.left < b.left;
    });
    // 每对至多访问一次。命中同一时刻时由 test 按原始索引决胜，与排序稳定性无关。
    for (size_t i = 0; i < spans.size(); ++i) {
        const auto& a = spans[i];
        for (size_t j = i + 1; j < spans.size(); ++j) {
            const auto& b = spans[j];
            if (b.left > a.right) break;
            if (b.top <= a.bottom && a.top <= b.bottom) test(a.index, b.index);
        }
    }
    return best;
}
} // namespace

World::World(double gravity, double cell) : gravity_(gravity), cell_(cell) {
    if (!(std::abs(gravity) <= 1e6 && cell >= 1 && cell <= 1e6))
        throw std::invalid_argument("invalid gravity or cell size");
}

int World::add(Body b) {
    if (bodies_.size() >= 256 || next_ == std::numeric_limits<int>::max() ||
        !(std::abs(b.x) <= 1e8 && std::abs(b.y) <= 1e8 && b.w >= .001 && b.w <= 1e6 &&
          b.h >= .001 && b.h <= 1e6 && std::isfinite(b.angle) && std::abs(b.vx) <= 1e6 &&
          std::abs(b.vy) <= 1e6 && (b.mass == 0 || (b.mass >= .001 && b.mass <= 1e6)) &&
          b.bounce >= 0 && b.bounce <= 1)) throw std::invalid_argument("invalid box or world full");
    if (!b.mass) b.vx = b.vy = 0;
    b.id = next_++;
    bodies_.push_back(b);
    return b.id;
}

Body& World::find(int id) {
    for (auto& b : bodies_) if (b.id == id) return b;
    throw std::invalid_argument("unknown body");
}

Body World::body(int id) const {
    for (const auto& b : bodies_) if (b.id == id) return b;
    throw std::invalid_argument("unknown body");
}

bool World::remove(int id) {
    for (auto it = bodies_.begin(); it != bodies_.end(); ++it)
        if (it->id == id) { bodies_.erase(it); return true; }
    return false;
}

void World::impulse(int id, double x, double y) {
    auto& b = find(id);
    if (!(std::abs(x) <= 1e6 && std::abs(y) <= 1e6)) throw std::invalid_argument("invalid impulse");
    b.vx += x * b.inverse_mass();
    b.vy += y * b.inverse_mass();
}

void World::rotate(int id, double angle) {
    if (!std::isfinite(angle)) throw std::invalid_argument("invalid angle");
    find(id).angle = angle;
}

std::vector<Contact> World::step(double dt) {
    if (!(dt >= 0 && dt <= 1)) throw std::invalid_argument("expected dt in 0..1");
    std::vector<Contact> contacts;
    std::vector<Box> boxes;
    std::vector<Span> spans;
    boxes.reserve(bodies_.size());
    spans.reserve(bodies_.size());
    for (auto& b : bodies_) {
        boxes.emplace_back(b.angle);
        if (b.mass) b.vy += gravity_*dt;
    }
    remaining_ = dt;
    while (remaining_ > 0 && contacts.size() < 64) {
        const Hit h = first_hit(bodies_, boxes, spans, remaining_, cell_);
        for (auto& b : bodies_) {
            b.x += b.vx*h.t;
            b.y += b.vy*h.t;
        }
        remaining_ -= h.t;
        if (h.i < 0) break;
        auto& a = bodies_[h.i];
        auto& b = bodies_[h.j];
        const double va = a.inverse_mass(), vb = b.inverse_mass();
        const double speed = (b.vx-a.vx)*h.n.x + (b.vy-a.vy)*h.n.y;
        const double impulse = -(1+std::max(a.bounce,b.bounce))*std::min(0.,speed)/(va+vb);
        const double offset = (h.depth+1e-7)/(va+vb);
        auto resolve = [&](Body& body, double m) {
            body.x += h.n.x*offset*m;
            body.y += h.n.y*offset*m;
            body.vx += h.n.x*impulse*m;
            body.vy += h.n.y*impulse*m;
        };
        resolve(a,-va);
        resolve(b,vb);
        contacts.push_back({a.id,b.id,h.n.x,h.n.y,dt-remaining_});
    }
    return contacts;
}

} // namespace phos::physics
