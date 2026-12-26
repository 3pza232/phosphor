#pragma once

#include "core/geometry.hpp"
#include "core/raster.hpp"

#include <memory>
#include <string>
#include <vector>

namespace phos {

struct SpritePose {
    int scale = 1;
    bool flip = false;
    uint8_t opacity = 255;
    int anchor_x = 0, anchor_y = 0;
};

class Atlas {
public:
    Atlas(std::shared_ptr<const Raster> source, int w, int h);
    int count() const { return columns_ * (source_->height() / h_); }
    int width() const { return w_; }
    int height() const { return h_; }
    void draw(Raster& dst, int frame, int x, int y, SpritePose pose = {}) const;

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

} // namespace phos
