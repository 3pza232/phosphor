#pragma once

#include "core/composition.hpp"
#include "core/input.hpp"
#include "render/screen_image.hpp"

#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace phos {

struct RuntimeServices {
    bool audio = false;
    bool network = false;
    int cell_px = 16;  // 字符网格度量基准
    bool muted = false;
#ifdef __EMSCRIPTEN__
    bool pull_audio = false;
#endif
};

/// 无窗口的单卡带宿主。调用者提供可写的存档目录和字体文件列表，负责事件循环与呈现。
/// 音频与网络默认关闭。离线目标忽略 network，设备初始化失败时仍可静音运行。
class Runtime {
public:
    Runtime(std::string save_dir, std::vector<std::string> fonts, std::string language = "zh",
            RuntimeServices services = {});
    ~Runtime();
    Runtime(const Runtime&) = delete;
    Runtime& operator=(const Runtime&) = delete;

    /// 先卸载当前卡带，再加载目录或 .phos。失败后没有活动卡带，原因见 error()。
    bool load(const std::string& cart_path, unsigned seed = 1);
    /// 可重复调用。清理卡带会话、输入和画面，保留宿主字体与设备。
    void unload();
    /// 在 step() 之前注入输入。逻辑步结束清除边沿，按住状态由调用者释放。
    Input& input();
    bool captures_escape() const;
    bool wants_ime() const;
    bool audio_available() const;
#ifdef __EMSCRIPTEN__
    void pull_audio(float* samples, unsigned frames);
#endif
    /// 宿主暂停与场景暂停分别生效。未启用音频时，暂停和音量操作均无副作用。
    void pause_audio(bool pause);
    /// 宿主静音独立于卡带音量，继续播放并消耗音频队列。
    void mute_audio(bool muted);
    void set_volume(float gain);
    std::string title() const;
    /// 零拷贝视图仅在下一次 step/load/unload 或析构之前有效。未加载时 base 为空。
    FrameView frame_view() const;
    /// 推进 1/60 秒，执行更新与绘制。脚本失败时卸载卡带并返回 false。
    bool step();
    /// 按需合成并缓存当前字符网格，借用至下次 step/load/unload。像素层请用 render()。
    const Screen& screen() const;
    const LayeredScreen& layers() const;
    /// 用 1..64 像素的方格生成独立的 RGBA8 图像。失败返回 nullopt，不推进游戏。
    std::optional<ScreenImage> render(int cell_px = 16);
    /// 复用调用方的图像缓冲区。失败返回 false，此时不要呈现 target。
    bool render_into(ScreenImage& target, int cell_px = 16);
    /// 直接绘制到宿主的缓冲区，只写有效像素，不保留指针。行尾填充不变。
    bool render_into(RgbaBuffer target, int cell_px = 16);
    /// 执行卡带观察回调并返回 JSON。未加载、未提供观察状态或观察失败时可能为空串。
    std::string observe();
    /// 在相关调用报告失败后读取。返回的字符串由宿主持有，后续操作可能更新它。
    const std::string& error() const;

private:
    bool render_frame(ScreenImage* owned, RgbaBuffer target, int px);
    struct State;
    std::unique_ptr<State> state_;
};

} // namespace phos
