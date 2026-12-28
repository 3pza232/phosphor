#include "engine/runtime.hpp"
#include "core/font_files.hpp"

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
        if (std::string(path) == "carts/bumble" && game.observe().find("slots") == std::string::npos)
            return 5;
        if (std::string(path) == "devkit/examples/orbit" && game.observe().find("paused") == std::string::npos)
            return 7;
        std::cout << path << " OK\n";
    }
    game.unload();
    return game.step() || game.layers().active() ? 6 : 0;
}
