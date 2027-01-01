#include "api/audio_api.hpp"

#include "api/host_api.hpp"
#include "api/lua_value.hpp"
#include "storage/cart_files.hpp"
#include "core/audio.hpp"

#include <sol/sol.hpp>

#include <algorithm>
#include <cmath>
#include <sstream>
#include <string>
#include <vector>

namespace phos {

namespace {

/// 从 Lua 选项表读取合成音参数（未提供字段沿用 base）
ToneSpec tone_from_table(const sol::object& obj, ToneSpec base) {
    if (!obj.is<sol::table>()) return base;
    sol::table t = obj.as<sol::table>();

    sol::object wave = t["wave"];
    if (wave.is<std::string>()) base.wave = wave_from_name(wave.as<std::string>());

    base.freq = static_cast<float>(api::read_number(t, "freq", base.freq));
    base.freq_end = static_cast<float>(api::read_number(t, "sweep", base.freq_end));
    base.dur = static_cast<float>(api::read_number(t, "dur", base.dur));
    base.volume = static_cast<float>(api::read_number(t, "volume", base.volume));
    base.pan = static_cast<float>(std::clamp(api::read_number(t, "pan", base.pan), -1., 1.));
    base.attack = static_cast<float>(api::read_number(t, "attack", base.attack));
    base.release = static_cast<float>(api::read_number(t, "release", base.release));
    // 池满时的抢占权重：钳到卡带可用范围（kPriorityMin..kPriorityMax），越界不报错
    const double priority = api::read_number(t, "priority", static_cast<double>(base.priority));
    base.priority =
        static_cast<int>(std::clamp(priority, 0.0, static_cast<double>(kPriorityMax)));
    return base;
}

/// 频率 / 时长来自脚本：NaN、无穷、越界值先归一到合理区间，免得把坏值送进合成器
float clamp_tone_freq(float v) {
    if (!std::isfinite(v) || v < 0.0f) return 0.0f;
    return v > 20000.0f ? 20000.0f : v;
}
float clamp_tone_dur(float v) {
    if (!std::isfinite(v) || v < 0.0f) return 0.0f;
    return v > 60.0f ? 60.0f : v;
}

/// 谱面：支持表（{"E4","-","G4"}）或空格分隔字符串（"E4 - G4 -"）
std::vector<std::string> step_list(const sol::object& obj) {
    std::vector<std::string> out;
    if (obj.is<std::string>()) {
        std::istringstream stream(obj.as<std::string>());
        std::string token;
        while (stream >> token) out.push_back(token);
        return out;
    }
    if (!obj.is<sol::table>()) return out;
    sol::table t = obj.as<sol::table>();
    for (size_t i = 1; i <= t.size(); ++i) {
        sol::object v = t[i];
        out.push_back(v.is<std::string>() ? v.as<std::string>() : std::string("-"));
    }
    return out;
}

/// 轨道：可直接给谱面（字符串/表），也可给带音色的表
/// { wave="triangle", volume=0.7, attack=0.01, release=0.2, steps="E2 - - -" }
TuneTrack track_from_object(const std::string& name, const sol::object& obj) {
    TuneTrack track;
    track.name = name;

    if (obj.is<sol::table>()) {
        sol::table spec = obj.as<sol::table>();
        if (sol::object steps = spec["steps"]; steps.get_type() != sol::type::nil) {
            track.steps = step_list(steps);
            if (sol::object wave = spec["wave"]; wave.is<std::string>()) {
                track.wave = wave_from_name(wave.as<std::string>());
                track.custom_wave = true;
            }
            auto number = [&spec](const char* key, float fallback) {
                sol::object v = spec[key];
                if (v.is<double>() || v.is<int>()) return v.as<float>();
                return fallback;
            };
            track.volume = number("volume", track.volume);
            track.attack = number("attack", track.attack);
            track.release = number("release", track.release);
            return track;
        }
    }
    track.steps = step_list(obj);  // 简写：整表/字符串即谱面
    return track;
}

TunePattern pattern_from_table(const std::string& name, const sol::table& tracks) {
    TunePattern pattern;
    pattern.name = name;
    for (auto& kv : tracks) {
        if (!kv.first.is<std::string>()) continue;
        TuneTrack track = track_from_object(kv.first.as<std::string>(), kv.second);
        if (!track.steps.empty()) pattern.tracks.push_back(std::move(track));
    }
    return pattern;
}

/// Lua 音乐表 → Tune：支持曲式（patterns + order），也兼容单乐段（tracks）
Tune tune_from_table(const sol::table& t) {
    Tune tune;

    sol::object bpm = t["bpm"];
    if (bpm.is<double>() || bpm.is<int>()) tune.bpm = bpm.as<float>();
    sol::object wave = t["wave"];
    if (wave.is<std::string>()) tune.wave = wave_from_name(wave.as<std::string>());
    sol::object loop = t["loop"];
    if (loop.is<bool>()) tune.loop = loop.as<bool>();

    sol::object patterns = t["patterns"];
    if (patterns.is<sol::table>()) {
        for (auto& kv : patterns.as<sol::table>()) {
            if (!kv.first.is<std::string>() || !kv.second.is<sol::table>()) continue;
            tune.patterns.push_back(
                pattern_from_table(kv.first.as<std::string>(), kv.second.as<sol::table>()));
        }
    } else if (sol::object tracks = t["tracks"]; tracks.is<sol::table>()) {
        // 单乐段简写：自动包装为乐段 "A" 并只播放一次
        tune.patterns.push_back(pattern_from_table("A", tracks.as<sol::table>()));
        tune.order.push_back("A");
    }

    sol::object order = t["order"];
    if (order.is<sol::table>()) {
        sol::table ot = order.as<sol::table>();
        for (size_t i = 1; i <= ot.size(); ++i) {
            sol::object v = ot[i];
            if (v.is<std::string>()) tune.order.push_back(v.as<std::string>());
        }
    } else if (tune.order.empty()) {
        // 未给 order：按声明顺序各播放一遍
        for (const auto& pattern : tune.patterns) tune.order.push_back(pattern.name);
    }
    return tune;
}

} // namespace

void register_audio_api(sol::state& lua, HostContext& host) {
    sol::table phos = lua["phos"];
    sol::table audio = phos.create_named("audio");

    audio["available"] = [&host]() { return host.audio && host.audio->active(); };

    // 音量：主 / 音乐 / 音效 / UI 四路，均为「传参即设置、返回当前值」
    audio["volume"] = [&host](sol::object value) -> float {
        if (!host.audio) return 0.0f;
        if (value.is<double>() || value.is<int>())
            host.audio->set_master_volume(value.as<float>(), Audio::VolumeSource::script);
        return host.audio->master_volume();
    };
    audio["music_volume"] = [&host](sol::object value) -> float {
        if (!host.audio) return 0.0f;
        if (value.is<double>() || value.is<int>())
            host.audio->set_music_volume(value.as<float>(), Audio::VolumeSource::script);
        return host.audio->music_volume();
    };
    audio["sfx_volume"] = [&host](sol::object value) -> float {
        if (!host.audio) return 0.0f;
        if (value.is<double>() || value.is<int>())
            host.audio->set_sfx_volume(value.as<float>(), Audio::VolumeSource::script);
        return host.audio->sfx_volume();
    };

    audio["ui_volume"] = [&host](sol::object value) -> float {
        if (!host.audio) return 0.0f;
        if (value.is<double>() || value.is<int>())
            host.audio->set_ui_volume(value.as<float>(), Audio::VolumeSource::script);
        return host.audio->ui_volume();
    };

    // 基础合成音：beep(freq, dur [, opts])
    audio["beep"] = [&host](float freq, float dur, sol::object opts) {
        if (!host.audio) return;
        ToneSpec spec;
        spec.freq = freq;
        spec.dur = dur;
        spec = tone_from_table(opts, spec);
        spec.freq = clamp_tone_freq(spec.freq);  // opts 也可能覆盖，最后统一钳一次
        spec.dur = clamp_tone_dur(spec.dur);
        host.audio->play_tone(spec);
    };

    // 音符：note("C4" [, opts]) —— 音名写法见文档
    audio["note"] = [&host](const std::string& name, sol::object opts) {
        if (!host.audio) return;
        ToneSpec spec;
        spec.dur = 0.25f;
        spec = tone_from_table(opts, spec);
        spec.freq = clamp_tone_freq(spec.freq);
        spec.dur = clamp_tone_dur(spec.dur);
        host.audio->play_note(name, spec);
    };

    // 打击乐：perc("K" | "S" | "H")
    audio["perc"] = [&host](const std::string& token) {
        if (!host.audio || token.empty()) return;
        host.audio->play_percussion(token[0]);
    };

    // 音乐：music({ bpm=, wave=, loop=, tracks={ lead={...}, bass={...} } })
    audio["music"] = [&host](sol::table tune) {
        if (!host.audio) return;
        host.audio->play_tune(tune_from_table(tune));
    };
    audio["stop_music"] = [&host]() {
        if (host.audio) host.audio->stop_music();
    };

    // 音乐状态查询：一次性取当前曲子的可用信息（agent/UI 不用拼多个调用）
    audio["music_state"] = [&host](sol::this_state ts) -> sol::table {
        sol::table out = sol::state_view(ts).create_table();
        if (!host.audio) return out;
        out["playing"] = host.audio->music_on();
        out["section"] = host.audio->music_section();
        out["section_index"] = host.audio->music_section_index();
        out["section_count"] = host.audio->music_section_count();
        out["loop"] = host.audio->music_loop();
        return out;
    };
    // 音乐 ducking：level 0..1（目标倍率），seconds 保持秒数；非有限值按取消/默认处理
    audio["duck"] = [&host](sol::object level, sol::object seconds) {
        if (!host.audio) return;
        double target = level.is<double>() ? level.as<double>() : 1.0;
        double hold = seconds.is<double>() ? seconds.as<double>() : 0.0;
        if (!std::isfinite(target)) target = 1.0;
        if (!std::isfinite(hold)) hold = 0.0;
        target = std::clamp(target, 0.0, 1.0);
        hold = std::clamp(hold, 0.0, 3600.0);
        host.audio->duck(static_cast<float>(target), static_cast<float>(hold));
    };
    audio["paused"] = [&host](sol::object value) -> bool {
        if (!host.audio) return false;
        if (value.is<bool>()) host.audio->set_paused(value.as<bool>());
        return host.audio->paused();
    };
    audio["stop_all"] = [&host]() {
        if (host.audio) host.audio->stop_all();
    };

    // 采样：sample("assets/hit.wav") → 句柄（0 表示失败），数据来自卡带包
    audio["sample"] = [&host](const std::string& path) -> int {
        if (!host.audio || !host.cart_files) return 0;
        if (int cached = host.audio->cart_sample(path)) return cached;
        auto bytes = host.cart_files->read(path);
        if (!bytes) return 0;
        return host.audio->load_sample(path, *bytes, true);
    };
    audio["play_sample"] = [&host](int handle, sol::object opts) {
        if (!host.audio || !host.audio->owns_cart_sample(handle)) return;
        float volume = 0.8f, pan = 0, pitch = 1;
        bool loop = false;
        int priority = kPriorityMin;
        if (opts.is<sol::table>()) {
            sol::table t = opts.as<sol::table>();
            volume = static_cast<float>(std::clamp(api::read_number(t, "volume", .8), 0., 1.));
            pan = static_cast<float>(std::clamp(api::read_number(t, "pan", 0), -1., 1.));
            pitch = static_cast<float>(std::clamp(api::read_number(t, "pitch", 1), .25, 4.));
            sol::object l = t["loop"];
            if (l.is<bool>()) loop = l.as<bool>();
            const double raw_priority =
                api::read_number(t, "priority", static_cast<double>(kPriorityMin));
            priority =
                static_cast<int>(std::clamp(raw_priority, 0.0, static_cast<double>(kPriorityMax)));
        }
        host.audio->play_sample(handle, volume, loop, priority, AudioBus::sfx, pan, pitch);
    };
    audio["stop_sample"] = [&host](int handle) {
        if (host.audio && host.audio->owns_cart_sample(handle)) host.audio->stop_sample(handle);
    };
}

} // namespace phos
