#pragma once

#include "engine/runtime.hpp"

#include <algorithm>
#include <charconv>
#include <chrono>
#include <stdexcept>
#include <string>
#include <vector>

namespace phos::player {

// 每段是完整的按键集合。相邻段保留的按键不产生新的 pressed 边沿。
struct Segment {
    int frames = 0;
    std::vector<std::string> keys;
    bool capture = false;
};

inline Segment parse_segment(const std::string& value) {
    Segment segment;
    const auto colon = value.find(':');
    const auto end = value.data() + std::min(value.size(), colon);
    auto parsed = std::from_chars(value.data(), end, segment.frames);
    if (parsed.ec != std::errc() || parsed.ptr != end || segment.frames < 1 || segment.frames > 3600)
        throw std::invalid_argument("invalid --step frame count");
    if (colon == std::string::npos) return segment;
    for (auto pos = colon + 1;;) {
        const auto next = value.find('+', pos);
        auto key = value.substr(pos, next - pos);
        if (key.empty() || key.size() > 24 || segment.keys.size() >= 8 ||
            key.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789_") != std::string::npos ||
            std::find(segment.keys.begin(), segment.keys.end(), key) != segment.keys.end())
            throw std::invalid_argument("invalid or repeated --step key");
        segment.keys.push_back(std::move(key));
        if (next == std::string::npos) break;
        pos = next + 1;
    }
    return segment;
}

inline void save_frame(Runtime& game, int cell, const std::string& path) {
    const auto image = game.render(cell);
    if (!image) throw std::runtime_error(game.error());
    std::string error;
    if (!write_png(*image, path, error)) throw std::runtime_error(error);
}

struct Checkpoint {
    std::string debug;
    double p95_ms, peak_ms;
};

inline std::vector<Checkpoint> run_scenario(Runtime& game, const std::vector<Segment>& steps,
                                            int cell, const std::string& report) {
    std::vector<Checkpoint> states;
    std::vector<std::string> held;
    std::vector<double> samples;
    using Clock = std::chrono::steady_clock;
    int frame = 0;
    for (const auto& step : steps) {
        for (const auto& key : held)
            if (std::find(step.keys.begin(), step.keys.end(), key) == step.keys.end())
                game.input().set_key(key, false);
        for (const auto& key : step.keys)
            if (std::find(held.begin(), held.end(), key) == held.end())
                game.input().set_key(key, true);
        held = step.keys;
        // 只测定长逻辑步，不把 PNG 编码、观察回调和报告写入算入帧预算。
        samples.clear();
        samples.reserve(step.frames);
        for (int i = 0; i < step.frames; ++i) {
            const auto start = Clock::now();
            ++frame;
            if (!game.step()) throw std::runtime_error("frame " + std::to_string(frame) + ": " + game.error());
            samples.push_back(std::chrono::duration<double, std::milli>(Clock::now() - start).count());
        }
        if (step.capture) save_frame(game, cell, report + "." + std::to_string(frame) + ".png");
        auto debug = game.observe();
        const size_t rank = (samples.size() * 95 + 99) / 100 - 1;
        std::nth_element(samples.begin(), samples.begin() + rank, samples.end());
        states.push_back({debug.empty() ? "null" : std::move(debug), samples[rank],
                          *std::max_element(samples.begin(), samples.end())});
    }
    return states;
}

} // namespace phos::player
