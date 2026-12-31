#include "core/audio.hpp"
#include <climits>
#include "core/sample_mix.hpp"

#include "core/log.hpp"

#define MINIAUDIO_IMPLEMENTATION
#include <miniaudio.h>

#include <algorithm>
#include <cmath>
#include <cstring>

namespace phos {

namespace {

constexpr int kMaxVoices = 48;
/// 抢占用的**尾巴槽**：被抢占的声部要 ~6ms 淡出，这期间仍占原槽，新声部因此需要额外槽位。
/// 只在池满→抢占时使用；池未满时的并发上限仍是 kMaxVoices（未竞争行为不变）
constexpr int kPreemptTails = 8;
constexpr size_t kMaxSamples = 128;
constexpr float kTwoPi = 6.2831853f;
constexpr float kMusicNoteVolume = 0.22f;  // 音序器单音音量（多轨叠加后的基准）
constexpr int kSemitoneA4 = 69;
constexpr float kFreqA4 = 440.0f;

/// 音量夹到 0..1；非有限值（NaN / ±inf）当 0 处理。
/// `std::clamp` 遇到 NaN 会**原样返回**，一个坏音量会污染整条混音，所以统一走这里
float clamp01(float v) { return std::isfinite(v) ? std::clamp(v, 0.0f, 1.0f) : 0.0f; }

/// 优先级夹到卡带可用范围（kPriorityMusic 之类的内部档位不从卡带路径进入）
int clamp_priority(int p) {
    return p < kPriorityMin ? kPriorityMin : (p > kPriorityMax ? kPriorityMax : p);
}

/// 增益斜坡时长：暂停淡出、恢复淡入、master 音量突变、声部停止淡出共用这一段。
/// 6ms 足够盖住硬切的爆音，又短到听不出"渐弱"（取 5~8ms 区间中值）
constexpr float kFadeSeconds = 0.006f;

/// 线性斜坡的一步：把 value 向 target 推 min(step, |delta|)，返回推进后的值。
/// 所有淡入淡出共用这一份——每条路径各写一套衰减，迟早有一条忘了夹到目标值
float ramp_toward(float& value, float target, float step) {
    if (value < target) value = (target - value <= step) ? target : value + step;
    else if (value > target) value = (value - target <= step) ? target : value - step;
    return value;
}

/// 半音相对 A4 的频率
float semitone_freq(int midi_note) {
    return kFreqA4 * std::pow(2.0f, static_cast<float>(midi_note - kSemitoneA4) / 12.0f);
}

int note_name_to_midi(const std::string& note) {
    if (note.size() < 2) return -1;
    static const int kBase[] = {9, 11, 0, 2, 4, 5, 7};  // A B C D E F G
    char letter = note[0];
    int index = -1;
    switch (letter) {
        case 'C': case 'c': index = 2; break;
        case 'D': case 'd': index = 3; break;
        case 'E': case 'e': index = 4; break;
        case 'F': case 'f': index = 5; break;
        case 'G': case 'g': index = 6; break;
        case 'A': case 'a': index = 0; break;
        case 'B': case 'b': index = 1; break;
        default: return -1;
    }
    int semitone = kBase[index];
    size_t pos = 1;
    if (note[pos] == '#') {
        ++semitone;
        ++pos;
    } else if (note[pos] == 'b') {
        --semitone;
        ++pos;
    }
    if (pos >= note.size()) return -1;
    int octave = 0;
    for (; pos < note.size(); ++pos) {
        if (note[pos] < '0' || note[pos] > '9') return -1;
        octave = octave * 10 + (note[pos] - '0');
    }
    // MIDI: C4 = 60 → 八度 4 的 C
    return (octave + 1) * 12 + semitone;
}

} // namespace

float note_to_freq(const std::string& note) {
    const int midi = note_name_to_midi(note);
    if (midi < 0 || midi > 127) return 0.0f;
    return semitone_freq(midi);
}

Wave wave_from_name(const std::string& name) {
    if (name == "sine") return Wave::sine;
    if (name == "triangle") return Wave::triangle;
    if (name == "saw") return Wave::saw;
    if (name == "noise") return Wave::noise;
    return Wave::square;
}

bool percussion_spec(char token, ToneSpec& out) {
    switch (token) {
        case 'K':  // 底鼓：低频下扫
            out.wave = Wave::sine;
            out.freq = 120.0f;
            out.freq_end = 45.0f;
            out.dur = 0.14f;
            out.volume = 0.55f;
            out.release = 0.10f;
            return true;
        case 'S':  // 军鼓：噪声短促
            out.wave = Wave::noise;
            out.dur = 0.12f;
            out.volume = 0.35f;
            out.release = 0.09f;
            return true;
        case 'H':  // 踩镲：极短噪声
            out.wave = Wave::noise;
            out.dur = 0.04f;
            out.volume = 0.20f;
            out.release = 0.03f;
            return true;
        default:
            return false;
    }
}

// ---------------------------------------------------------------- 内部结构

struct Audio::Sample {
    std::vector<float> pcm;  // 交错立体声
    uint64_t frames = 0;
    std::atomic<bool> retired{false};
};

struct Audio::Voice {
    bool active = false;
    bool is_sample = false;
    AudioBus bus = AudioBus::sfx;  // 归属总线（音乐/音效/UI 音量独立）

    // 合成
    Wave wave = Wave::square;
    float phase = 0.0f;
    float phase_inc = 0.0f;
    float freq = 440.0f;
    float freq_end = 0.0f;
    float t = 0.0f;
    float dur = 0.1f;
    float attack = 0.004f;
    float release = 0.05f;
    float volume = 0.3f;
    uint32_t noise_state = 0x1234567u;

    // 采样
    std::shared_ptr<const Sample> sample;
    double pos = 0;
    audio_mix::Stereo balance{1, 1};
    float pitch = 1;
    bool loop = false;
    int sample_handle = 0;

    // 停止淡出（音频线程独占）：> 0 时每样本把 stop_fade 往 0 推，归零即失活，
    // 于是 stop_all / stop_sample（以及池满时的抢占）不会把正在响的波形瞬间切断。
    // stop_fade_step = 0 表示没有停止在进行（正常播放）
    float stop_fade = 1.0f;
    float stop_fade_step = 0.0f;

    // 触发优先级（池满时的抢占权重）。音乐声部固定 kPriorityMusic 且不会被抢
    int priority = kPriorityMin;
};

// ---------------------------------------------------------------- 生命周期

Audio::Audio() = default;
Audio::~Audio() { shutdown(); }

bool Audio::init(std::string& err) {
    if (active_) return true;
    context_ = std::make_unique<ma_context>();
    if (ma_context_init(nullptr, 0, nullptr, context_.get()) != MA_SUCCESS) {
        context_.reset();
        err = "audio context init failed";
        return false;
    }

    device_ = std::make_unique<ma_device>();
    ma_device_config config = ma_device_config_init(ma_device_type_playback);
    config.playback.pDeviceID = nullptr;
    config.playback.format = ma_format_f32;
    config.playback.channels = 2;
    config.sampleRate = 0;  // 设备原生采样率
    config.dataCallback = &Audio::data_callback;
    config.pUserData = this;

    if (ma_device_init(context_.get(), &config, device_.get()) != MA_SUCCESS) {
        device_.reset();
        ma_context_uninit(context_.get());  // 上下文已初始化成功，失败退出前要收尾（否则整会话泄漏）
        context_.reset();
        err = "audio device init failed";
        return false;
    }
    sample_rate_ = static_cast<int>(device_->sampleRate);
    if (sample_rate_ <= 0) sample_rate_ = 48000;
    prepare_mixer();
    if (ma_device_start(device_.get()) != MA_SUCCESS) {
        shutdown();  // 已分配声部池，重试时不能再追加一组
        err = "audio device start failed";
        return false;
    }
    active_ = true;
    return true;
}

#ifdef __EMSCRIPTEN__
void Audio::init_pull() {
    if (active_) return;
    sample_rate_ = 48000;
    prepare_mixer();
    active_ = true;
}
#endif

void Audio::prepare_mixer() {
    // 默认静音的宿主从零增益启动，首个回调不能漏出卡带初始化时的声音。
    // 都在设备启动前写好（音频线程此刻还没起，之后只由音频线程读写）
    out_gain_ = out_target_ = host_muted_.load() ? 0.f : master_volume_.load();
    fade_step_ = 1.0f / (kFadeSeconds * static_cast<float>(sample_rate_));

    voices_.reserve(kMaxVoices + kPreemptTails);
    for (int i = 0; i < kMaxVoices + kPreemptTails; ++i)
        voices_.push_back(std::make_unique<Voice>());
    samples_.reserve(kMaxSamples);
}

void Audio::shutdown() {
    if (device_) {
        // 这里会等音频回调收尾：日志停在这行说明设备后端没把回调线程放开
        log::info("audio: stopping device");
        ma_device_uninit(device_.get());
        device_.reset();
        log::info("audio: device stopped");
    }
    if (context_) {
        ma_context_uninit(context_.get());
        context_.reset();
    }
    voices_.clear();
    samples_.clear();
    for (auto& request : queue_) request = Request{};
    queue_head_ = queue_tail_ = 0;
    // 设备线程已退出，可以同步清除音序器及跨线程查询状态。保留用户音量。
    Request stop;
    stop.kind = Request::Kind::stop_all;
    apply(stop);
    order_names_.clear();
    music_loop_ = false;
    order_index_ = 0;
    active_voices_ = 0;
    dropped_ = 0;
    host_paused_ = false;
    reset_session();
    duck_seen_seq_ = duck_seq_.load();
    duck_gain_ = duck_start_ = duck_target_ = 1.f;
    duck_step_ = out_step_ = 0;
    duck_frames_left_ = 0;
    active_ = false;
}

void Audio::Volume::set(float value, VolumeSource source) {
    if (!std::isfinite(value)) return;
    value = std::clamp(value, 0.0f, 1.0f);
    if (source == VolumeSource::host) host = value;
    current.store(value);
}

void Audio::set_master_volume(float volume, VolumeSource source) {
    master_volume_.set(volume, source);
}

void Audio::set_music_volume(float volume, VolumeSource source) {
    music_volume_.set(volume, source);
}

void Audio::set_sfx_volume(float volume, VolumeSource source) {
    sfx_volume_.set(volume, source);
}

void Audio::set_ui_volume(float volume, VolumeSource source) {
    ui_volume_.set(volume, source);
}

void Audio::set_paused(bool paused, PauseSource source) {
    // 只有主线程修改请求。场景状态逐帧同步，未变化时不向音频线程重复发布。
    const auto mask = static_cast<uint8_t>(source);
    const auto before = paused_.load();
    const uint8_t after = paused ? before | mask : before & ~mask;
    if (before != after) paused_.store(after);
}

void Audio::reset_session() {
    for (auto* volume : {&master_volume_, &music_volume_, &sfx_volume_, &ui_volume_})
        volume->current.store(volume->host);
    paused_.store(0);
}

void Audio::duck(float level, float seconds) {
    duck_level_.store(std::clamp(level, 0.0f, 1.0f));
    duck_seconds_.store(seconds);
    duck_seq_.fetch_add(1);
}

int TunePattern::rows() const {
    int count = 0;
    for (const auto& track : tracks)
        count = std::max(count, static_cast<int>(track.steps.size()));
    return count;
}

// ---------------------------------------------------------------- 播放接口

bool Audio::push(Request&& request) {
    if (!active_) return false;  // 无设备：不积压请求
    const size_t head = queue_head_.load(std::memory_order_relaxed);
    const size_t tail = queue_tail_.load(std::memory_order_acquire);
    // 末两格依次留给停乐和全停。此后不接纳普通请求，所以重复的停止可合并，
    // 满队列的最后一项必为全停。保持原 FIFO 顺序，无需在回调线程加锁。
    const size_t used = head - tail;
    if (request.kind == Request::Kind::stop_all) {
        if (used >= kRequestQueue) return true;
    } else if (request.kind == Request::Kind::silence_music) {
        if (used >= kRequestQueue - 1) return true;
    } else if (used >= kRequestQueue - 2) {
        ++dropped_;  // 队列满：宁可少一声，也不阻塞游戏循环
        return false;
    }
    queue_[head % kRequestQueue] = std::move(request);
    queue_head_.store(head + 1, std::memory_order_release);
    return true;
}

/// 给声部挂上停止淡出（stop_all / stop_sample 的共同落点）。已在淡出的不重复挂：
/// 每次 stop 都把剩余增益重置回 1 会让"连点 stop"变成永远淡不完
void Audio::start_voice_stop(Voice& voice) {
    if (!voice.active || voice.stop_fade_step > 0.0f) return;
    voice.stop_fade_step = fade_step_;
}

Audio::Voice* Audio::reserve_voice(int priority) {
    // 先找空槽并数活跃声部：未占满时行为与旧实现完全一致（尾巴槽只在抢占时才用得上）
    Voice* slot = nullptr;
    int active = 0;
    for (auto& voice : voices_) {
        if (voice->active) {
            ++active;
            continue;
        }
        if (!slot) slot = voice.get();
    }
    if (!slot) {  // 尾巴槽也满了：丢弃（诊断可见，不阻塞音频线程）
        ++dropped_;
        return nullptr;
    }
    if (active < kMaxVoices) return slot;

    // 池满：只抢**非音乐、且没在淡出**的最低优先级声部。优先级必须严格更低才抢——
    // 同档之间不互相踩，触发顺序因此可预测；音乐声部永远不被抢（音乐连续优先）
    Voice* victim = nullptr;
    for (auto& voice : voices_) {
        if (!voice->active || voice->bus == AudioBus::music || voice->stop_fade_step > 0.0f) continue;
        if (voice->priority >= priority) continue;
        if (!victim || voice->priority < victim->priority) victim = voice.get();
    }
    if (!victim) {
        ++dropped_;  // 没有比自己更低的声部可抢：宁可少一声
        return nullptr;
    }
    start_voice_stop(*victim);  // 旧声部按 ~6ms 淡出，不硬切
    return slot;
}

/// 把音加进声部表。仅音频线程调用，因此不需要任何同步。
void Audio::spawn_voice(const ToneSpec& spec, AudioBus bus) {
    const int priority = bus == AudioBus::music ? kPriorityMusic : clamp_priority(spec.priority);
    Voice* voice = reserve_voice(priority);
    if (!voice) return;  // 已计 dropped：少一声也不卡音频线程

    voice->active = true;
    voice->is_sample = false;
    voice->bus = bus;
    voice->priority = priority;
    voice->wave = spec.wave;
    voice->freq = spec.freq;
    voice->freq_end = spec.freq_end;
    voice->dur = std::max(0.01f, spec.dur);
    voice->attack = std::max(0.0f, spec.attack);
    voice->release = std::max(0.01f, spec.release);
    voice->volume = clamp01(spec.volume);
    voice->balance = audio_mix::balance(spec.pan);
    voice->t = 0.0f;
    voice->phase = 0.0f;
    voice->sample = nullptr;
    voice->stop_fade = 1.0f;
    voice->stop_fade_step = 0.0f;
}

void Audio::spawn_voice_note(const std::string& note, const ToneSpec& base, AudioBus bus) {
    const float freq = note_to_freq(note);
    if (freq <= 0.0f) return;
    ToneSpec spec = base;
    spec.freq = freq;
    spec.freq_end = 0.0f;
    spawn_voice(spec, bus);
}

void Audio::play_tone(const ToneSpec& spec, AudioBus bus) {
    Request request;
    request.kind = Request::Kind::tone;
    request.spec = spec;
    request.bus = bus;
    push(std::move(request));
}

void Audio::play_note(const std::string& note, const ToneSpec& base) {
    Request request;
    request.kind = Request::Kind::note;
    request.note = note;
    request.spec = base;
    push(std::move(request));
}

void Audio::play_percussion(char token) {
    ToneSpec spec;
    if (percussion_spec(token, spec)) play_tone(spec);
}

void Audio::play_tune(const Tune& tune) {
    if (!active_) return;
    Request request;
    request.kind = Request::Kind::tune;
    request.tune = std::make_unique<Tune>(tune);
    // 入队成功才更新查询用的名字：队列满时主机侧不该报告一个没在播的曲子
    if (push(std::move(request))) {
        order_names_ = tune.order;
        music_loop_ = tune.loop;
    }
}

std::string Audio::music_section() const {
    if (!music_on_.load()) return {};
    const size_t index = order_index_.load();
    if (index >= order_names_.size()) return {};
    return order_names_[index];
}

void Audio::stop_music() {
    Request request;
    request.kind = Request::Kind::silence_music;
    push(std::move(request));
    order_names_.clear();  // 清查询用的名字：否则 music_section_count() 还报上一首的段数
    music_loop_ = false;
}

void Audio::stop_all() {
    Request request;
    request.kind = Request::Kind::stop_all;
    push(std::move(request));
    order_names_.clear();
    music_loop_ = false;
}

void Audio::apply(Request& request) {
    switch (request.kind) {
        case Request::Kind::tone:
            spawn_voice(request.spec, request.bus);
            break;
        case Request::Kind::note:
            spawn_voice_note(request.note, request.spec, request.bus);
            break;
        case Request::Kind::sample: {
            if (!request.sample || request.sample->retired.load()) break;
            const int priority = clamp_priority(request.priority);
            Voice* voice = reserve_voice(priority);
            if (!voice) break;  // 已计 dropped：池满且没有可抢目标
            voice->active = true;
            voice->is_sample = true;
            voice->bus = request.bus;  // 采样走请求指定的总线：不复位会继承上一支的标记
            voice->priority = priority;
            voice->sample = std::move(request.sample);
            voice->pos = 0;
            voice->loop = request.loop;
            voice->balance = audio_mix::balance(request.pan);
            voice->pitch = request.pitch;
            voice->volume = clamp01(request.volume);
            voice->sample_handle = request.handle;
            voice->stop_fade = 1.0f;
            voice->stop_fade_step = 0.0f;
            break;
        }
        case Request::Kind::stop_sample:
            for (auto& voice : voices_)
                if (voice->active && voice->is_sample && voice->sample_handle == request.handle)
                    start_voice_stop(*voice);  // 短淡出后再失活，不硬切波形
            break;
        case Request::Kind::stop_all:
            for (auto& voice : voices_) start_voice_stop(*voice);
            [[fallthrough]];
        case Request::Kind::silence_music:
            music_on_ = false;
            pattern_ = nullptr;
            step_ = 0;
            step_timer_ = 0.0f;
            tune_ = Tune{};
            break;
        case Request::Kind::tune:
            if (request.tune) {
                tune_ = std::move(*request.tune);
                order_index_ = 0;
                step_ = 0;
                step_timer_ = 0.0f;
                pattern_ = nullptr;
                music_on_ = advance_pattern();
            }
            break;
    }
}

void Audio::drain_requests() {
    size_t tail = queue_tail_.load(std::memory_order_relaxed);
    const size_t head = queue_head_.load(std::memory_order_acquire);
    while (tail != head) {
        Request& request = queue_[tail % kRequestQueue];
        apply(request);
        request.tune.reset();    // 取走持有的资源，槽位归零
        request.sample.reset();
        ++tail;
        queue_tail_.store(tail, std::memory_order_release);
    }
}

int Audio::cart_sample(const std::string& name) const {
    for (const auto& entry : samples_)
        if (entry.cart && entry.name == name) return entry.handle;
    return 0;
}

bool Audio::owns_cart_sample(int handle) const {
    for (const auto& entry : samples_)
        if (entry.cart && entry.handle == handle) return true;
    return false;
}

void Audio::release_cart_samples() {
    // 队列满时也能作废尚未开始播放的请求。旧声部在混音线程完成淡出。
    for (auto& entry : samples_)
        if (entry.cart) entry.sample->retired.store(true);
    samples_.erase(std::remove_if(samples_.begin(), samples_.end(),
        [](const Entry& e) { return e.cart; }), samples_.end());
}

int Audio::load_sample(const std::string& name, const std::string& bytes, bool cart) {
    if (!active_ || bytes.empty()) return 0;
    for (const auto& entry : samples_)
        if (entry.cart == cart && entry.name == name) return entry.handle;
    if (samples_.size() >= kMaxSamples || next_handle_ == INT_MAX) return 0;

    ma_decoder_config config =
        ma_decoder_config_init(ma_format_f32, 2, static_cast<ma_uint32>(sample_rate_));
    ma_decoder decoder;
    if (ma_decoder_init_memory(bytes.data(), bytes.size(), &config, &decoder) != MA_SUCCESS)
        return 0;

    ma_uint64 frame_count = 0;
    if (ma_decoder_get_length_in_pcm_frames(&decoder, &frame_count) != MA_SUCCESS ||
        frame_count == 0) {
        ma_decoder_uninit(&decoder);
        return 0;
    }
    // 解码后的 PCM 体积也要设上限：压缩文件（或伪造的长度）可能解出天量样本，
    // 8 MiB 的**编码**上限拦不住它（见 roadmap 第 8 条的精神）
    constexpr ma_uint64 kMaxDecodedBytes = 32ull * 1024 * 1024;
    if (frame_count > kMaxDecodedBytes / (2 * sizeof(float))) {
        log::warn("sample too large, refusing to decode: " + name);
        ma_decoder_uninit(&decoder);
        return 0;
    }

    auto sample = std::make_shared<Sample>();
    sample->pcm.resize(static_cast<size_t>(frame_count) * 2);
    ma_uint64 read = 0;
    if (ma_decoder_read_pcm_frames(&decoder, sample->pcm.data(), frame_count, &read) !=
            MA_SUCCESS ||
        read == 0) {  // 一帧都没读到：当无效——否则空 PCM 遇上 loop 会越界读
        ma_decoder_uninit(&decoder);
        return 0;
    }
    sample->frames = read;
    sample->pcm.resize(static_cast<size_t>(read) * 2);
    ma_decoder_uninit(&decoder);

    const int handle = next_handle_++;
    samples_.push_back({name, handle, cart, std::move(sample)});
    return handle;
}

void Audio::play_sample(int handle, float volume, bool loop, int priority, AudioBus bus,
                        float pan, float pitch) {
    Request request;
    for (const auto& entry : samples_)
        if (entry.handle == handle) { request.sample = entry.sample; break; }
    if (!request.sample) return;
    request.kind = Request::Kind::sample;
    request.handle = handle;
    request.volume = volume;
    request.loop = loop;
    request.pan = pan;
    request.pitch = std::isfinite(pitch) ? std::clamp(pitch, .25f, 4.f) : 1.f;
    request.priority = clamp_priority(priority);
    request.bus = bus;
    push(std::move(request));
}

void Audio::stop_sample(int handle) {
    Request request;
    request.kind = Request::Kind::stop_sample;
    request.handle = handle;
    push(std::move(request));
}

// ---------------------------------------------------------------- 混音

bool Audio::advance_pattern() {
    while (order_index_ < tune_.order.size()) {
        const std::string& name = tune_.order[order_index_];
        for (const auto& pattern : tune_.patterns) {
            if (pattern.name != name) continue;
            pattern_ = &pattern;
            rows_ = pattern.rows();
            if (rows_ > 0) return true;
            break;
        }
        ++order_index_;  // 空乐段或未找到：跳到下一项
    }
    return false;
}

void Audio::advance_sequencer(uint32_t frames) {
    if (!music_on_ || !pattern_) return;

    // 一行 = 十六分音符
    const float step_dur = 60.0f / std::max(20.0f, tune_.bpm) / 4.0f;
    step_timer_ += static_cast<float>(frames) / static_cast<float>(sample_rate_);

    while (step_timer_ >= step_dur) {
        step_timer_ -= step_dur;

        for (size_t index = 0; index < pattern_->tracks.size(); ++index) {
            const TuneTrack& track = pattern_->tracks[index];
            if (track.steps.empty()) continue;
            const std::string& token = track.steps[static_cast<size_t>(step_) % track.steps.size()];
            if (token.empty() || token == "-" || token == "=") continue;

            ToneSpec spec;
            spec.volume = kMusicNoteVolume * track.volume;
            spec.attack = track.attack;
            spec.release = track.release;
            if (token.size() == 1 && percussion_spec(token[0], spec)) {
                spec.volume *= track.volume;  // 打击乐同样受轨道音量控制
                spawn_voice(spec, AudioBus::music);
                continue;
            }

            spec.wave = track.custom_wave ? track.wave : tune_.wave;
            // 一条连音只占一个声部，振荡器相位和包络不在每个等号处重启。
            spec.dur = step_dur * (track.note_steps(step_, rows_) + .35f);
            spawn_voice_note(token, spec, AudioBus::music);
        }

        ++step_;
        if (step_ >= rows_) {
            step_ = 0;
            ++order_index_;
            if (!advance_pattern()) {  // order 耗尽
                if (tune_.loop) {
                    order_index_ = 0;
                    if (!advance_pattern()) music_on_ = false;
                } else {
                    music_on_ = false;
                    break;
                }
            }
        }
    }
}

void Audio::mix(float* out, uint32_t frames) {
    std::memset(out, 0, sizeof(float) * frames * 2);

    // 该静音了（暂停 / 主机暂停）：**不能直接返回**——先把正在响的波形按斜坡淡下去，
    // 否则高音量下硬切会在两端各留一声爆音。已经淡到 0 之后，行为与旧实现一致：
    // 不排请求、不推进音序器与声部
    const bool want_silence = paused_.load() || host_paused_.load();
    if (want_silence && out_gain_ <= 0.0f) return;

    // "要不要静音"与 master 音量都只写原子量；音频线程在这里把两者收成**同一个**
    // 逐样本输出增益：目标一变就按 kFadeSeconds 重算步长，于是暂停/恢复与音量突变
    // 共用同一条斜坡，不会硬切
    const float target = (want_silence || host_muted_.load()) ? 0.0f : master_volume_.load();
    if (target != out_target_) {
        out_target_ = target;
        const float distance = std::abs(target - out_gain_);
        const float fade_frames = kFadeSeconds * static_cast<float>(sample_rate_);
        out_step_ = distance > 0.0f ? distance / fade_frames : 0.0f;
    }
    if (want_silence && out_gain_ > 0.0f && out_step_ <= 0.0f)  // 兜底：还没到 0 就必须有步长
        out_step_ = out_gain_ / (kFadeSeconds * static_cast<float>(sample_rate_));

    // 淡出时只处理"走到 0 所需的那几毫秒"：这一段**不排请求、不推进音序器**（暂停时的
    // 音序位置因此与旧实现相同），只让当前声部走完斜坡
    uint32_t render_frames = frames;
    if (want_silence && out_gain_ > 0.0f && out_step_ > 0.0f) {
        const float to_zero = out_gain_ / out_step_;
        if (to_zero < static_cast<float>(render_frames))
            render_frames = static_cast<uint32_t>(to_zero) + 1u;  // +1 让最后一步落到 0
    }
    if (render_frames > frames) render_frames = frames;

    if (!want_silence) {
        // 音频线程是声部表唯一的写入者：先落地主线程排队的触发，再推进音序器
        drain_requests();
        advance_sequencer(frames);
    }

    int playing = 0;
    for (const auto& voice : voices_)
        if (voice->active) ++playing;
    active_voices_ = playing;

    const float music_gain = music_volume_.load();
    const float sfx_gain = sfx_volume_.load();
    const float ui_gain = ui_volume_.load();
    const float dt = 1.0f / static_cast<float>(sample_rate_);

    // ducking：主线程只发布请求；音频线程在这里锁存一次，并按 kFadeSeconds 做逐样本斜坡。
    // 保持时间按音频帧倒计时，避免用墙钟（暂停时不该消耗保持时间）
    if (duck_seen_seq_ != duck_seq_.load(std::memory_order_relaxed)) {
        duck_seen_seq_ = duck_seq_.load(std::memory_order_relaxed);
        const float level = std::clamp(duck_level_.load(std::memory_order_relaxed), 0.0f, 1.0f);
        const float seconds = std::max(0.0f, duck_seconds_.load(std::memory_order_relaxed));
        duck_frames_left_ = static_cast<uint64_t>(seconds * static_cast<float>(sample_rate_));
        duck_target_ = duck_frames_left_ > 0 ? level : 1.0f;
    }
    const float duck_target_now = duck_frames_left_ > 0 ? duck_target_ : 1.0f;
    const uint32_t duck_fade_frames =
        std::max(1u, static_cast<uint32_t>(kFadeSeconds * static_cast<float>(sample_rate_)));
    duck_start_ = duck_gain_;
    duck_step_ = (duck_target_now - duck_gain_) / static_cast<float>(duck_fade_frames);
    const auto duck_at = [this, duck_target_now, duck_fade_frames](uint32_t frame) {
        const uint32_t index = std::min(frame, duck_fade_frames);
        const float value = duck_start_ + duck_step_ * static_cast<float>(index);
        if (duck_step_ > 0.0f) return std::min(value, duck_target_now);
        if (duck_step_ < 0.0f) return std::max(value, duck_target_now);
        return duck_target_now;
    };

    auto gain_of = [music_gain, sfx_gain, ui_gain](const Voice& voice) {
        switch (voice.bus) {
            case AudioBus::music: return music_gain;
            case AudioBus::ui: return ui_gain;
            default: return sfx_gain;
        }
    };

    for (auto& voice_ptr : voices_) {
        Voice& voice = *voice_ptr;
        if (!voice.active) continue;

        if (voice.is_sample && voice.sample && voice.sample->retired.load())
            start_voice_stop(voice);

        // 停止淡出：本块的样本数只算到增益归零为止；归零后直接失活
        uint32_t voice_frames = render_frames;
        if (voice.stop_fade_step > 0.0f && voice.stop_fade > 0.0f) {
            const float to_zero = voice.stop_fade / voice.stop_fade_step;
            if (to_zero < static_cast<float>(voice_frames))
                voice_frames = static_cast<uint32_t>(to_zero) + 1u;
        }

        if (voice.is_sample) {
            if (!voice.sample) {
                voice.active = false;
                continue;
            }
            const uint64_t total = voice.sample->frames;
            for (uint32_t i = 0; i < voice_frames; ++i) {
                audio_mix::Stereo frame;
                if (!audio_mix::next(voice.sample->pcm.data(), total, voice.loop, voice.pos,
                                     voice.pitch, frame)) {
                    voice.active = false;
                    break;
                }
                float gain = voice.volume * gain_of(voice) * voice.stop_fade;
                if (voice.bus == AudioBus::music) gain *= duck_at(i);
                out[i * 2] += frame.left * gain * voice.balance.left;
                out[i * 2 + 1] += frame.right * gain * voice.balance.right;
                if (voice.stop_fade_step > 0.0f)
                    voice.stop_fade = ramp_toward(voice.stop_fade, 0.0f, voice.stop_fade_step);
            }
            if (voice.stop_fade_step > 0.0f && voice.stop_fade <= 0.0f) voice.active = false;
            if (!voice.active) voice.sample.reset();
            continue;
        }

        // 合成音：包络 = 起振 + 保持 + 释放
        for (uint32_t i = 0; i < voice_frames; ++i) {
            if (voice.t >= voice.dur) {
                voice.active = false;
                break;
            }

            float envelope = 1.0f;
            if (voice.t < voice.attack && voice.attack > 0.0f)
                envelope = voice.t / voice.attack;
            const float release_start = std::max(0.0f, voice.dur - voice.release);
            if (voice.t > release_start)
                envelope *= std::max(0.0f, (voice.dur - voice.t) / voice.release);

            float freq = voice.freq;
            if (voice.freq_end > 0.0f) {
                const float progress = voice.dur > 0.0f ? voice.t / voice.dur : 1.0f;
                freq = voice.freq + (voice.freq_end - voice.freq) * progress;
            }
            voice.phase_inc = freq / static_cast<float>(sample_rate_);

            float value = 0.0f;
            switch (voice.wave) {
                case Wave::sine: value = std::sin(voice.phase * kTwoPi); break;
                case Wave::square: value = voice.phase < 0.5f ? 1.0f : -1.0f; break;
                case Wave::triangle:
                    value = voice.phase < 0.5f ? (voice.phase * 4.0f - 1.0f)
                                              : (3.0f - voice.phase * 4.0f);
                    break;
                case Wave::saw: value = voice.phase * 2.0f - 1.0f; break;
                case Wave::noise: {
                    voice.noise_state = voice.noise_state * 1664525u + 1013904223u;
                    value = static_cast<float>(voice.noise_state >> 8) / 8388608.0f - 1.0f;
                    break;
                }
            }

            voice.phase += voice.phase_inc;
            if (voice.phase >= 1.0f) voice.phase -= 1.0f;
            voice.t += dt;

            float sample = value * envelope * voice.volume * gain_of(voice) * voice.stop_fade;
            if (voice.bus == AudioBus::music) sample *= duck_at(i);
            out[i * 2] += sample * voice.balance.left;
            out[i * 2 + 1] += sample * voice.balance.right;
            if (voice.stop_fade_step > 0.0f)
                voice.stop_fade = ramp_toward(voice.stop_fade, 0.0f, voice.stop_fade_step);
        }
        if (voice.stop_fade_step > 0.0f && voice.stop_fade <= 0.0f) voice.active = false;
    }

    // 输出增益斜坡（暂停/恢复 + master 音量）：在软限幅**之前**乘。稳态时 out_gain_
    // 就等于 master 音量，与旧实现（每个声部各乘一次 master）数学等价；过渡期是 6ms 斜线
    for (uint32_t i = 0; i < frames; ++i) {
        const float gain = ramp_toward(out_gain_, out_target_, out_step_);
        out[i * 2] *= gain;
        out[i * 2 + 1] *= gain;
    }

    // 记录本块结束时的 duck 增益，并推进保持时间（按音频帧，暂停时不消耗）
    duck_gain_ = duck_at(frames > 0 ? frames - 1 : 0);
    duck_frames_left_ = duck_frames_left_ > frames ? duck_frames_left_ - frames : 0;
    if (duck_frames_left_ == 0) duck_target_ = 1.0f;

    // 软限幅，避免叠加削波爆音
    for (uint32_t i = 0; i < frames * 2; ++i)
        out[i] = std::tanh(out[i]);
}

void Audio::data_callback(ma_device* device, void* output, const void*, uint32_t frame_count) {
    auto* self = static_cast<Audio*>(device->pUserData);
    self->mix(static_cast<float*>(output), frame_count);
}

} // namespace phos
