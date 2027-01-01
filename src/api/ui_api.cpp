#include "api/ui_api.hpp"

#include "api/draw_region.hpp"
#include "api/host_api.hpp"
#include "api/inspect.hpp"
#include "api/lua_value.hpp"
#include "api/ui_options.hpp"
#include "api/ui_render.hpp"
#include "core/log.hpp"
#include "core/text.hpp"
#include "core/ui.hpp"
#include "ui/toast.hpp"

#include <sol/sol.hpp>

#include <algorithm>
#include <vector>

namespace phos {

ui::Style cart_style(const HostContext& host) {
    return host.colors() ? ui::style_from_palette(*host.colors()) : ui::Style{};
}

namespace {

/// 局部坐标 + 内容区原点后的钳位范围：远在屏幕外，只用于避免 int 溢出；
/// 真正的越界裁剪由 ui::line / outline / circle 自己做。
constexpr long long kGridCoordLimit = 1 << 20;

} // namespace

void register_ui_api(sol::state& lua, HostContext& host) {
    sol::table phos = lua["phos"];
    sol::table ui = phos.create_named("ui");

    // 瞬时提示：底部居中浮一条消息，几秒后自动消失（不接管输入、不冻结世界）
    ui["toast"] = [&host](const std::string& text, sol::optional<double> seconds) {
        if (!host.toasts) return;
        host.toasts->push(text, static_cast<float>(seconds.value_or(1.6)));
    };

    // 坐标一律为内容区局部坐标；内部偏移到网格坐标
    auto rect_at = [&host](int x, int y, int w, int h) {
        return ui::Rect{host.content_x + x, host.content_y + y, w, h};
    };
    // 几何原语用：同一套局部→网格偏移，先钳到安全范围（脚本可能传 ±INT_MAX）
    const auto grid_x = [&host](int x) {
        return static_cast<int>(std::clamp<long long>(static_cast<long long>(x) + host.content_x,
                                                      -kGridCoordLimit, kGridCoordLimit));
    };
    const auto grid_y = [&host](int y) {
        return static_cast<int>(std::clamp<long long>(static_cast<long long>(y) + host.content_y,
                                                      -kGridCoordLimit, kGridCoordLimit));
    };

    ui["frame"] = [&host, rect_at](int x, int y, int w, int h, sol::object title) {
        ui::Style style = cart_style(host);
        std::string text = title.is<std::string>() ? title.as<std::string>() : std::string();
        ui::frame(*host.screen, rect_at(x, y, w, h), text, style);
    };

    // 居中浮窗：返回局部坐标布局表 {x, y, w, h}，内容由卡带自己画
    ui["modal"] = [&host, &lua](int w, int h, sol::object title) -> sol::table {
        ui::Style style = cart_style(host);
        ui::Rect area{host.content_x, host.content_y, host.content_w, host.content_h};
        ui::Rect box = ui::Rect::centered(area, w, h);
        std::string text = title.is<std::string>() ? title.as<std::string>() : std::string();
        ui::frame(*host.screen, box, text, style);

        sol::table result = lua.create_table();
        result["x"] = box.x - host.content_x;
        result["y"] = box.y - host.content_y;
        result["w"] = box.w;
        result["h"] = box.h;
        return result;
    };

    ui["divider"] = [&host, rect_at](int x, int y, int w) {
        ui::Style style = cart_style(host);
        ui::Rect r = rect_at(x, y, w, 1);
        ui::divider(*host.screen, r.x, r.y, r.w, style.dim, style.bg);
    };

    // 几何原语（无状态，直接写当前网格）：ch 缺省 '-'（线/框）/'o'（圆）；
    // fg 缺省 = 激活色板的 white；bg 缺省 = 保留原底色（与 screen.put 同组，不铺底）
    ui["line"] = [&host, grid_x, grid_y](int x1, int y1, int x2, int y2, sol::object ch,
                                         sol::object fg, sol::object bg) {
        const api::InlinePaint paint = api::parse_inline(ch, fg, bg, U'-', host);
        ui::line(*host.screen, grid_x(x1), grid_y(y1), grid_x(x2), grid_y(y2), paint.ch, paint.fg,
                 paint.bg);
    };
    ui["outline"] = [&host, grid_x, grid_y](int x, int y, int w, int h, sol::object ch,
                                            sol::object fg, sol::object bg) {
        const api::InlinePaint paint = api::parse_inline(ch, fg, bg, U'-', host);
        ui::outline(*host.screen, grid_x(x), grid_y(y), w, h, paint.ch, paint.fg, paint.bg);
    };
    ui["circle"] = [&host, grid_x, grid_y](int cx, int cy, int r, sol::object ch, sol::object fg,
                                           sol::object bg) {
        const api::InlinePaint paint = api::parse_inline(ch, fg, bg, U'o', host);
        ui::circle(*host.screen, grid_x(cx), grid_y(cy), r, paint.ch, paint.fg, paint.bg);
    };

    // h 可省略：缺省按条目数（与 region:menu 同一语义；省略时行数由内容决定）
    ui["menu"] = [&host, rect_at](int x, int y, int w, sol::table items, int selected,
                                  sol::optional<int> h) {
        ui::Style style = cart_style(host);
        std::vector<std::string> list;
        for (size_t i = 1; i <= items.size(); ++i) {
            sol::object v = items[i];
            list.push_back(v.is<std::string>() ? v.as<std::string>() : std::string());
        }
        const int height = (h && *h > 0) ? *h : static_cast<int>(list.size());
        ui::menu(*host.screen, rect_at(x, y, w, height), list, selected, style);
    };

    ui["bar"] = [&host, rect_at](int x, int y, int w, float ratio) {
        ui::Style style = cart_style(host);
        ui::Rect r = rect_at(x, y, w, 1);
        ui::bar(*host.screen, r.x, r.y, r.w, ratio, style);
    };

    // max_lines 可省略：缺省 1 行（与 region:body 同一语义）
    ui["text"] = [&host, rect_at](int x, int y, int w, const std::string& body,
                                  sol::optional<int> max_lines) {
        ui::Style style = cart_style(host);
        ui::Rect r = rect_at(x, y, w, 1);
        const int lines = max_lines.value_or(0);
        ui::text_block(*host.screen, r.x, r.y, r.w, body, lines > 0 ? lines : 1, style);
    };

    ui["center_text"] = [&host](int y, const std::string& text) {
        ui::Style style = cart_style(host);
        ui::print_centered(*host.screen, host.content_y + y, text, style.accent, style.bg,
                           host.content_x, host.content_w);
    };

    /// 像素精灵：rows 为字符画，colors 是 字符→颜色 映射（键按 UTF-8 **首码点**读取：
    /// "#" 与 "中"/"→" 都可以；旧单字节键行为不变）。只有 '.' 与空格透明。
    /// step = 降采样步长（1 = 逐字符，2 = 每 2 列/行取一个；< 1 钳到 1），
    /// brightness = 0..1 亮度（可省略，缺省 1；非有限按 1）。
    /// solid = true 时每个非空艺术字符画成实心色块（用映射色/风格色填格底，不画字形）。
    /// 归一化在 api::parse_step/parse_brightness（Region 的同名参数也走这里）；core 对直接调用者仍兜底。
    ui["sprite"] = [&host, rect_at](int x, int y, sol::object rows, sol::object colors,
                                    sol::optional<int> step, sol::optional<float> brightness,
                                    sol::optional<bool> solid) {
        ui::Style style = cart_style(host);
        std::vector<std::string> art = api::read_rows(rows);
        ui::SpriteColors palette = api::read_sprite_colors(colors);
        const int h = static_cast<int>(art.size());
        // 宽度按**显示宽度**算（一行"中"是 2 列、3 字节）：与 icon 的度量一致，
        // 按字节算会让多字节字符画偏宽，居中点也跟着算错
        int w = 0;
        for (const auto& row : art) w = std::max(w, text::display_width(row));
        const ui::Rect r = rect_at(x, y, w, h);
        // 以左上角定位：icon 语义为居中，此处用中心点换算
        ui::icon(*host.screen, art, palette, r.x + w / 2, r.y + h / 2, api::parse_step(step),
                 api::parse_brightness(brightness), style.accent, solid.value_or(false));
    };

    /// 列表导航：返回 (新下标, 动作)，动作为 "none" / "confirm" / "cancel"
    ui["nav"] = [&host](int count, int current) -> std::tuple<int, std::string> {
        ui::NavAction action = ui::NavAction::none;
        int index = ui::navigate(*host.input, count, current, action);
        const char* name = action == ui::NavAction::confirm ? "confirm"
                          : action == ui::NavAction::cancel  ? "cancel"
                                                             : "none";
        return {index, name};
    };

    // --- phos.ui.region：带裁剪的绘制区域（非浮动分区与浮动窗口同源） ---
    lua.new_usertype<DrawRegion>(
        "phos.Region", sol::no_constructor, "x", sol::property(&DrawRegion::x), "y",
        sol::property(&DrawRegion::y), "w", sol::property(&DrawRegion::w), "h",
        sol::property(&DrawRegion::h), "surface", sol::property(&DrawRegion::anchor),
        "clear",
        [&host](DrawRegion& r, sol::object fg, sol::object bg) {
            r.clear(api::parse_fg(fg, api::default_fg(host)),
                    api::parse_bg(bg, api::default_bg(host), /*keep_when_omitted=*/true));
        },
        // 区域里的 put / print / fill / blit / clear 都默认**保留背景**（省略 bg → keep）：
        // 覆盖层压在游戏画面上时，字缝里透出的是底图而不是黑块
        "put",
        [&host](DrawRegion& r, int x, int y, sol::object ch, sol::object fg, sol::object bg,
                sol::optional<int> scale) {
            const api::InlinePaint paint = api::parse_inline(ch, fg, bg, U' ', host);
            r.put(x, y, paint.ch, paint.fg, paint.bg, api::read_scale(scale));
        },
        "print",
        [&host](DrawRegion& r, int x, int y, const std::string& text, sol::object fg,
                sol::object bg, sol::optional<int> scale) {
            r.print(x, y, text, api::parse_fg(fg, api::default_fg(host)),
                    api::parse_bg(bg, api::default_bg(host), /*keep_when_omitted=*/true),
                    api::read_scale(scale));
        },
        "fill",
        [&host](DrawRegion& r, int x, int y, int w, int h, sol::object ch, sol::object fg,
                sol::object bg) {
            const api::InlinePaint paint = api::parse_inline(ch, fg, bg, U' ', host);
            r.fill(x, y, w, h, paint.ch, paint.fg, paint.bg);
        },
        "blit",
        [&host](DrawRegion& r, int x, int y, sol::object rows, sol::object fg, sol::object bg) {
            r.blit(x, y, api::read_rows(rows), api::parse_fg(fg, api::default_fg(host)),
                   api::parse_bg(bg, api::default_bg(host), /*keep_when_omitted=*/true));
        },
        // 区域里的 blend / back / back_rect / plot 与 put 同组（**保留底色**）：
        // 覆盖层压在游戏画面上时，字缝里透出的是底图而不是黑块
        "blend",
        [&host](DrawRegion& r, int x, int y, sol::object ch, sol::object fg) {
            return r.blend(x, y, api::parse_ch(ch, U' '), api::parse_fg(fg, api::default_fg(host)));
        },
        "back",
        [&host](DrawRegion& r, int x, int y, sol::object bg) {
            r.back(x, y, api::parse_bg(bg, api::default_bg(host), /*keep_when_omitted=*/true));
        },
        "back_rect",
        [&host](DrawRegion& r, int x, int y, int w, int h, sol::object bg) {
            r.back_rect(x, y, w, h,
                        api::parse_bg(bg, api::default_bg(host), /*keep_when_omitted=*/true));
        },
        "plot",
        [&host](DrawRegion& r, int x, int y, sol::object fg) {
            r.plot(x, y, api::parse_fg(fg, api::default_fg(host)));
        },
        "frame",
        [](DrawRegion& r, sol::object title) {
            r.frame(title.is<std::string>() ? title.as<std::string>() : std::string());
        },
        "divider", &DrawRegion::divider, "bar", &DrawRegion::bar,
        "menu",
        [](DrawRegion& r, int x, int y, int w, sol::object items, int selected,
           sol::optional<int> h) { r.menu(x, y, w, api::read_rows(items), selected, h.value_or(0)); },
        "body",
        [](DrawRegion& r, int x, int y, int w, const std::string& text,
           sol::optional<int> max_lines) { r.body(x, y, w, text, max_lines.value_or(0)); },
        // 几何原语：与 phos.ui.line/outline/circle 同参数风格；坐标是 Region 局部坐标，
        // 越界由 Region 的裁剪矩形负责（core 原语接受 clip 指针）
        "line",
        [&host](DrawRegion& r, int x1, int y1, int x2, int y2, sol::object ch, sol::object fg,
                sol::object bg) {
            const api::InlinePaint paint = api::parse_inline(ch, fg, bg, U'-', host);
            r.line(x1, y1, x2, y2, paint.ch, paint.fg, paint.bg);
        },
        "outline",
        [&host](DrawRegion& r, int x, int y, int w, int h, sol::object ch, sol::object fg,
                sol::object bg) {
            const api::InlinePaint paint = api::parse_inline(ch, fg, bg, U'-', host);
            r.outline(x, y, w, h, paint.ch, paint.fg, paint.bg);
        },
        "circle",
        [&host](DrawRegion& r, int cx, int cy, int radius, sol::object ch, sol::object fg,
                sol::object bg) {
            const api::InlinePaint paint = api::parse_inline(ch, fg, bg, U'o', host);
            r.circle(cx, cy, radius, paint.ch, paint.fg, paint.bg);
        },
        "sprite",
        [](DrawRegion& r, int x, int y, sol::object rows, sol::object colors,
           sol::optional<int> step, sol::optional<float> brightness,
           sol::optional<bool> solid) {
            r.sprite(x, y, api::read_rows(rows), api::read_sprite_colors(colors),
                     api::parse_step(step), api::parse_brightness(brightness),
                     solid.value_or(false));
        });

    // 声明式界面：与主机外壳共用 ui/ 的组件树（见 api/ui_render.cpp）
    register_cart_ui_api(lua, host);
    static constexpr char source[] =
#include "pixel_ui.inc"
    ;
    // Pass private callbacks as chunk arguments. Neither raw JSON nor host state is exposed to carts.
    sol::protected_function install = lua.load(source, "@phos/pixel_ui.lua", sol::load_mode::text);
    auto commands = [&host]() {
        auto result = std::make_tuple(host.pending_ui_focus, host.pending_ui_activate);
        host.pending_ui_focus.clear();
        host.pending_ui_activate.clear();
        return result;
    };
    auto publish = [&host](const sol::object& header, const sol::table& widgets) {
        std::string out = lua_value_to_json(header, 2);
        // Empty Lua tables serialize as objects, but ui.list always exposes an array.
        auto items = widgets.size() ? lua_message_json(widgets, 192 * 1024) : "[]";
        if (out.empty() || out.back() != '}' || items.empty()) {
            host.cart_ui_json = R"({"widgets":[],"truncated":true})";
        } else {
            out.pop_back();
            host.cart_ui_json = out + ",\"widgets\":" + items + "}";
        }
        host.pixel_ui_snapshot = true;
    };
    sol::protected_function_result result = install(
        sol::as_function(commands), sol::as_function(publish), host.inspect_pixel_ui);
    if (!result.valid()) throw sol::error(result);

    ui["region"] = [&host](int x, int y, int w, int h, sol::optional<sol::table> opts) {
        std::string anchor = "screen";
        std::string layer;
        if (opts) {
            sol::object requested = (*opts)["surface"];
            if (requested.is<std::string>()) anchor = requested.as<std::string>();
            sol::object on_layer = (*opts)["layer"];
            if (on_layer.is<std::string>()) layer = on_layer.as<std::string>();
        }
        // 名字写错时不能静默按内容区处理：卡带会以为自己在画侧栏，整块却落在游戏画面上，
        // 而且没有任何报错可查
        if (anchor != "screen" && anchor != "panel") {
            log::warn("phos.ui.region：surface 取值未知 \"" + anchor + "\"，按 screen 处理");
            anchor = "screen";
        }
        // 层锚定在内容区之上：region 的坐标原点始终是内容区左上角，
        // 所以与 surface = "panel" 同时给出是矛盾的，这里以 layer 为准并留痕
        if (!layer.empty() && anchor == "panel") {
            log::warn("phos.ui.region: layer 与 surface=\"panel\" 同时给出，按 layer 处理");
            anchor = "screen";
        }
        return DrawRegion(host, anchor, layer, x, y, w, h);
    };
}

} // namespace phos