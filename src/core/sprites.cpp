#include "core/sprites.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <utility>

namespace phos {

Atlas::Atlas(std::shared_ptr<const Raster> source, int w, int h)
    : source_(std::move(source)), w_(w), h_(h) {
    if (!source_ || w <= 0 || h <= 0 || source_->width() % w || source_->height() % h)
        throw std::invalid_argument("atlas frame must divide source dimensions");
    columns_ = source_->width() / w;
}

void Atlas::draw(Raster& dst, int frame, int x, int y, SpritePose pose) const {
    if (frame < 1 || frame > count()) throw std::out_of_range("atlas frame out of range");
    if (pose.scale < 1 || pose.scale > 16 || pose.anchor_x < 0 || pose.anchor_x > w_ ||
        pose.anchor_y < 0 || pose.anchor_y > h_)
        throw std::invalid_argument("invalid sprite scale or anchor");
    // 锚点按输出帧的未缩放坐标给定，镜像只翻转图案。
    const int64_t left = int64_t(x) - pose.anchor_x * pose.scale;
    const int64_t top = int64_t(y) - pose.anchor_y * pose.scale;
    if (left >= dst.width() || top >= dst.height() ||
        left <= -w_ * pose.scale || top <= -h_ * pose.scale) return;
    const int i = frame - 1;
    dst.blit(*source_, int(left), int(top), pose.scale, pose.flip, pose.opacity,
             i % columns_ * w_, i / columns_ * h_, w_, h_);
}

Tilemap::Tilemap(Atlas atlas, int cols, int rows)
    : atlas_(std::move(atlas)), cols_(cols), rows_(rows) {
    if (cols <= 0 || rows <= 0 || cols > 512 || rows > 512)
        throw std::invalid_argument("tilemap must be 1..512 by 1..512");
    frames_.resize(cols * rows);
}

int Tilemap::index(int x, int y) const {
    if (x < 0 || y < 0 || x >= cols_ || y >= rows_)
        throw std::out_of_range("tile outside map");
    return y * cols_ + x;
}

int Tilemap::get(int x, int y) const { return frames_[index(x, y)]; }

void Tilemap::set(int x, int y, int frame) {
    if (frame < 0 || frame > atlas_.count()) throw std::out_of_range("unknown tile frame");
    frames_[index(x, y)] = frame;
}

int Tilemap::draw(Raster& dst, int view_x, int view_y) const {
    const int w = atlas_.width(), h = atlas_.height();
    if (view_x >= cols_ * w || view_y >= rows_ * h ||
        view_x <= -dst.width() || view_y <= -dst.height()) return 0;
    const int right = std::min(cols_, (view_x + dst.width() + w - 1) / w);
    const int bottom = std::min(rows_, (view_y + dst.height() + h - 1) / h);
    int drawn = 0;
    for (int y = std::max(0, view_y / h); y < bottom; ++y) {
        for (int x = std::max(0, view_x / w); x < right; ++x) {
            const int frame = frames_[y * cols_ + x];
            if (!frame) continue;
            atlas_.draw(dst, frame, x * w - view_x, y * h - view_y);
            ++drawn;
        }
    }
    return drawn;
}

std::shared_ptr<geometry::Grid> Tilemap::collision(const std::vector<int>& solid) const {
    std::vector<bool> blocked(atlas_.count() + 1);
    for (int frame : solid) {
        if (frame < 0 || frame > atlas_.count()) throw std::out_of_range("unknown solid frame");
        blocked[frame] = true;
    }
    std::vector<std::string> rows(rows_, std::string(cols_, '.'));
    for (int y = 0; y < rows_; ++y)
        for (int x = 0; x < cols_; ++x)
            if (blocked[frames_[y * cols_ + x]]) rows[y][x] = '#';
    return std::make_shared<geometry::Grid>(rows, '#');
}

Animation::Animation(std::vector<Keyframe> keys, bool loop)
    : keys_(std::move(keys)), loop_(loop) {
    if (keys_.empty() || keys_.size() > 512)
        throw std::invalid_argument("animation expects 1..512 keys");
    for (auto& key : keys_) {
        if (key.frame < 1 || !(key.seconds >= 1. / 240 && key.seconds <= 3600) ||
            key.event.size() > 128)
            throw std::invalid_argument("invalid keyframe, duration or event");
    }
}

void Animation::reset() {
    current_ = 0;
    elapsed_ = 0;
    finished_ = paused = false;
}

std::vector<std::string> Animation::update(double seconds) {
    if (!(seconds >= 0 && seconds <= 10)) throw std::invalid_argument("expected dt in 0..10");
    std::vector<std::string> events;
    if (paused || finished_) return events;
    elapsed_ += seconds;
    // 按离开帧触发，跨越多帧时仍按顺序交付，包括一次性动画的最后一帧。
    while (elapsed_ + 1e-12 >= keys_[current_].seconds) {
        const auto& key = keys_[current_];
        elapsed_ = std::max(0., elapsed_ - key.seconds);
        if (!key.event.empty()) events.push_back(key.event);
        if (current_ + 1 < keys_.size()) ++current_;
        else if (loop_) current_ = 0;
        else {
            finished_ = true;
            break;
        }
    }
    return events;
}

} // namespace phos
