#pragma once

#include "engine/runtime.hpp"

#include <algorithm>
#include <charconv>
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

inline std::vector<std::string> run_scenario(Runtime& game, const std::vector<Segment>& steps,
                                             int cell, const std::string& report) {
    std::vector<std::string> states, held;
    int frame = 0;
    for (const auto& step : steps) {
        for (const auto& key : held)
            if (std::find(step.keys.begin(), step.keys.end(), key) == step.keys.end())
                game.input().set_key(key, false);
        for (const auto& key : step.keys)
            if (std::find(held.begin(), held.end(), key) == held.end())
                game.input().set_key(key, true);
        held = step.keys;
        for (int i = 0; i < step.frames; ++i) {
            ++frame;
            if (!game.step()) throw std::runtime_error("frame " + std::to_string(frame) + ": " + game.error());
        }
        if (step.capture) save_frame(game, cell, report + "." + std::to_string(frame) + ".png");
        auto debug = game.observe();
        states.push_back(debug.empty() ? "null" : std::move(debug));
    }
    return states;
}

} // namespace phos::player
