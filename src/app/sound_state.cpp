#include "app/sound_state.hpp"

#include "core/audio.hpp"
#include "core/defaults.hpp"
#include "pack/content_library.hpp"

#include "storage/cart_files.hpp"

#include <string>

namespace phos {

namespace {

/// 主机事件音的声部优先级：错误反馈最高；确认/插拔/开机次之；按键音是氛围级。
/// 池被卡带音效压满时，至少不会把"操作失败"这种关键反馈丢掉
int host_event_priority(const std::string& event) {
    if (event == "error") return kPriorityCritical;
    if (event == "confirm" || event == "insert" || event == "eject" || event == "boot")
        return kPrioritySfx;
    return kPriorityMin;
}

} // namespace

void SoundState::play_event(const std::string& event, const ContentLibrary& packs,
                            Audio& audio) {
    if (packs.sounds.empty()) return;
    const SoundPack& pack = packs.sounds[static_cast<size_t>(packs.sound_index)];
    const int priority = host_event_priority(event);

    if (auto it = pack.files.find(event); it != pack.files.end()) {
        const int handle = sample_handle_for(pack, event, it->second, audio);
        if (handle > 0) {
            audio.play_sample(handle, 0.9f, false, priority, AudioBus::ui);
            return;
        }
    }
    if (auto tone = pack.tones.find(event); tone != pack.tones.end()) {
        ToneSpec spec = tone->second;
        if (spec.priority < priority) spec.priority = priority;
        audio.play_tone(spec, AudioBus::ui);
    }
}

int SoundState::sample_handle_for(const SoundPack& pack, const std::string& event,
                                  const std::string& path, Audio& audio) {
    const std::string key = pack.id + ":" + event;
    if (auto it = cache_.find(key); it != cache_.end()) return it->second;

    int handle = 0;
    // 主机音效属于独立的包，卡带架没有挂载游戏时也必须能读取。
    const auto files = CartFiles::open(pack.dir);
    if (const auto bytes = files.read(path); bytes && bytes->size() <= kMaxAssetBytes)
        handle = audio.load_sample("ui/" + key, *bytes);
    cache_[key] = handle;
    return handle;
}

// 余电：慢速双声部，留出整小节静默给按键与插拔声。
void SoundState::play_shelf(Audio& audio) {
    Tune tune;
    tune.bpm = 60;
    tune.wave = Wave::sine;
    tune.order = {"A", "B", "C", "D", "A", "C", "B", "D"};
    auto bar = [&](const char* name, const char* bass, const char* note, const char* echo) {
        TuneTrack low, high;
        low.name = "bass";
        low.volume = .23f;
        low.attack = .32f;
        low.release = .7f;
        low.steps = {bass, "=", "=", "=", "=", "=", "=", "=", "=", "=", "-", "-", "-", "-", "-", "-"};
        high.name = "lead";
        high.volume = .17f;
        high.attack = .04f;
        high.release = .55f;
        high.steps = {"-", "-", "-", "-", "-", "-", note, "=", "=", "-", "-", echo, "=", "-", "-", "-"};
        tune.patterns.push_back({name, {low, high}});
    };
    bar("A", "D3", "A4", "E4");
    bar("B", "F3", "C4", "G4");
    bar("C", "A2", "E4", "D4");
    bar("D", "-", "-", "-");
    audio.play_tune(tune);
}

void SoundState::apply_music_volume(Audio& audio, int percent) {
    audio.set_music_volume(static_cast<float>(percent) / 100.0f);
}

void SoundState::apply_sfx_volume(Audio& audio, int percent) {
    audio.set_sfx_volume(static_cast<float>(percent) / 100.0f);
    audio.set_ui_volume(static_cast<float>(percent) / 100.0f);
}

void SoundState::apply_volumes(Audio& audio, int music_percent, int sfx_percent) {
    apply_music_volume(audio, music_percent);
    apply_sfx_volume(audio, sfx_percent);
}

} // namespace phos
