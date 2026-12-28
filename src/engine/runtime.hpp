#pragma once

#include "core/composition.hpp"
#include "core/input.hpp"
#include "render/screen_image.hpp"

#include <memory>
#include <string>
#include <vector>

namespace phos {

struct RuntimeServices {
    bool audio = false;
    bool network = false;
    int cell_px = 16;  // 字符网格度量基准
};

// 无窗口的单卡带宿主。调用者拥有事件循环，提供存档目录与字体链。
class Runtime {
public:
    Runtime(std::string save_dir, std::vector<std::string> fonts, std::string language = "zh",
            RuntimeServices services = {});
    ~Runtime();
    Runtime(const Runtime&) = delete;
    Runtime& operator=(const Runtime&) = delete;

    bool load(const std::string& cart_path, unsigned seed = 1);
    void unload();
    Input& input();
    bool captures_escape() const;
    bool wants_ime() const;
    bool audio_available() const;
    void pause_audio(bool pause);
    void set_volume(float gain);
    std::string title() const;
    // 零拷贝视图，只在下一次 step/load/unload 之前使用。
    FrameView frame_view() const;
    bool step(); // 每次推进 1/60 秒，失败后需重新 load
    const Screen& screen() const; // 字符合成结果
    const LayeredScreen& layers() const;
    std::optional<ScreenImage> render(int cell_px = 16);
    bool render_into(ScreenImage& target, int cell_px = 16);
    std::string observe();
    const std::string& error() const;

private:
    struct State;
    std::unique_ptr<State> state_;
};

} // namespace phos
