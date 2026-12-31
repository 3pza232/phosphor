#include "core/defaults.hpp"
#include "player/bundle.hpp"
#include "player/scenario.hpp"
#include "core/font_files.hpp"
#include "core/version.hpp"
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

namespace {

namespace fs = std::filesystem;
using namespace phos;

#ifdef PHOS_DEBUG_PLAYER
constexpr bool debug_build = true;
#else
constexpr bool debug_build = false;
#endif

struct Options {
    std::string cart = "game.phos", saves = "saves", language = "zh", screenshot, report;
    std::string title, notices;
    std::vector<std::string> keys;
    std::vector<player::Segment> steps;
    unsigned seed = 1;
    WindowOptions window;
    std::string shots = "screenshots/";
    int cell = 12, frames = 0;
    bool headless = false, mute = false, offline = false, profile = false;
};

Options parse(int argc, char** argv) {
    Options opts;
    if (const auto config = player::resource(214); !config.empty()) {
        json::Object defaults;
        std::string error;
        if (!defaults.parse(config,error)) throw std::runtime_error(error);
        opts.title = defaults.str("title");
        opts.language = defaults.str("lang","zh");
        opts.cell = defaults.integer("cell",12);
        opts.window.fullscreen = defaults.flag("fullscreen");
        if (defaults.flag("custom_icon")) opts.window.icon = "theme/icon/game.png";
    }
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
        else if (arg == "--key") opts.keys.push_back(value());
        else if (arg == "--seed") opts.seed = number(0, 2147483647);
        else if (arg == "--step") opts.steps.push_back(player::parse_segment(value()));
        else if (arg == "--capture") {
            if (opts.steps.empty() || opts.steps.back().capture)
                throw std::invalid_argument("--capture needs a preceding --step");
            opts.steps.back().capture = true;
        }
        else if (arg == "--frames") opts.frames = number(1, 10000000);
        else if (arg == "--cell") opts.cell = number(4, 32);
        else if (arg == "--lang") opts.language = value();
        else if (arg == "--title") opts.title = value();
        else if (arg == "--fullscreen") opts.window.fullscreen = true;
        else if (arg == "--windowed") opts.window.fullscreen = false;
        else if (arg == "--notices") opts.notices = path();
        else if (arg == "--profile") opts.profile = true;
        else if (arg == "--headless") opts.headless = true;
        else if (arg == "--mute") opts.mute = true;
        else if (arg == "--offline") opts.offline = true;
        else throw std::invalid_argument("unknown option " + arg);
    }
    if (opts.cell < 4 || opts.cell > 32) throw std::invalid_argument("invalid cell size");
    if (opts.language != "zh" && opts.language != "en") throw std::invalid_argument("expected zh or en");
    if (!opts.frames && !opts.screenshot.empty()) throw std::invalid_argument("--screenshot needs --frames");
    if (!opts.steps.empty()) {
        if (!opts.headless || opts.report.empty() || !opts.keys.empty() || opts.frames || opts.steps.size() > 64)
            throw std::invalid_argument("use 1..64 steps with --headless --report, without --frames or --key");
        int captures = 0;
        for (const auto& segment : opts.steps) {
            opts.frames += segment.frames;
            if (segment.capture) ++captures;
        }
        if (opts.frames > 3600 || captures > 12)
            throw std::invalid_argument("scenario exceeds 3600 frames or 12 captures");
    }
    if (opts.headless && !opts.frames) throw std::invalid_argument("--headless needs --frames");
    if (!opts.keys.empty() && (!opts.headless || int(opts.keys.size()) * 2 > opts.frames))
        throw std::invalid_argument("--key requires headless playback and two frames per key");
    if (opts.profile && (opts.headless || opts.frames < 32 || opts.frames > 100000 || opts.report.empty()))
        throw std::invalid_argument("--profile needs a window, --report and 32..100000 frames");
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

// 仅在显式请求时采样。计时止于 swap 返回，不强制同步 GPU。
struct Profile {
    using Clock = std::chrono::steady_clock;
    std::vector<double> step, submit, swap, frame;
    static double ms(Clock::time_point start, Clock::time_point end) {
        return std::chrono::duration<double,std::milli>(end-start).count();
    }

    void write(std::ostream& out) {
        auto stats = [&](std::vector<double>& v) {
            std::sort(v.begin(),v.end());
            auto p = [&](double t) { return v[size_t((v.size()-1)*t+.5)]; };
            out << "{\"p50\":" << p(.5) << ",\"p95\":" << p(.95)
                << ",\"p99\":" << p(.99) << ",\"max\":" << v.back() << '}';
        };
        out << ",\"window_ms\":{\"samples\":" << frame.size() << ",\"step\":";
        stats(step);
        out << ",\"submit\":";
        stats(submit);
        out << ",\"swap\":";
        stats(swap);
        out << ",\"frame\":";
        stats(frame);
        out << '}';
    }
};

void play(Runtime& game, const Options& o, const std::vector<std::string>& fonts, Profile& profile) {
    using Clock = std::chrono::steady_clock;
    const int width = kContentW * o.cell, height = kContentH * o.cell;
    bool esc = false, settings = false, shot = false, console = false, paused = false;
    bool muted = false;
    bool capture_esc = game.captures_escape();
    WindowHandlers handlers{&game.input(), &esc, &settings, &shot, &console, &paused, &capture_esc};
    std::string error;
    auto window = Window::create(width, height, (debug_build ? "[Debug] " : "") + (o.title.empty() ? game.title() : o.title),
                                 handlers, error, o.window);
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
    if (o.profile) {
        for (auto* v : {&profile.step, &profile.submit, &profile.swap, &profile.frame})
            v->reserve(o.frames);
    }
    while (!window.should_close()) {
        const bool sample = o.profile && frames >= 30 && frames+1 < o.frames;
        const auto begin = sample ? Clock::now() : Clock::time_point{};
        capture_esc = !paused && game.captures_escape();
        window.poll_events();
        if (window.should_close()) break;
        if (settings) {
            settings = false;
            muted = !muted;
            game.mute_audio(muted);
        }
        if (esc) {
            esc = false;
            if (!o.frames) {
                paused = !paused;
                game.pause_audio(paused);
                if (paused) game.input().suspend();
                if (paused) window.set_ime_enabled(false);
                next = Clock::now();
            }
        }
        // 同一物理视口同时用于绘制和鼠标命中，非宽屏显示器留黑边。
        const int fw = window.framebuffer_width(), fh = window.framebuffer_height();
        const int unit = std::max(1,std::min(fw/16,fh/9));
        const int left = (fw-unit*16)/2, top = (fh-unit*9)/2;
        window.sync_pointer(!paused, fw, fh, left, top, unit*16./kContentW, kContentW, kContentH);
        renderer.set_framebuffer_size(fw,fh);
        renderer.set_output_area({left,fh-top-unit*9,unit*16,unit*9});
        const auto sim = sample ? Clock::now() : Clock::time_point{};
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
        const auto submit = sample ? Clock::now() : Clock::time_point{};
        renderer.present(game.frame_view());
        if (paused) renderer.draw_overlay(pause, 0, 0);
        if (shot) {
            shot = false;
            const auto stamp = std::chrono::system_clock::now().time_since_epoch();
            capture(renderer, o.shots + std::to_string(
                std::chrono::duration_cast<std::chrono::milliseconds>(stamp).count()) + ".png");
        }
        if (o.frames && frames >= o.frames) {
            if (!o.screenshot.empty()) capture(renderer, o.screenshot);
            return;
        }
        const auto swap = sample ? Clock::now() : Clock::time_point{};
        window.swap_buffers();
        if (sample) {
            const auto end = Clock::now();
            profile.step.push_back(Profile::ms(sim,submit));
            profile.submit.push_back(Profile::ms(submit,swap));
            profile.swap.push_back(Profile::ms(swap,end));
            profile.frame.push_back(Profile::ms(begin,end));
        }
    }
    if (o.frames) throw std::runtime_error("window closed before final frame");
}

void run(Options o) {
    if (!o.notices.empty()) {
        const auto data = player::resource(215);
        if (data.empty()) throw std::runtime_error("see NOTICE.txt next to the game");
        player::write_data(o.notices,data);
        return;
    }
    // 显式路径已按调用者目录解析。双击发行包时，默认资源与存档跟随游戏。
    const auto root = platform::executable_dir();
    if (root.empty()) throw std::runtime_error("cannot locate game folder");
    fs::current_path(root);
    player::Bundle bundle;
    std::vector<std::string> fonts;
    if (!player::resource(210).empty()) {
        bundle.unpack();
        if (o.cart == "game.phos") o.cart = bundle.path("game.phos");
        o.window.icon = bundle.path("icon.png");
        fonts = {bundle.path("font.ttf"), bundle.path("font-cn.otf")};
    } else {
        const auto paths = platform::desktop_paths();
        fonts = font_files_in_scheme((paths.content / "theme/font/default").string());
        if (paths.installed()) o.shots = (paths.user_data() / "player/screenshots").string() + "/";
        if (paths.installed() && o.saves == "saves")
            o.saves = (paths.user_data() / "player/saves").string();
    }
    if (fonts.empty()) throw std::runtime_error("missing theme/font/default");
    Runtime game(o.saves, fonts, o.language, {!o.mute && !o.headless, !o.offline && !o.headless, o.cell});
    if (!game.load(o.cart, o.seed)) throw std::runtime_error(game.error());
    if (debug_build)
        std::fprintf(stderr, "[player] Debug %s  %dx%d  %s\n", phos::kVersion,
                     kContentW * o.cell, kContentH * o.cell, o.cart.c_str());
    Profile profile;
    std::vector<player::Checkpoint> states;
    if (o.headless) {
        if (!o.steps.empty()) {
            states = player::run_scenario(game, o.steps, o.cell, o.report);
        } else {
            for (int i = 0; i < o.frames; ++i) {
                const size_t index = static_cast<size_t>(i / 2);
                if (index < o.keys.size()) game.input().set_key(o.keys[index], i % 2 == 0);
                if (!game.step()) throw std::runtime_error(game.error());
            }
        }
        if (!o.screenshot.empty()) player::save_frame(game, o.cell, o.screenshot);
    } else {
        play(game, o, fonts, profile);
    }
    if (!o.report.empty()) {
        std::ofstream file(o.report, std::ios::binary);
        const auto debug = states.empty() ? game.observe() : states.back().debug;
        file << "{\"player_version\":" << json::quote(phos::kVersion) << ",\"title\":" << json::quote(o.title.empty() ? game.title() : o.title)
             << ",\"build_mode\":" << json::quote(debug_build ? "debug" : "release")
             << ",\"cell\":" << o.cell << ",\"language\":" << json::quote(o.language)
             << ",\"fullscreen\":" << (o.window.fullscreen ? "true" : "false")
             << ",\"audio\":"
             << (game.audio_available() ? "true" : "false") << ",\"debug\":"
             << (debug.empty() ? "null" : debug);
        if (!states.empty()) {
            file << ",\"seed\":" << o.seed << ",\"steps\":[";
            int frame = 0;
            for (size_t i = 0; i < states.size(); ++i) {
                frame += o.steps[i].frames;
                if (i) file << ',';
                file << "{\"frame\":" << frame << ",\"debug\":" << states[i].debug
                     << ",\"step_ms\":{\"p95\":" << states[i].p95_ms
                     << ",\"peak\":" << states[i].peak_ms << "}}";
            }
            file << ']';
        }
        if (o.profile) profile.write(file);
        file << "}";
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
