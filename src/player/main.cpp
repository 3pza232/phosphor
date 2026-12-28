#include "core/defaults.hpp"
#include "core/font_files.hpp"
#include "core/json_lite.hpp"
#include "engine/runtime.hpp"
#include "platform/paths.hpp"
#include "platform/window.hpp"
#include "render/renderer.hpp"

#include <algorithm>
#include <charconv>
#include <chrono>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <thread>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

namespace {

namespace fs = std::filesystem;
using namespace phos;

struct Options {
    std::string cart = "game.phos", saves = "saves", language = "zh", screenshot, report;
    int cell = 12, frames = 0;
    bool headless = false, mute = false, offline = false;
};

Options parse(int argc, char** argv) {
    Options opts;
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        auto value = [&]() -> std::string {
            if (++i == argc || !*argv[i]) throw std::invalid_argument("missing value for " + arg);
            return argv[i];
        };
        auto number = [&](int low, int high) {
            const auto s = value();
            int n = 0;
            auto result = std::from_chars(s.data(), s.data() + s.size(), n);
            if (result.ec != std::errc() || result.ptr != s.data() + s.size() || n < low || n > high)
                throw std::invalid_argument("invalid " + arg);
            return n;
        };
        auto path = [&] { return fs::absolute(value()).string(); };
        if (arg == "--cart") opts.cart = path();
        else if (arg == "--save-dir") opts.saves = path();
        else if (arg == "--screenshot") opts.screenshot = path();
        else if (arg == "--report") opts.report = path();
        else if (arg == "--frames") opts.frames = number(1, 10000000);
        else if (arg == "--cell") opts.cell = number(4, 32);
        else if (arg == "--lang") opts.language = value();
        else if (arg == "--headless") opts.headless = true;
        else if (arg == "--mute") opts.mute = true;
        else if (arg == "--offline") opts.offline = true;
        else throw std::invalid_argument("unknown option " + arg);
    }
    if (opts.language != "zh" && opts.language != "en") throw std::invalid_argument("expected zh or en");
    if (!opts.frames && !opts.screenshot.empty()) throw std::invalid_argument("--screenshot needs --frames");
    if (opts.headless && !opts.frames) throw std::invalid_argument("--headless needs --frames");
    return opts;
}

void capture(Renderer& renderer, const std::string& path) {
    ScreenImage image;
    if (!renderer.read_frame(image.rgba, image.width, image.height))
        throw std::runtime_error("cannot read framebuffer");
    const int stride = image.width * 4;
    auto& data = image.rgba;
    for (int y = 0; y < image.height / 2; ++y)
        std::swap_ranges(data.begin() + y * stride, data.begin() + (y+1) * stride,
                         data.begin() + (image.height-y-1) * stride);
    std::string error;
    if (!write_png(image, path, error)) throw std::runtime_error(error);
}

void play(Runtime& game, const Options& o, const std::vector<std::string>& fonts) {
    using Clock = std::chrono::steady_clock;
    const int width = kContentW * o.cell, height = kContentH * o.cell;
    bool esc = false, settings = false, shot = false, console = false, paused = false;
    bool muted = false;
    bool capture_esc = game.captures_escape();
    WindowHandlers handlers{&game.input(), &esc, &settings, &shot, &console, &paused, &capture_esc};
    std::string error;
    auto window = Window::create(width, height, game.title(), handlers, error);
    if (!window.valid()) throw std::runtime_error(error);
    Renderer renderer;
    if (!renderer.init(fonts, o.cell, o.cell, error)) throw std::runtime_error(error);
    CrtParams plain;
    plain.glow = 0;
    renderer.set_crt(plain);
    Screen pause(kContentW, kContentH);
    pause.clear_transparent();
    pause.fill(26, 20, 28, 5, U' ', Color::white, {16, 24, 42});
    pause.print(30, 22, o.language == "en" ? "PAUSED   ESC  Resume" : "已暂停   ESC  继续", {133,235,218});

    const auto tick = std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(1. / kLogicFps));
    auto next = Clock::now();
    int64_t frames = 0;
    while (!window.should_close()) {
        capture_esc = !paused && game.captures_escape();
        window.poll_events();
        if (window.should_close()) break;
        if (settings) {
            settings = false;
            muted = !muted;
            game.set_volume(muted ? 0.f : 0.8f);
        }
        if (esc) {
            esc = false;
            if (!o.frames) {
                paused = !paused;
                game.pause_audio(paused);
                game.input().release_all();
                game.input().next_frame();
                if (paused) window.set_ime_enabled(false);
                next = Clock::now();
            }
        }
        window.sync_pointer(!paused, width, height, 0, 0, o.cell, kContentW, kContentH);
        if (!paused) {
            // 固定步长，慢帧最多补 4 步。离线验收每次呈现只推进 1 步。
            if (!o.frames) std::this_thread::sleep_until(next);
            for (int step = 0; step < 4; ++step) {
                if (!game.step()) throw std::runtime_error(game.error());
                ++frames;
                next += tick;
                if (o.frames || next > Clock::now()) break;
                if (step == 3) next = Clock::now() + tick;
            }
        } else {
            std::this_thread::sleep_for(std::chrono::milliseconds(16));
        }
        window.set_ime_enabled(!paused && game.wants_ime());
        renderer.set_framebuffer_size(window.framebuffer_width(), window.framebuffer_height());
        renderer.present(game.frame_view());
        if (paused) renderer.draw_overlay(pause, 0, 0);
        if (shot) {
            shot = false;
            const auto stamp = std::chrono::system_clock::now().time_since_epoch();
            capture(renderer, "screenshots/" + std::to_string(
                std::chrono::duration_cast<std::chrono::milliseconds>(stamp).count()) + ".png");
        }
        if (o.frames && frames >= o.frames) {
            if (!o.screenshot.empty()) capture(renderer, o.screenshot);
            return;
        }
        window.swap_buffers();
    }
    if (o.frames) throw std::runtime_error("window closed before final frame");
}

void run(const Options& o) {
    // 显式路径已按调用者目录解析。双击发行包时，默认资源与存档跟随游戏。
    const auto root = platform::executable_dir();
    if (root.empty()) throw std::runtime_error("cannot locate game folder");
    fs::current_path(root);
    const auto fonts = font_files_in_scheme("theme/font/default");
    if (fonts.empty()) throw std::runtime_error("missing theme/font/default");
    Runtime game(o.saves, fonts, o.language, {!o.mute && !o.headless, !o.offline && !o.headless, o.cell});
    if (!game.load(o.cart)) throw std::runtime_error(game.error());
    if (o.headless) {
        for (int i = 0; i < o.frames; ++i)
            if (!game.step()) throw std::runtime_error(game.error());
        if (!o.screenshot.empty()) {
            const auto image = game.render(o.cell);
            if (!image) throw std::runtime_error(game.error());
            std::string error;
            if (!write_png(*image, o.screenshot, error)) throw std::runtime_error(error);
        }
    } else {
        play(game, o, fonts);
    }
    if (!o.report.empty()) {
        std::ofstream file(o.report, std::ios::binary);
        const auto debug = game.observe();
        file << "{\"title\":" << json::quote(game.title()) << ",\"audio\":"
             << (game.audio_available() ? "true" : "false") << ",\"debug\":"
             << (debug.empty() ? "null" : debug) << "}";
        file.close();
        if (!file) throw std::runtime_error("cannot write report");
    }
}

} // namespace

int main(int argc, char** argv) {
    try {
        run(parse(argc, argv));
        return 0;
    } catch (const std::exception& error) {
        std::fprintf(stderr, "%s\n", error.what());
#ifdef _WIN32
        if (argc == 1)
            MessageBoxW(nullptr, std::filesystem::u8path(error.what()).c_str(), L"PHOSPHOR", MB_ICONERROR);
#endif
        return 1;
    }
}
