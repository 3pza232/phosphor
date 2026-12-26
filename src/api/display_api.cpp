#include "api/host_modules.hpp"
#include "api/draw_region.hpp"
#include "api/host_api.hpp"
#include "api/lua_value.hpp"
#include "api/ui_options.hpp"
#include "api/semantic_colors.hpp"
#include "core/surface.hpp"
#include "core/pixel_batch.hpp"
#include "core/ui.hpp"
#include "core/text.hpp"

#include <sol/sol.hpp>

namespace phos {

namespace {

/// 内容区那一块面。每次现取：皮肤几何与面板宽度都能在运行时改，
/// 缓存下来就会拿旧几何去画
Surface content_surface(HostContext& host) {
    return Surface(*host.screen, host.content_x, host.content_y, host.content_w, host.content_h);
}

/// 侧栏面板那一块面（面板坐标局部于面板区）
Surface panel_surface(HostContext& host) {
    return Surface(*host.screen, host.panel_origin_x(), host.content_y, host.panel_w,
                   host.content_h);
}

/// screen / panel 两张面的唯一选择点：绑定里只差 is_panel 一处
Surface surface_for(HostContext& host, bool is_panel) {
    return is_panel ? panel_surface(host) : content_surface(host);
}

// 默认取色 helper 在 lua_value 里（区域绑定也用同一份），这里只是引入名字
using api::default_bg;
using api::default_fg;

void bind_surface_api(sol::table& t, HostContext& host, bool is_panel) {
    t["put"] = [&host, is_panel](int x, int y, const sol::object& ch, sol::object fg,
                                 sol::object bg, sol::optional<int> scale) {
        Surface s = surface_for(host, is_panel);
        s.put(x, y, api::parse_ch(ch, U' '), api::parse_fg(fg, default_fg(host)),
              api::parse_bg(bg, default_bg(host), true), api::read_scale(scale));
    };
    t["print"] = [&host, is_panel](int x, int y, const std::string& text, sol::object fg,
                                   sol::object bg, sol::optional<int> scale) {
        Surface s = surface_for(host, is_panel);
        s.print(x, y, text, api::parse_fg(fg, default_fg(host)),
                api::parse_bg(bg, default_bg(host), true), api::read_scale(scale));
    };
    // fill / clear：省略底色 = 本面的默认底色（screen=色板 black；panel=主题面板色）。
    // 清屏若按"保留背景"来就变成什么都不做
    t["fill"] = [&host, is_panel](int x, int y, int w, int h, const sol::object& ch,
                                  sol::object fg, sol::object bg) {
        // 默认底色必须**调用时**取：panel_bg 跟着主题热更新，注册时缓存会画错色
        const Color fallback_bg = is_panel ? host.panel_bg : default_bg(host);
        surface_for(host, is_panel)
            .fill(x, y, w, h, api::parse_ch(ch, U' '), api::parse_fg(fg, default_fg(host)),
                  api::parse_bg(bg, fallback_bg, false));
    };
    t["clear"] = [&host, is_panel](sol::object fg, sol::object bg) {
        const Color fallback_bg = is_panel ? host.panel_bg : default_bg(host);
        surface_for(host, is_panel)
            .clear(api::parse_fg(fg, default_fg(host)), api::parse_bg(bg, fallback_bg, false));
    };
    // blit / back / back_rect：省略底色 = 激活色板的 black（与 screen 同组，不随面板色）——
    // 这族是"整块搬运 / 只改一块底色"，默认与内容区一致
    t["blit"] = [&host, is_panel](int x, int y, sol::object rows, sol::object fg, sol::object bg) {
        surface_for(host, is_panel)
            .blit(x, y, api::read_rows(rows), api::parse_fg(fg, default_fg(host)),
                  api::parse_bg(bg, default_bg(host), false));
    };
    // 叠一笔 / 只改底色 / 落半格：前两件与 put 同组（底色省略 = 保留），第三件没有底色参数
    t["blend"] = [&host, is_panel](int x, int y, sol::object ch, sol::object fg) {
        return surface_for(host, is_panel)
            .blend(x, y, api::parse_ch(ch, U' '), api::parse_fg(fg, default_fg(host)));
    };
    t["back"] = [&host, is_panel](int x, int y, sol::object bg) {
        surface_for(host, is_panel).back(x, y, api::parse_bg(bg, default_bg(host), false));
    };
    t["back_rect"] = [&host, is_panel](int x, int y, int w, int h, sol::object bg) {
        surface_for(host, is_panel)
            .back_rect(x, y, w, h, api::parse_bg(bg, default_bg(host), false));
    };
    t["plot"] = [&host, is_panel](int x, int y, sol::object fg) {
        surface_for(host, is_panel).plot(x, y, api::parse_fg(fg, default_fg(host)));
    };
}

} // namespace

void apply_palette_to(sol::state& lua, const Palette& palette) {
    sol::table color = lua["phos"]["color"];
    for (size_t i = 0; i < kPaletteSlots; ++i)
        color[palette_slot_name(static_cast<PaletteSlot>(i))] = palette.slots[i];
    for (const auto& [name, value] : api::semantic_colors(palette)) color[name] = value;
}

void register_display_api(sol::state& lua, HostContext& host) {
    sol::table phos = lua["phos"];
    // --- Color 类型 ---
    lua.new_usertype<Color>("Color",
        sol::constructors<Color()>(),
        "r", &Color::r, "g", &Color::g, "b", &Color::b);

    // --- phos.color（常量取自激活色板，热切换时由 apply_palette_to 更新） ---
    sol::table color = phos.create_named("color");
    // 参数走 sol::object：Lua 数字可能是浮点/NaN/超大，先按 double 校验再钳位
    // （直接收 int，坏值会在 sol2 转换处就是 UB）。钳位统一在 core/color.hpp 的 rgb_clamped
    color["rgb"] = [](sol::object r, sol::object g, sol::object b) {
        return rgb_clamped(api::read_channel(r), api::read_channel(g), api::read_channel(b));
    };
    color["mix"] = &mix;
    if (host.palette) apply_palette_to(lua, *host.palette);

    // --- phos.screen（局部坐标：内容区左上角为 (0,0)） ---
    sol::table screen = phos.create_named("screen");
    screen["size"] = [&host]() { return std::make_tuple(host.content_w, host.content_h); };
    // 内容区尺寸是常量（与主题无关，见 docs/api-reference.md），直接给字段更顺手
    screen["width"] = host.content_w;
    screen["height"] = host.content_h;
    // 可玩区：内容区扣掉侧栏以后的那一块（x, y, w, h）。画"游戏画面"应该用它——
    // 用 size() 会把侧栏覆盖的部分一起算进来，从 0 画到 w 就有几列藏在侧栏后面，
    // 玩家只会看到"东西突然冒出来"。扣的还有面板左侧那 1 列主机分隔线
    // （见 app.cpp：分隔线画在 panel_origin_x()-1），它不属于卡带可画范围。
    // 面板宽度可在运行时改（phos.panel.resize），所以这里是**函数**而非字段：每次按当前宽度算
    screen["playfield"] = [&host]() {
        const int w = host.content_w - host.panel_w - (host.panel_w > 0 ? 1 : 0);
        return std::make_tuple(0, 0, w < 0 ? 0 : w, host.content_h);
    };
    // 绘制方法统一绑定（与 panel 同一套实现）：screen 的默认底色 = 激活色板的 black
    bind_surface_api(screen, host, /*is_panel=*/false);
    // 位掩码 → 象限字形。"这一格的四个子位里哪几个有内容"由卡带自己算（那是它的数据），
    // 但**位序**与字形表归引擎 —— 副本一旦有两份，迟早有一份把左上和右上写反，
    // 画出来的东西与判定就对不上
    screen["quadrant"] = [](int bits) {
        std::string glyph;
        text::append_utf8(glyph, Screen::quadrant_glyph(static_cast<uint8_t>(bits)));
        return glyph;
    };
    // 子格坐标 → 格 + 子位：卡带的相机、降水、光柱共用这一份换算。
    // 各处自己写 floor(u/2) 会长出两套网格，差半格就是"看着陷进墙里"
    screen["cell_of"] = [](int x2, int y2) {
        const Screen::SubCell at = Screen::cell_of(x2, y2);
        return std::make_tuple(at.x, at.y, static_cast<int>(at.bit));
    };
    screen["get"] = [&host](int x, int y) {
        const Surface surface = content_surface(host);
        const Cell& c = surface.at(x, y);
        std::string out;
        // 取字规则与屏幕文本导出（--dump-screen / screen.read）是同一份判断
        // （Screen::glyph_at）：续格报头格字符、控制字符不算内容。
        // 两处若各写一套，agent 读到的画面就会与 dump 出来的文本对不上
        if (const char32_t ch = surface.glyph_at(x, y)) text::append_utf8(out, ch);
        return std::make_tuple(out, c.fg, c.bg);
    };

    lua.new_usertype<PixelBatch>(
        "phos.PixelBatch", sol::no_constructor,
        "clear", &PixelBatch::clear,
        "plot", &PixelBatch::plot,
        "sprite", [](PixelBatch& batch, int u, int v, sol::object rows, sol::object colors,
                     sol::optional<int> scale, sol::optional<bool> flip, sol::optional<Color> tint) {
            batch.sprite(u, v, api::read_rows(rows), api::read_sprite_colors(colors),
                         scale.value_or(1), flip.value_or(false), tint ? &*tint : nullptr);
        },
        "flush", [&host](PixelBatch& batch, sol::object target) {
            if (!target.valid() || target == sol::nil) return batch.flush(content_surface(host));
            if (target.is<DrawRegion>()) return target.as<DrawRegion&>().flush(batch);
            if (target.get_type() == sol::type::string) {
                if (auto* layer = host.layers.find(target.as<std::string>())) {
                    auto& cells = layer->cells;
                    return batch.flush(Surface(cells, 0, 0, cells.width(), cells.height()));
                }
            }
            throw std::invalid_argument("pixels: expected region or existing layer name");
        });
    screen["pixels"] = []() { return PixelBatch{}; };

    // --- phos.panel（侧栏面板：坐标局部于面板区，主机统一画分隔线） ---
    // 面板内容完全由卡带决定：分数记录、地图、图鉴……
    sol::table panel = phos.create_named("panel");
    panel["size"] = [&host]() { return std::make_tuple(host.panel_w, host.content_h); };
    // 运行时改面板宽度（0 = 收起）：宽度是与主机共享的布局量，分隔线、面板局部坐标
    // 都跟着变，所以只留 host.panel_w 一个真源。返回钳制后的实际宽度
    panel["resize"] = [&host](int w) {
        host.panel_w = clamp_panel_w(w);
        return host.panel_w;
    };
    // 绘制方法与 screen 同一套；panel 的默认底色 = 主题面板色（skin.panel，由 App 写入）：
    // 右栏不属于游戏画面，底色随主题，而不是透出游戏、也不是砸一块写死的黑
    bind_surface_api(panel, host, /*is_panel=*/true);
}

} // namespace phos
