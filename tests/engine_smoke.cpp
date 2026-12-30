#include "engine/runtime.hpp"
#include "core/font_files.hpp"
#include "core/screen_text.hpp"

#include <algorithm>
#include <iostream>
#include <limits>

int session_soak(const std::string& path, int rounds);

// 模拟 Android 行尾填充、未对齐的首地址和只覆盖末行有效像素的最小容量。
static bool borrowed_frame(phos::Runtime& game, const phos::ScreenImage& frame, int px) {
    const size_t row = size_t(frame.width) * 4, stride = row + 13;
    const size_t bytes = stride * (frame.height - 1) + row;
    std::vector<unsigned char> data(bytes + 2, 0xad);
    auto* start = data.data() + 1;
    if (game.render_into({nullptr, bytes, stride}, px) ||
        game.render_into({start, bytes - 1, stride}, px) ||
        game.render_into({start, bytes, row - 1}, px) ||
        game.render_into({start, bytes, std::numeric_limits<size_t>::max()}, px) ||
        game.render_into({start, bytes, 0}, px) || game.error().empty()) return false;
    if (!std::all_of(data.begin(), data.end(), [](auto v) { return v == 0xad; })) return false;
    if (!game.render_into({start, bytes, stride}, px) || !game.error().empty()) return false;
    for (int y = 0; y < frame.height; ++y) {
        auto* line = start + y * stride;
        if (!std::equal(line, line + row, frame.rgba.data() + y * row)) return false;
        if (y + 1 < frame.height && !std::all_of(line + row, line + stride,
                                                  [](auto v) { return v == 0xad; })) return false;
    }
    return data.front() == 0xad && data.back() == 0xad;
}

int main(int argc, char** argv) {
    if (argc == 4 && std::string(argv[1]) == "--soak") {
        try {
            std::cout << "round,completed_frames,private_bytes\n";
            return session_soak(argv[2], std::stoi(argv[3]));
        } catch (const std::exception& e) {
            std::cerr << e.what() << '\n';
            return 20;
        }
    }
    if (argc != 1) return 21;
    phos::Runtime game("tests-out/engine/saves", phos::font_files_in_scheme("theme/font/default"));
    if (game.load("tests-out/engine/absent") || game.error().empty()) return 1;
    // 多帧不读字符屏后再连续读取，不能看到上一帧或重复覆盖当前帧。
    if (!game.load("devkit/examples/scene") || !game.step()) return 13;
    const auto first_text = phos::screen_text::to_text(game.screen());
    if (first_text.find("ticks=1 ") == std::string::npos) return 14;
    for (int i = 0; i < 7; ++i) if (!game.step()) return 15;
    const auto text = phos::screen_text::to_text(game.screen());
    if (text.find("ticks=8 ") == std::string::npos || text != phos::screen_text::to_text(game.screen()))
        return 16;
    if (!game.load("carts/tetris") || !game.step() || game.screen().at(61, 0).ch != U'|' ||
        game.frame_view().chrome->at(61, 0).ch != U'|') return 17;
    game.unload();
    if (game.screen().at(61, 0).ch != U' ') return 18;
    for (const auto& path : {"carts/snake", "carts/bumble", "devkit/examples/relay", "devkit/examples/orbit"}) {
        if (!game.load(path)) { std::cerr << game.error(); return 2; }
        for (int i = 0; i < 35; ++i) {
            game.input().set_key("a", i == 5);
            if (!game.step()) { std::cerr << game.error(); return 3; }
        }
        auto frame = game.render(8);
        const auto view = game.frame_view();
        if (!view.layered && !view.overlay && &game.screen() != view.base) return 22;
        if (view.layered && !view.overlay) {
            auto reference = *view.base;
            view.layers->merge_over(reference, 0, 0);
            if (phos::screen_text::to_text(reference) != phos::screen_text::to_text(game.screen()))
                return 19;
        }
        if (!frame || frame->width != 640 || frame->height != 360 ||
            frame->rgba.size() != 640*360*4 || game.observe().empty()) {
            std::cerr << path << ": " << game.error();
            return 4;
        }
        phos::ScreenImage buffer;
        if (!borrowed_frame(game, *frame, 8)) return 23;
        if (std::string(path) == "carts/bumble") {
            auto wide = game.render(17);  // 跨过横向取样分块边界
            if (!wide || !borrowed_frame(game, *wide, 17)) return 24;
        }
        if (!game.render_into(buffer, 8) || buffer.rgba != frame->rgba) return 8;
        const auto* first = buffer.rgba.data();
        std::fill(buffer.rgba.begin(), buffer.rgba.end(), 0x55);
        if (!game.render_into(buffer, 8) || first != buffer.rgba.data() || buffer.rgba != frame->rgba)
            return 9;
        if (game.render_into(buffer, 0) || !game.render_into(buffer, 6) || buffer.width != 480)
            return 10;
        if (std::string(path) == "carts/bumble" && game.observe().find("slots") == std::string::npos)
            return 5;
        if (std::string(path) == "devkit/examples/orbit" && game.observe().find("paused") == std::string::npos)
            return 7;
        std::cout << path << " OK\n";
    }
    // 替换失败不能留下旧卡带的画面、标题或观察状态。宿主仍可重新加载。
    if (game.load("tests-out/engine/absent") || game.error().empty() || game.frame_view().base ||
        !game.title().empty() || !game.observe().empty() || game.layers().active() || game.render(8))
        return 11;
    if (!game.load("carts/snake") || !game.error().empty() || !game.step() || !game.frame_view().base)
        return 12;
    game.unload();
    game.unload();
    return game.step() || game.layers().active() ? 6 : 0;
}
