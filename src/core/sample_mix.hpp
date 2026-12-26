#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>

namespace phos::audio_mix {

struct Stereo {
    float left, right;
};

// 立体声平衡。居中保留原始增益，保证旧卡带音量不变。
inline Stereo balance(float pan) {
    pan = std::isfinite(pan) ? std::clamp(pan, -1.f, 1.f) : 0.f;
    return {1 - std::max(0.f, pan), 1 + std::min(0.f, pan)};
}

// 交错双声道线性插值，循环跨过末尾时保留小数相位。
inline bool next(const float* pcm, size_t frames, bool loop, double& cursor,
                 float pitch, Stereo& output) {
    if (frames == 0) return false;
    if (cursor >= frames) {
        if (!loop) return false;
        cursor = std::fmod(cursor, double(frames));
    }
    const size_t i = static_cast<size_t>(cursor);
    const float weight = static_cast<float>(cursor - i);
    const size_t j = i + 1 < frames ? i + 1 : (loop ? 0 : i);
    auto sample = [&](size_t ch) {
        float a = pcm[2 * i + ch];
        return a + weight * (pcm[2 * j + ch] - a);
    };
    output = {sample(0), sample(1)};
    cursor += pitch;
    return true;
}

} // namespace phos::audio_mix
