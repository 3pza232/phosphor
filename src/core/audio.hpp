#pragma once

#include "core/defaults.hpp"

#include <array>
#include <atomic>
#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <vector>

struct ma_device;
struct ma_context;

namespace phos {

/// 合成波形
enum class Wave { sine, square, triangle, saw, noise };

/// 声部优先级约定（ToneSpec::priority）：数字只表达顺序，越大越重要。
/// 声部池满时，新触发只能抢占**优先级严格更低**的声部；音乐声部永远不被抢占
/// （音乐连续优先）。卡带可传 [kPriorityMin, kPriorityMax]（越界钳制）；音序器音符
/// 内部取 kPriorityMusic，高于任何卡带可设值——音乐触发因此可以抢占非音乐声部，
/// 但音乐之间不互相抢占。
inline constexpr int kPriorityMin = 0;        // 氛围 / 装饰音（ToneSpec 默认）
inline constexpr int kPrioritySfx = 10;       // 普通音效：按键、脚步
inline constexpr int kPriorityCritical = 20;  // 关键反馈：受击、确认、失败
inline constexpr int kPriorityMax = 99;       // 卡带 API 允许的上限
inline constexpr int kPriorityMusic = 100;    // 音序器内部档位

/// 合成音描述：卡带音效、主机事件音、音序器音符共用同一种表达
/// 音量总线：音乐 / 音效 / UI。音量独立，ducking 只作用于音乐。
enum class AudioBus { music, sfx, ui };

struct ToneSpec {
    Wave wave = Wave::square;
    float freq = 440.0f;      // 起始频率（Hz）
    float freq_end = 0.0f;    // > 0 时线性扫频到该频率（坠落音、上升音）
    float dur = 0.10f;        // 总时长（含释放段）
    float volume = 0.35f;     // 0..1
    float attack = 0.004f;    // 起振
    float release = 0.05f;    // 释放
    /// 池满时的抢占权重（kPriority*）：默认 0 = 氛围音
    int priority = kPriorityMin;
    float pan = 0;
};

/// 音序器轨道。每格为一个记号：
///   音符 "C4" / "F#3"、"`-`" 休止、"`=`" 延音（延续上一个音）、
///   打击乐 "K"（底鼓）/ "S"（军鼓）/ "H"（踩镲）
/// 轨道可自带音色（波形/音量/包络）——柔和的低音用 triangle、旋律用 square 等。
struct TuneTrack {
    std::string name;
    std::vector<std::string> steps;

    // 短轨在乐段内循环。延音只跟随紧邻的音头，不能越过休止或乐段边界。
    int note_steps(int row, int rows) const {
        if (steps.empty() || row < 0 || row >= rows) return 0;
        int end = row + 1;
        while (end < rows && steps[static_cast<size_t>(end) % steps.size()] == "=") ++end;
        return end - row;
    }
    bool custom_wave = false;      // 是否显式指定波形（否则跟随 Tune::wave）
    Wave wave = Wave::square;
    float volume = 1.0f;           // 相对音量（乘在音符基准音量上）
    float attack = 0.008f;         // 起振：稍慢更圆润
    float release = 0.10f;         // 释放：给音符留尾巴，避免断奏的生硬感
};

/// 乐段（pattern）：一组同名轨道，作为曲式的构建块
struct TunePattern {
    std::string name;
    std::vector<TuneTrack> tracks;
    int rows() const;
};

/// 卡带自带音乐：文本记谱 + 曲式（pattern 序列），随卡带包分发（可被 mod 覆盖）。
/// 长曲子（两分钟级）靠 patterns + order 组合而成，无需把谱面写成一条长龙。
struct Tune {
    float bpm = 120.0f;
    Wave wave = Wave::square;
    bool loop = true;
    std::vector<TunePattern> patterns;
    std::vector<std::string> order;   // pattern 名序列；每项播放一遍该乐段
};

/// 音频子系统：纯软件混音 + miniaudio 输出设备。
/// 设备初始化失败时整机静音运行（所有调用安全降级），绝不因此中断主机。
class Audio {
public:
    Audio();
    ~Audio();
    Audio(const Audio&) = delete;
    Audio& operator=(const Audio&) = delete;

    /// 打开输出设备并启动混音线程；失败返回 false 并填 err，此后整机静音运行
    bool init(std::string& err);
#ifdef __EMSCRIPTEN__
    // 小游戏由宿主主线程拉取 48 kHz 交错立体声，不与设备线程并用。
    void init_pull();
    void pull(float* out, uint32_t frames) { if (active_ && !device_) mix(out, frames); }
#endif
    /// 停止混音线程并释放设备（析构自动调用）
    void shutdown();
    bool active() const { return active_; }

    /// 音量设置由主线程写入。脚本只覆盖本次会话，宿主设置立即生效并跨会话保留。
    enum class VolumeSource { host, script };
    enum class PauseSource : uint8_t { script = 1, scene = 2, menu = 4 };
    void reset_session();

    /// 主音量（0..1），音乐与音效各自的音量在此之上独立调节
    void set_master_volume(float volume, VolumeSource source = VolumeSource::host);
    float master_volume() const { return master_volume_.load(); }

    /// 音乐音量（音序器产出）
    void set_music_volume(float volume, VolumeSource source = VolumeSource::host);
    float music_volume() const { return music_volume_.load(); }

    /// 暂停/恢复全部声音（音乐随之暂停并原地续播，用于游戏暂停）。
    /// 切换走 ~6ms 的增益斜坡（淡出到静音 / 从静音淡入），不硬切波形
    void set_paused(bool paused, PauseSource source = PauseSource::script);
    bool paused() const { return paused_.load(); }

    /// 主机级暂停（调试台"打开即暂停"）：与卡带自己的 paused **各记一个**、任一为真即静音——
    /// 否则主机每帧 `set_paused` 会把卡带自己设的暂停盖掉，音乐就一直在放
    void set_host_paused(bool paused) { host_paused_.store(paused); }
    /// 静音只压低最终输出，仍消费请求、推进声部，保留卡带设置的主音量。
    void set_host_muted(bool muted) { host_muted_.store(muted); }

    /// 音效音量（beep / note / perc / 采样）
    void set_sfx_volume(float volume, VolumeSource source = VolumeSource::host);
    float sfx_volume() const { return sfx_volume_.load(); }

    /// UI 音量（主机事件音：确认/错误/插拔等，与游戏音效分开控制）
    void set_ui_volume(float volume, VolumeSource source = VolumeSource::host);
    float ui_volume() const { return ui_volume_.load(); }

    /// 临时压低音乐（ducking）：level 为目标倍率（0..1，0 = 静音），seconds 为保持秒数（<=0 = 取消）。
    /// 切换走 kFadeSeconds 斜坡；只影响音乐声部，音效不受影响。主线程调用，只写原子请求。
    void duck(float level, float seconds);

    // --- 即时音（主线程只入队，不触碰声部表） ---
    /// 一条合成音：波形/频率/包络由 ToneSpec 给出
    void play_tone(const ToneSpec& spec, AudioBus bus = AudioBus::sfx);
    /// 单个音符（"C4" 等），名字无法识别时静默
    void play_note(const std::string& note, const ToneSpec& base);
    /// 一个打击音：token 由音效包定义（'K' 底鼓、'S' 军鼓等）
    void play_percussion(char token);

    // --- 音乐 ---
    /// 开始播放一段曲子：按 tune.order 依次播放乐段，loop 为真则循环
    void play_tune(const Tune& tune);
    /// 停止音乐（乐段位置与步进一起复位，下次从头开始）
    void stop_music();

    /// 音乐是否在播（无音频设备时恒为 false）。
    /// 音序器跑在音频线程上，这里读的是原子快照。
    bool music_on() const { return music_on_.load(); }
    /// 当前乐段序号（0 基）与乐段总数；不在播时为 0
    int music_section_index() const {
        return music_on_.load() ? static_cast<int>(order_index_.load()) : 0;
    }
    int music_section_count() const { return static_cast<int>(order_names_.size()); }
    /// 当前曲子是否循环（play_tune 的 loop；未在播时为 false）
    bool music_loop() const { return music_on_.load() && music_loop_.load(); }
    /// 当前乐段名（不在播或无名时为空）
    std::string music_section() const;

    // --- 采样（卡带包内的音频文件，内存解码） ---
    /// 解码并登记（同名重复登记返回既有句柄）。失败返回 0。
    int load_sample(const std::string& name, const std::string& bytes, bool cart = false);
    int cart_sample(const std::string& name) const;
    bool owns_cart_sample(int handle) const;
    void release_cart_samples();
    /// priority：池满时的抢占权重（kPriority*）；默认 0（采样通常按普通音效传 kPrioritySfx）
    void play_sample(int handle, float volume, bool loop, int priority = kPriorityMin,
                     AudioBus bus = AudioBus::sfx, float pan = 0, float pitch = 1);
    void stop_sample(int handle);

    void stop_all();

    /// 活跃声部数（诊断用；读到的可能落后一块混音；抢占瞬间可短暂超过 kMaxVoices——
    /// 被抢占的声部在 ~6ms 淡出期间仍算活跃）
    int active_voices() const { return active_voices_.load(); }
    /// 因请求队列满、或声部池满且无法抢占而被丢弃的触发数：宁可少一声，也不阻塞游戏循环
    size_t dropped_requests() const { return dropped_.load(); }

private:
    friend struct AudioTestDriver;
    struct Voice;
    struct Sample;

    static void data_callback(ma_device* device, void* output, const void* input,
                              uint32_t frame_count);
    void prepare_mixer();
    void mix(float* out, uint32_t frames);

    /// 主线程 → 音频线程的触发请求。
    ///
    /// 分工：**主线程只入队，绝不触碰声部表**；音频线程是声部表的唯一写入者，
    /// 每块混音开始前整批取走。于是既不需要锁，游戏循环也不会为"发一个音"
    /// 而等待音频线程——音频回调偶尔跑得久，也只是晚几十毫秒出声。
    struct Request {
        enum class Kind {
            tone,
            note,
            sample,
            stop_sample,
            stop_all,
            tune,
            silence_music
        };
        Kind kind = Kind::tone;
        ToneSpec spec{};
        std::string note;
        AudioBus bus = AudioBus::sfx;
        int handle = 0;
        float volume = 1.0f;
        float pan = 0, pitch = 1;
        bool loop = false;
        int priority = kPriorityMin;
        std::unique_ptr<Tune> tune;      // Kind::tune 时携带
        std::shared_ptr<const Sample> sample;  // 排队和淡出期间仍持有样本
    };
    static constexpr size_t kRequestQueue = 64;
    bool push(Request&& request);  // 队列入参；满则计数丢弃
    void drain_requests();         // 音频线程侧：取走并应用全部请求
    void apply(Request& request);  // 音频线程侧：单个请求落地

    /// 为一次触发找槽（仅音频线程）：未占满时取第一个空槽；占满后按 priority 抢占
    /// 最低优先级的**非音乐**声部（旧声部走 start_voice_stop 淡出）。
    /// 返回 nullptr = 本轮丢弃（已计 dropped）：尾巴槽也满，或没有更低优先级的可抢目标
    Voice* reserve_voice(int priority);
    /// 把音加进声部表（仅音频线程调用：请求队列与音序器共用同一套落地逻辑）
    void spawn_voice(const ToneSpec& spec, AudioBus bus);
    void spawn_voice_note(const std::string& note, const ToneSpec& base, AudioBus bus);
    /// 给一个声部挂上 ~6ms 停止淡出（stop_all / stop_sample 的共同落点）：先渐弱到 0
    /// 再失活，免得正在响的波形被瞬间切断；已在淡出中的声部不重复挂
    void start_voice_stop(Voice& voice);

    void advance_sequencer(uint32_t frames);
    /// 进入下一个乐段（order 推进）；order 耗尽且不循环时停止音乐
    bool advance_pattern();

    std::unique_ptr<ma_context> context_;
    std::unique_ptr<ma_device> device_;
    bool active_ = false;
    int sample_rate_ = 48000;

    std::vector<std::unique_ptr<Voice>> voices_;

    // 名字表只由主线程访问。声部和请求持有独立引用，不读取本表。
    struct Entry {
        std::string name;
        int handle;
        bool cart;
        std::shared_ptr<Sample> sample;
    };
    std::vector<Entry> samples_;
    int next_handle_ = 1;

    // SPSC 请求队列：head/tail 由各自线程独占写入，用原子发布
    std::array<Request, kRequestQueue> queue_;
    std::atomic<size_t> queue_head_{0};  // 主线程写
    std::atomic<size_t> queue_tail_{0};  // 音频线程写
    std::atomic<size_t> dropped_{0};
    std::atomic<int> active_voices_{0};

    // 只有主线程读写 host。混音回调每路仍只读一次原子值。
    struct Volume {
        explicit Volume(float initial) : host(initial), current(initial) {}
        void set(float value, VolumeSource source);
        float load() const { return current.load(); }
        float host;
        std::atomic<float> current;
    };
    Volume master_volume_{0.8f};
    // 与配置默认同源：主机启动时会按用户设置覆盖，这里只是引擎兜底
    Volume music_volume_{kDefaultMusicVolume / 100.0f};
    Volume sfx_volume_{kDefaultSfxVolume / 100.0f};
    Volume ui_volume_{1.0f};
    std::atomic<uint8_t> paused_{0};
    std::atomic<bool> host_paused_{false};  // 主机级暂停（调试台），与 paused_ 取或
    std::atomic<bool> host_muted_{false};

    // ducking 请求（主线程写、音频线程取）：seq 变化才重新锁存；其余为音频线程独占
    std::atomic<uint32_t> duck_seq_{0};
    std::atomic<float> duck_level_{1.0f};
    std::atomic<float> duck_seconds_{0.0f};
    uint32_t duck_seen_seq_ = 0;
    float duck_gain_ = 1.0f;
    float duck_start_ = 1.0f;
    float duck_step_ = 0.0f;
    float duck_target_ = 1.0f;
    uint64_t duck_frames_left_ = 0;

    // 输出增益斜坡（音频线程独占的普通成员，不加锁；主线程只写上面的 atomic）。
    // "该静音"与 master 音量在音频线程收成同一条逐样本斜坡，暂停/恢复/音量突变因此
    // 都不硬切波形；正常播放且未静音时稳态增益等于 master 音量
    float out_gain_ = 1.0f;    // 当前输出增益
    float out_target_ = 1.0f;  // 上一块看到的目标增益
    float out_step_ = 0.0f;    // 每样本步长（0 = 已到位）
    float fade_step_ = 0.0f;   // 声部 1→0 的每样本步长（init 时按采样率算好）

    Tune tune_;  // 音频线程侧使用
    // 以下音乐状态被音频线程写入、主线程读取（状态查询），故用原子
    std::atomic<bool> music_on_{false};
    std::atomic<bool> music_loop_{false};
    std::atomic<size_t> order_index_{0};  // 当前乐段在 order 中的位置
    std::vector<std::string> order_names_;  // 主线程侧副本，仅供状态查询显示
    const TunePattern* pattern_ = nullptr;  // 当前乐段
    int step_ = 0;
    int rows_ = 0;
    float step_timer_ = 0.0f;
};

/// 音符名（"C4"/"F#3"）→ 频率；非法返回 0
float note_to_freq(const std::string& note);

/// 波形名（"square" 等）→ 枚举；非法返回 square
Wave wave_from_name(const std::string& name);

/// 打击乐记号（'K'/'S'/'H'）→ 合成参数；非法返回 false
bool percussion_spec(char token, ToneSpec& out);

} // namespace phos
