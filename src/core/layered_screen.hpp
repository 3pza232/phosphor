#pragma once

#include "core/defaults.hpp"
#include "core/screen.hpp"
#include "core/raster.hpp"

#include <array>
#include <string>
#include <vector>

namespace phos {

/// 一块图层缓冲：与内容区同构的网格，格带 `alpha`（0 = 这一格不存在）。
///
/// 卡带按需创建；不创建时主循环里连一次合并都不会发生（见 App::tick_playing）。
/// 层只描述"叠在底层之上"的缓冲：不参与底层（`phos.screen`）的写入路径 ——
/// 它由渲染器在画完底层之后逐层叠上（`Renderer::draw_layers`，像素级合成）
struct Layer {
    std::string name;   // 卡带自己起的名字，只在本卡带内有意义
    int z = 0;          // 越大越靠上
    bool visible = true;
    Screen cells;
    RasterImage pixels;
    bool has_pixels = false;
    void clear() {
        cells.clear_transparent();
        has_pixels = false; // 留住容量供下一帧复用
    }
};

/// 图层栈：合成规则与宽字符归一的唯一实现处。
class LayeredScreen {
public:
    /// 卡带自定义层的上限。层数直接乘进每帧的合并开销，所以它是**上限**：
    /// 达到上限后 create 返回 nullptr，由调用方给出明确报错
    static constexpr int kMaxLayers = 6;

    /// 重建为内容区尺寸并清空所有层（插卡时调用）
    void reset(int w, int h);

    bool active() const { return !layers_.empty(); }

    /// 所有层清成透明。每帧推进前调用一次：层与底层**同一心智**（每帧重画），
    /// 于是"这帧不再画它"就等于它消失，不会在层里留下上一帧的残影
    void clear_all();

    Layer* find(const std::string& name);
    const Layer* find(const std::string& name) const;

    /// z 升序，同 z 保留注册先后。借用的层指针只在增删或重置之前有效。
    class DrawOrder {
        friend class LayeredScreen;
        std::array<const Layer*, kMaxLayers> entries_{};
        std::size_t count_ = 0;
    public:
        auto begin() const { return entries_.begin(); }
        auto end() const { return begin() + count_; }
    };
    DrawOrder draw_order() const;
    /// 保留原有 C++ 容器接口。逐帧遍历使用 draw_order()，无需分配临时向量。
    std::vector<const Layer*> ordered() const {
        const auto order = draw_order();
        return {order.begin(), order.end()};
    }
    /// 取已有层，没有则新建（重名幂等）；到达上限返回 nullptr
    Layer* create(const std::string& name, int z);
    bool remove(const std::string& name);

    /// 把可见层按 z 升序叠到目标网格的内容区（原点 origin_x / origin_y）。
    /// 无层或全部隐藏时什么都不做并返回 false
    bool merge_over(Screen& target, int origin_x, int origin_y) const;

private:
    std::vector<Layer> layers_;   // 注册顺序；合并时按 z 稳定排序
    int width_ = kContentW;
    int height_ = kContentH;
};

} // namespace phos
