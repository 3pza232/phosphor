#include "engine/runtime.hpp"
#include "core/defaults.hpp"

#include <emscripten/emscripten.h>
#include <memory>
#include <string>

namespace {
std::unique_ptr<phos::Runtime> game;
phos::ScreenImage image;
std::string result;
int cell = 8;
static_assert(phos::kContentW == 80 && phos::kContentH == 45 && phos::kLogicFps == 60,
              "Update the web player canvas, pointer mapping and frame clock");
}

extern "C" {

EMSCRIPTEN_KEEPALIVE int phos_load(const char* language, int audio, int pixels) {
    if (pixels < 4 || pixels > 32) return 0;
    cell = pixels;
    game.reset();
    image = {};
    phos::RuntimeServices services{audio != 0, false, cell, true};
#ifdef PHOS_MINI
    services.pull_audio = true;
    services.muted = false;
#endif
    game = std::make_unique<phos::Runtime>("/saves", std::vector<std::string>{"/font.ttf", "/font-cn.otf"},
        language, services);
    return game->load("/game.phos");
}

EMSCRIPTEN_KEEPALIVE const char* phos_error() { return game ? game->error().c_str() : "Invalid resolution"; }

EMSCRIPTEN_KEEPALIVE const char* phos_title() {
    result = game->title();
    return result.c_str();
}

EMSCRIPTEN_KEEPALIVE int phos_audio() { return game->audio_available(); }
#ifdef PHOS_MINI
// 一个逻辑步对应 800 个立体声帧。静音块仍消耗队列，但无需创建 JS 播放节点。
EMSCRIPTEN_KEEPALIVE const float* phos_mix(int steps) {
    static float pcm[4 * 800 * 2];
    if (steps < 1 || steps > 4 || !game || !game->audio_available()) return nullptr;
    game->pull_audio(pcm, steps * 800);
    for (int i = 0; i < steps * 1600; ++i)
        if (pcm[i] != 0.f) return pcm;
    return nullptr;
}
#endif
EMSCRIPTEN_KEEPALIVE void phos_mute(int muted) { game->mute_audio(muted != 0); }

EMSCRIPTEN_KEEPALIVE const char* phos_observe() {
    result = game->observe();
    return result.c_str();
}

EMSCRIPTEN_KEEPALIVE void phos_key(const char* name, int down) {
    game->input().set_key(name, down != 0);
}

EMSCRIPTEN_KEEPALIVE void phos_pointer(double x, double y, double dx, double dy, double wheel) {
    auto& p = game->input().pointer;
    p.x = x;
    p.y = y;
    p.dx += dx;
    p.dy += dy;
    p.wheel += wheel;
    p.inside = x >= 0 && y >= 0 && x < phos::kContentW && y < phos::kContentH;
}

EMSCRIPTEN_KEEPALIVE void phos_pause(int paused) {
    game->pause_audio(paused != 0);
    if (paused) game->input().suspend();
}

EMSCRIPTEN_KEEPALIVE const unsigned char* phos_frame(int steps) {
    for (int i = 0; i < steps; ++i) if (!game->step()) return nullptr;
    return game->render_into(image, cell) ? image.rgba.data() : nullptr;
}
}
