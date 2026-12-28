#include "engine/runtime.hpp"
#include "core/font_files.hpp"

#include <algorithm>
#include <iostream>

int main() {
    phos::Runtime game("tests-out/engine/saves", phos::font_files_in_scheme("theme/font/default"));
    if (game.load("tests-out/engine/absent") || game.error().empty()) return 1;
    for (const auto& path : {"carts/snake", "carts/bumble", "devkit/examples/relay", "devkit/examples/orbit"}) {
        if (!game.load(path)) { std::cerr << game.error(); return 2; }
        for (int i = 0; i < 35; ++i) {
            game.input().set_key("a", i == 5);
            if (!game.step()) { std::cerr << game.error(); return 3; }
        }
        auto frame = game.render(8);
        if (!frame || frame->width != 640 || frame->height != 360 ||
            frame->rgba.size() != 640*360*4 || game.observe().empty()) {
            std::cerr << path << ": " << game.error();
            return 4;
        }
        phos::ScreenImage buffer;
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
