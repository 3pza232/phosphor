#pragma once

#include "core/geometry.hpp"
#include "core/raster.hpp"

#include <map>
#include <memory>
#include <string>
#include <vector>

namespace phos {

class Atlas {
public:
    Atlas(std::shared_ptr<const Raster> source, int w, int h);
    int count() const { return columns_ * (source_->height() / h_); }
    int width() const { return w_; }
    int height() const { return h_; }
    void draw(Raster& dst, int frame, double x, double y, SpritePose pose = {}) const;

    void transition(Raster& dst, int from, int to, double weight, double x, double y, SpritePose pose) const;

private:
    std::shared_ptr<const Raster> source_;
    int w_, h_, columns_;
};

// 图集帧从 1 开始，地图 0 号格留空。地图坐标从 0 开始。
class Tilemap {
public:
    Tilemap(Atlas atlas, int cols, int rows);
    int width() const { return cols_; }
    int height() const { return rows_; }
    int get(int x, int y) const;
    void set(int x, int y, int frame);
    int draw(Raster& dst, int view_x, int view_y) const;
    std::shared_ptr<geometry::Grid> collision(const std::vector<int>& solid) const;

private:
    int index(int x, int y) const;
    Atlas atlas_;
    int cols_, rows_;
    std::vector<int> frames_;
};

struct Keyframe {
    int frame;
    double seconds;
    std::string event;
};

class Animation {
public:
    Animation(std::vector<Keyframe> keys, bool loop);
    std::vector<std::string> update(double seconds);
    void reset();
    bool paused = false;
    bool finished() const { return finished_; }
    int frame() const { return keys_[current_].frame; }

private:
    std::vector<Keyframe> keys_;
    bool loop_, finished_ = false;
    size_t current_ = 0;
    double elapsed_ = 0;
};

enum class Easing { linear, smooth, in_quad, out_quad, in_out_cubic };
Easing easing(const std::string& name);
double ease(Easing curve, double progress);

class Animator {
public:
    using States = std::map<std::string, Animation>;
    Animator(States clips, std::string initial);
    bool play(const std::string& state, double seconds, Easing curve, bool restart);
    std::vector<std::string> update(double dt);
    void draw(const Atlas& atlas, Raster& dst, double x, double y, SpritePose pose) const;
    const std::string& state() const { return state_; }
    int frame() const { return clips_.at(state_).frame(); }
    bool finished() const { return clips_.at(state_).finished(); }
    double blend() const { return duration_ ? ease(curve_, elapsed_ / duration_) : 1; }
    bool paused = false;

private:
    States clips_;
    std::string state_;
    std::optional<Animation> previous_;
    double elapsed_ = 0, duration_ = 0;
    Easing curve_ = Easing::linear;
};

} // namespace phos
