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

void Atlas::draw(Raster& dst, int frame, double x, double y, SpritePose pose) const {
    if (frame < 1 || frame > count()) throw std::out_of_range("atlas frame out of range");
    const int i = frame - 1;
    dst.sprite(*source_, x, y, pose, i % columns_ * w_, i / columns_ * h_, w_, h_);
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

void Atlas::transition(Raster& dst, int from, int to, double weight,
                       double x, double y, SpritePose pose) const {
    if (from < 1 || from > count() || !(weight >= 0 && weight <= 1))
        throw std::invalid_argument("invalid transition");
    pose.previous_x = (from - 1) % columns_ * w_;
    pose.previous_y = (from - 1) / columns_ * h_;
    pose.previous_weight = uint8_t(std::round((1 - weight) * 255));
    draw(dst, to, x, y, pose);
}

Easing easing(const std::string& name) {
    if (name == "linear") return Easing::linear;
    if (name == "smooth") return Easing::smooth;
    if (name == "in_quad") return Easing::in_quad;
    if (name == "out_quad") return Easing::out_quad;
    if (name == "in_out_cubic") return Easing::in_out_cubic;
    throw std::invalid_argument("unknown easing curve");
}

double ease(Easing curve, double t) {
    if (!std::isfinite(t)) throw std::invalid_argument("non-finite progress");
    t = std::clamp(t, 0., 1.);
    const double u = 1 - t;
    switch (curve) {
        case Easing::smooth: return t*t*(3-2*t);
        case Easing::in_quad: return t*t;
        case Easing::out_quad: return t*(2-t);
        case Easing::in_out_cubic: return t < .5 ? 4*t*t*t : 1-4*u*u*u;
        default: return t;
    }
}

Animator::Animator(States clips, std::string initial)
    : clips_(std::move(clips)), state_(std::move(initial)) {
    if (!clips_.count(state_)) throw std::invalid_argument("unknown initial animation");
    clips_.at(state_).reset();
}

bool Animator::play(const std::string& state, double seconds, Easing curve, bool restart) {
    if (!clips_.count(state) || !(seconds >= 0 && seconds <= 10))
        throw std::invalid_argument("unknown animation or invalid blend time");
    if (!restart && state == state_) return false;
    if (seconds > 0) previous_ = clips_.at(state_);
    else previous_.reset();
    state_ = state;
    clips_.at(state_).reset();
    curve_ = curve;
    elapsed_ = 0;
    duration_ = seconds;
    return true;
}

std::vector<std::string> Animator::update(double dt) {
    if (!(dt >= 0 && dt <= 10)) throw std::invalid_argument("animation dt outside 0..10");
    if (paused) return {};
    if (previous_) {
        elapsed_ += dt;
        if (elapsed_ >= duration_) previous_.reset();
        else previous_->update(dt); // 淡出片段只供显示，事件仅从当前状态发出。
    }
    return clips_.at(state_).update(dt);
}

void Animator::draw(const Atlas& atlas, Raster& dst, double x, double y, SpritePose pose) const {
    if (previous_) atlas.transition(dst, previous_->frame(), frame(), blend(), x, y, pose);
    else atlas.draw(dst, frame(), x, y, pose);
}

} // namespace phos
