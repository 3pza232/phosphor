#pragma once

#include "core/geometry.hpp"
#include "core/raster.hpp"

#include <memory>
#include <random>

namespace phos {

struct LightStyle {
    double angle = 0, arc = 0; // 弧度，0 宽度表示全向
    int view_x = 0, view_y = 0;
};

class Light {
public:
    Light(std::shared_ptr<const geometry::Grid> walls, int tile, int radius);
    void draw(Raster& dst, int x, int y, Pixel color, LightStyle style = {});

private:
    void rebuild(int x, int y);
    std::shared_ptr<const geometry::Grid> walls_;
    int tile_, radius_;
    int last_x_ = -1, last_y_ = -1;
    std::vector<uint8_t> mask_;
};

struct Burst {
    double angle = 0, spread = 6.283185307179586;
    double speed = 20, life = .6, gravity = 0, trail = 0;
    int radius = 0;
    Pixel color;
};

class Particles {
public:
    Particles(int capacity, uint32_t seed);
    int emit(int x, int y, int count, const Burst& burst);
    void update(double dt);
    void draw(Raster& dst, int view_x, int view_y) const;
    int count() const { return static_cast<int>(pool_.size()); }
    void clear() { pool_.clear(); }

private:
    struct Particle {
        double x, y, vx, vy, age, life, gravity, trail;
        int radius;
        Pixel color;
    };
    int capacity_;
    std::mt19937 rng_;
    std::vector<Particle> pool_;
};

} // namespace phos
