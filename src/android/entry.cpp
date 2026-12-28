#include "engine/runtime.hpp"
#include "core/defaults.hpp"

#include <android/bitmap.h>
#include <jni.h>

#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>

namespace {
constexpr int cell = 8;
static_assert(phos::kContentW * cell == 640 && phos::kContentH * cell == 360 && phos::kLogicFps == 60);

struct Session {
    phos::Runtime game;
    phos::ScreenImage frame;

    Session(const std::string& root, bool english)
        : game(root + "/saves", {root + "/font.ttf", root + "/font-cn.otf"},
               english ? "en" : "zh", {true, false, cell}) {}
};

Session& session(jlong id) { return *reinterpret_cast<Session*>(id); }

std::string string_arg(JNIEnv* env, jstring value) {
    const char* text = env->GetStringUTFChars(value, nullptr);
    if (!text) return {};
    std::string result(text);
    env->ReleaseStringUTFChars(value, text);
    return result;
}
} // namespace

extern "C" {
JNIEXPORT jlong JNICALL Java_org_phosphor_player_GameActivity_create(
    JNIEnv* env, jclass, jstring path, jboolean english) {
    try {
        const auto root = string_arg(env, path);
        auto state = std::make_unique<Session>(root, english);
        if (!state->game.load(root + "/game.phos")) {
            env->ThrowNew(env->FindClass("java/lang/IllegalStateException"), state->game.error().c_str());
            return 0;
        }
        return reinterpret_cast<jlong>(state.release());
    } catch (const std::exception& e) {
        env->ThrowNew(env->FindClass("java/lang/IllegalStateException"), e.what());
        return 0;
    }
}

JNIEXPORT void JNICALL Java_org_phosphor_player_GameActivity_destroy(JNIEnv*, jclass, jlong id) {
    delete reinterpret_cast<Session*>(id);
}

JNIEXPORT void JNICALL Java_org_phosphor_player_GameActivity_key(
    JNIEnv* env, jclass, jlong id, jstring name, jboolean down) {
    session(id).game.input().set_key(string_arg(env, name), down);
}

JNIEXPORT void JNICALL Java_org_phosphor_player_GameActivity_pointer(
    JNIEnv*, jclass, jlong id, jfloat x, jfloat y, jfloat wheel) {
    auto& p = session(id).game.input().pointer;
    if (p.inside) {
        p.dx += x - p.x;
        p.dy += y - p.y;
    }
    p.x = x;
    p.y = y;
    p.wheel += wheel;
    p.inside = x >= 0 && y >= 0 && x < phos::kContentW && y < phos::kContentH;
}

JNIEXPORT void JNICALL Java_org_phosphor_player_GameActivity_suspend(
    JNIEnv*, jclass, jlong id, jboolean paused, jboolean mute) {
    auto& game = session(id).game;
    if (paused) {
        game.input().release_all();
        game.input().next_frame();
    }
    game.pause_audio(paused || mute);
}

JNIEXPORT void JNICALL Java_org_phosphor_player_GameActivity_tick(
    JNIEnv* env, jclass, jlong id, jint steps, jobject bitmap) {
    try {
        auto& state = session(id);
        for (int i = 0; i < steps; ++i)
            if (!state.game.step()) throw std::runtime_error(state.game.error());
        auto& image = state.frame;
        if (!state.game.render_into(image, cell)) throw std::runtime_error(state.game.error());
        AndroidBitmapInfo info{};
        void* data = nullptr;
        if (AndroidBitmap_getInfo(env, bitmap, &info) != ANDROID_BITMAP_RESULT_SUCCESS ||
            info.format != ANDROID_BITMAP_FORMAT_RGBA_8888 || int(info.width) != image.width ||
            int(info.height) != image.height || info.stride < info.width * 4 ||
            AndroidBitmap_lockPixels(env, bitmap, &data) != ANDROID_BITMAP_RESULT_SUCCESS)
            throw std::runtime_error("Invalid Android display buffer");
        for (unsigned y = 0; y < info.height; ++y)
            std::memcpy(static_cast<unsigned char*>(data) + y * info.stride,
                        image.rgba.data() + y * info.width * 4, info.width * 4);
        AndroidBitmap_unlockPixels(env, bitmap);
    } catch (const std::exception& e) {
        env->ThrowNew(env->FindClass("java/lang/IllegalStateException"), e.what());
    }
}
}
