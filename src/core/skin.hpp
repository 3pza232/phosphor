#pragma once

#include "core/color.hpp"
#include "core/defaults.hpp"
#include "core/ui.hpp"

#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace phos {

/// skin.lua 可选的 ui 覆盖：只放**安全的 theme token**（字形/度量），缺省沿用
/// ui::Theme 的默认值。颜色仍走 colors 表，避免两套颜色入口。
struct SkinUiGlyphs {
    std::optional<char32_t> h, v, tl, tr, bl, br, cursor, bullet, scroll_thumb,
        scroll_track, table_rule;
};

struct SkinUiMetrics {
    std::optional<int> pad_x, pad_y, gap, label_w, indent;
    /// 方向键按住重复：首次重复前的等待帧数 / 重复间隔帧数
    std::optional<int> repeat_delay, repeat_interval;
};

struct SkinUi {
    SkinUiGlyphs glyphs;
    SkinUiMetrics metrics;
};

/// 度量安全范围（超出范围视为坏值、忽略并 warning）
inline constexpr int kSkinUiSpacingMax = 16;       // pad_x / pad_y / gap / indent
inline constexpr int kSkinUiLabelMax = 80;         // label_w
inline constexpr int kSkinUiRepeatDelayMax = 120;  // repeat_delay（帧）
inline constexpr int kSkinUiRepeatEveryMax = 30;   // repeat_interval（帧）

/// ui.glyphs 的单个值必须是"恰好一个非控制码点"的字符串。
/// 返回 false 时 out 不变（调用方回退默认并在 --check-packs 里 warning）。
bool skin_ui_glyph(std::string_view text, char32_t& out);

/// 度量值是否落在给定闭区间（类型校验后的第二个闸门；坏值忽略并 warning）。
bool skin_ui_accept_metric(int value, int min_value, int max_value);

enum class Landscape { wires, peaks, orbit, tide, city };

/// 游戏机主题（skin 内容包）：机身外壳、氛围装饰与主机界面配色。
/// 卡带内容区（"屏幕"）由 screen_* 定义，外壳占据其余网格。
struct Skin {
    std::string id = "default";
    std::string name = "PHOSPHOR P-1";

    bool glass = true;
    Color enamel{72, 72, 62};
    std::string cabinet;  // 空为旧式字符外壳，none 为全屏内容
    /// 系统菜单、开机动画和外壳共用的色板
    std::string palette = "default";
    Landscape landscape = Landscape::wires;

    // 内容区（卡带与主机界面的作画区域）
    int screen_x = 2, screen_y = 3, screen_w = kContentW, screen_h = kContentH;

    // 外壳字符画（逐行，宽度自动补齐/截断到网格宽）
    std::vector<std::string> top;
    std::vector<std::string> bottom;
    std::string left = "||";    // 左侧装饰字符（按行轮换使用）
    std::string right = "||";

    // 机身界面配色（卡带配色来自各自 manifest）
    Color frame{60, 80, 60};
    Color accent{80, 255, 120};
    Color ui_fg{230, 255, 230};
    Color ui_bg{0, 0, 0};
    Color ui_dim{90, 110, 90};
    /// 右栏面板底色：与机身（ui_bg）**刻意区分**，给侧栏一层"凹槽"的层次感。
    /// 缺省 = ui_bg（不区分）
    Color panel{0, 0, 0};

    /// 指示灯：随运行时间呼吸
    struct Lamp {
        int x = 0, y = 0;
        Color color{255, 80, 80};
        float period = 2.0f;  // 呼吸周期（秒）
    };
    std::vector<Lamp> lamps;

    /// 可选 ui 覆盖（skin.lua 的 ui 表）；空 optional = 用 ui::Theme 默认
    SkinUi ui;

    /// 整机网格宽（左外壳 + 内容区 + 右外壳）
    int grid_w() const { return screen_x * 2 + screen_w; }
    /// 整机网格高（顶部字符画 + 内容区 + 底部字符画）
    int grid_h() const { return static_cast<int>(top.size()) + screen_h +
                                 static_cast<int>(bottom.size()); }
};

/// 内容区矩形：皮肤几何是**唯一真源**。卡带看到的内容区、外壳的版面、
/// 转场特效的覆盖范围都由它定，所以只算一处——分别算两处，
/// 只要有一处没跟上皮肤，卡带的画布与外壳的版面就会错位
inline ui::Rect content_rect(const Skin& skin) {
    return ui::Rect{skin.screen_x, skin.screen_y, skin.screen_w, skin.screen_h};
}

/// 出厂默认机身（硬编码兜底，永远是回退链的最后一环）
Skin builtin_skin();

} // namespace phos
