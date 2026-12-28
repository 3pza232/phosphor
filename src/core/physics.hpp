#pragma once

#include <vector>

namespace phos::physics {

struct Body {
    double x = 0, y = 0, w = 1, h = 1, angle = 0;
    double vx = 0, vy = 0, mass = 1, bounce = 0;
    int id = 0;
    double inverse_mass() const { return mass ? 1 / mass : 0; }
};

struct Contact {
    int a, b;
    double nx, ny, t;
};

class World {
public:
    explicit World(double gravity = 0, double cell = 32);
    int add(Body body);
    Body body(int id) const;
    bool remove(int id);
    void impulse(int id, double x, double y);
    void rotate(int id, double angle);
    std::vector<Contact> step(double dt);
    double remaining() const { return remaining_; }

private:
    std::vector<Body> bodies_;
    double gravity_, cell_, remaining_ = 0;
    int next_ = 1;
    Body& find(int id);
};

} // namespace phos::physics
