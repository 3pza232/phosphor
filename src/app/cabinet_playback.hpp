#pragma once

#include "api/host_api.hpp"
#include "cart/cartridge.hpp"
#include "core/skin.hpp"

namespace phos {

// 外壳脚本有独立的屏幕、随机源和时钟。只把指定像素层交给呈现端。
class CabinetPlayback {
public:
    void load(const Skin& skin, const Palette& palette, const std::string& prefix);
    void tick(float dt);
    CabinetFrame frame() const { return {image(), opening_}; }

private:
    Aperture opening_;
    const RasterImage* image() const;
    Input input_;  // 不接玩家输入，给脚本只读的空按键状态
    Screen screen_;
    HostContext host_;
    std::unique_ptr<Cartridge> script_;
    float elapsed_ = 0;
};

} // namespace phos
