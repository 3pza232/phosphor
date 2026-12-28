#include "core/world_fx.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <utility>

namespace phos {

Light::Light(std::shared_ptr<const geometry::Grid> walls, int tile, int radius)
    : walls_(std::move(walls)), tile_(tile), radius_(radius) {
    if (!walls_ || tile < 1 || tile > 640 || radius < 1 || radius > 192)
        throw std::invalid_argument("light expects grid, tile 1..640 and radius 1..192");
}

void Light::rebuild(int x, int y) {
    // 只缓存遮挡和距离衰减。变色、转向和摄像机滚动都能复用同一份遮罩。
    const int r = radius_, side = r * 2 + 1;
    mask_.assign(side * side, 0);
    const geometry::Point origin{(x + .5) / tile_, (y + .5) / tile_};
    for (int j = -r; j <= r; ++j) {
        for (int i = -r; i <= r; ++i) {
            const double d = double(i * i + j * j) / (r * r);
            if (d >= 1 || walls_->cast(origin, {double(i) / tile_, double(j) / tile_})) continue;
            mask_[(j + r) * side + i + r] = static_cast<uint8_t>(255 * (1 - d) * (1 - d) + .5);
        }
    }
    last_x_ = x;
    last_y_ = y;
}

void Light::draw(Raster& dst, int x, int y, Pixel color, LightStyle style) {
    if (!std::isfinite(style.angle) || !(style.arc >= 0 && style.arc <= 6.283185307179586))
        throw std::invalid_argument("expected finite angle and arc in 0..2*pi");
    if (!color.a || x < 0 || y < 0 || walls_->blocked(x / tile_, y / tile_)) return;
    const int r = radius_, side = 2 * r + 1;
    const int64_t cx = int64_t(x) - style.view_x, cy = int64_t(y) - style.view_y;
    if (cx <= -r || cy <= -r || cx >= dst.width() + r || cy >= dst.height() + r) return;
    if (x != last_x_ || y != last_y_) rebuild(x, y);
    const double u = std::cos(style.angle), v = std::sin(style.angle);
    const double limit = std::cos(style.arc * .5);
    const int right = std::min(r, dst.width() - int(cx));
    const int bottom = std::min(r, dst.height() - int(cy));
    for (int j = std::max(-r, -int(cy)); j < bottom; ++j) {
        for (int i = std::max(-r, -int(cx)); i < right; ++i) {
            const int weight = mask_[(j + r) * side + i + r];
            if (!weight) continue;
            if (style.arc && i * u + j * v < limit * std::sqrt(double(i * i + j * j))) continue;
            Pixel p = color;
            p.a = static_cast<uint8_t>((p.a * weight + 127) / 255);
            dst.plot(int(cx) + i, int(cy) + j, p);
        }
    }
}

Particles::Particles(int capacity, uint32_t seed) : capacity_(capacity), rng_(seed) {
    if (capacity < 1 || capacity > 4096) throw std::invalid_argument("particle capacity is 1..4096");
    pool_.reserve(capacity);
}

int Particles::emit(int x, int y, int requested, const Burst& b) {
    if (requested < 0 || !std::isfinite(b.angle) || !(b.spread >= 0 && b.spread <= 6.283185307179586) ||
        !(b.speed >= 0 && b.speed <= 10000) || !(b.life > 0 && b.life <= 60) ||
        !(std::abs(b.gravity) <= 10000) || !(b.trail >= 0 && b.trail <= 1) ||
        b.radius < 0 || b.radius > 8 || b.end_radius < -1 || b.end_radius > 8)
        throw std::invalid_argument("invalid particle burst");
    const int added = std::min(requested, capacity_ - count());
    for (int n = 0; n < added; ++n) spawn(x,y,b,0);
    return added;
}

void Particles::Particle::advance(double dt) {
    age += dt;
    x += vx * dt;
    y += (vy + .5 * style.gravity * dt) * dt;
    vy += style.gravity * dt;
}

void Particles::spawn(double x, double y, const Burst& b, double age) {
    auto random = [&] { return rng_() / 4294967296.; };
    const double a = b.angle + (random() - .5) * b.spread;
    const double speed = b.speed * (.5 + .5 * random());
    const double life = b.life * (.7 + .3 * random());
    if (age >= life) return;
    pool_.push_back({x,y,speed * std::cos(a),speed * std::sin(a),0,life,b});
    pool_.back().advance(age);
}

void Particles::emitter(double x, double y, double rate, const Burst& style) {
    if (!(rate > 0 && rate <= 4096 && std::abs(x) <= 1e8 && std::abs(y) <= 1e8))
        throw std::invalid_argument("invalid emitter rate or origin");
    emit(0,0,0,style); // 与单次爆发共享校验，不消耗随机数。
    rate_ = rate;
    fraction_ = 0;
    x_ = x;
    y_ = y;
    style_ = style;
}

void Particles::update(double dt) { update(dt,x_,y_); }

void Particles::update(double dt, double x, double y) {
    if (!(dt >= 0 && dt <= 60 && std::abs(x) <= 1e8 && std::abs(y) <= 1e8))
        throw std::invalid_argument("invalid particle dt or position");
    for (auto& p : pool_) p.advance(dt);
    pool_.erase(std::remove_if(pool_.begin(), pool_.end(),
                               [](const Particle& p) { return p.age >= p.life; }), pool_.end());
    if (rate_ && dt > 0) {
        // 由出生时刻插值发射器位置，补算新粒子到帧末的位移。长帧最多补一个池。
        const double due = fraction_ + rate_*dt;
        const int count_due = int(std::floor(due+1e-10));
        fraction_ = std::max(0.,due-count_due);
        for (int i = std::min(count_due,capacity_)-1; i >= 0 && count() < capacity_; --i) {
            const double age = (fraction_+i)/rate_;
            spawn(x + (x_-x)*age/dt, y + (y_-y)*age/dt, style_, age);
        }
    }
    x_ = x;
    y_ = y;
}

void Particles::draw(Raster& dst, int view_x, int view_y) const {
    for (const auto& p : pool_) {
        const auto& b = p.style;
        const double x = p.x - view_x, y = p.y - view_y;
        const double trail = std::min(p.age, b.trail);
        const double dx = -p.vx*trail, dy = (.5*b.gravity*trail-p.vy)*trail;
        const double margin = std::max(b.radius,b.end_radius) + 1 + std::abs(dx) + std::abs(dy);
        if (x < -margin || y < -margin || x > dst.width() + margin || y > dst.height() + margin)
            continue;
        const double t = ease(b.curve,p.age/p.life);
        auto mix = [t](int a,int z) { return uint8_t(a*(1-t) + z*t + .5); };
        Pixel color = b.color;
        if (b.gradient) {
            color.r = mix(color.r,b.end_color.r);
            color.g = mix(color.g,b.end_color.g);
            color.b = mix(color.b,b.end_color.b);
        }
        color.a = mix(color.a,b.end_color.a);
        const int radius = b.end_radius < 0 ? b.radius : mix(b.radius,b.end_radius);
        const int u = int(std::round(x)), v = int(std::round(y));
        if (trail > 0)
            dst.line(int(std::round(x+dx)), int(std::round(y+dy)), u, v, color, b.additive);
        if (!trail || radius) dst.disc(u, v, radius, color, false, b.additive);
    }
}

} // namespace phos
