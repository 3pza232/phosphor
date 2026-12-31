#include "engine/runtime.hpp"
#include "core/defaults.hpp"

#include <android/bitmap.h>
#include <jni.h>

#include <memory>
#include <stdexcept>
#include <string>

namespace {
static_assert(phos::kContentW == 80 && phos::kContentH == 45 && phos::kLogicFps == 60);

struct Session {
    const int cell;
    phos::Runtime game;

    Session(const std::string& root, bool english, int pixels)
        : cell(pixels), game(root + "/saves", {root + "/font.ttf", root + "/font-cn.otf"},
               english ? "en" : "zh", {true, false, cell}) {}
};

// 只在绘制期间借用 Java 位图。光栅化失败或抛出异常时也必须交还锁。
struct BitmapLock {
    JNIEnv* env;
    jobject bitmap;
    void* data = nullptr;

    BitmapLock(JNIEnv* env, jobject bitmap) : env(env), bitmap(bitmap) {
        if (AndroidBitmap_lockPixels(env, bitmap, &data) != ANDROID_BITMAP_RESULT_SUCCESS)
            throw std::runtime_error("Cannot lock Android display buffer");
    }
    BitmapLock(const BitmapLock&) = delete;
    BitmapLock& operator=(const BitmapLock&) = delete;
    ~BitmapLock() { AndroidBitmap_unlockPixels(env, bitmap); }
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
    JNIEnv* env, jclass, jstring path, jboolean english, jint pixels) {
    try {
        if (pixels < 4 || pixels > 32) throw std::runtime_error("Invalid resolution");
        const auto root = string_arg(env, path);
        auto state = std::make_unique<Session>(root, english, pixels);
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
    if (paused) game.input().suspend();
    game.mute_audio(mute);
    game.pause_audio(paused);
}

JNIEXPORT void JNICALL Java_org_phosphor_player_GameActivity_tick(
    JNIEnv* env, jclass, jlong id, jint steps, jobject bitmap) {
    try {
        auto& state = session(id);
        for (int i = 0; i < steps; ++i)
            if (!state.game.step()) throw std::runtime_error(state.game.error());
        const unsigned cell = state.cell;
        AndroidBitmapInfo info{};
        if (AndroidBitmap_getInfo(env, bitmap, &info) != ANDROID_BITMAP_RESULT_SUCCESS ||
            info.format != ANDROID_BITMAP_FORMAT_RGBA_8888 || info.width != phos::kContentW * cell ||
            info.height != phos::kContentH * cell || info.stride < info.width * 4)
            throw std::runtime_error("Invalid Android display buffer");
        BitmapLock lock(env, bitmap);
        phos::RgbaBuffer pixels{static_cast<unsigned char*>(lock.data),
                                size_t(info.stride) * info.height, info.stride};
        if (!state.game.render_into(pixels, cell)) throw std::runtime_error(state.game.error());
    } catch (const std::exception& e) {
        if (!env->ExceptionCheck())
            env->ThrowNew(env->FindClass("java/lang/IllegalStateException"), e.what());
    }
}
}
