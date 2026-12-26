#include "shell/shell.hpp"

#include "core/defaults.hpp"
#include "core/text.hpp"
#include "core/version.hpp"
#include "shell/boot_view.hpp"
#include "core/color.hpp"
#include "shell/symbol.hpp"
#include "shell/layout.hpp"
#include "shell/messages.hpp"
#include "shell/settings_view.hpp"
#include "shell/tape_view.hpp"

#include <algorithm>
#include <cmath>
#include <string_view>
#include <utility>

namespace phos {

namespace {

constexpr float kBootLineInterval = 0.4f;       // 内置兜底自检动画的逐行间隔

// 组件层按 screen id 存跨帧状态（焦点/列表光标）。屏 id 与元素 id 在这里各写一次：
// 分散成字符串字面量后，改一个忘一个就是"光标回到别处"这类难查的错
constexpr const char* kPausedScreen = "shell.paused";
constexpr const char* kPauseMenu = "paused/menu";
constexpr const char* kTapeScreen = "shell.tape";

// 暂停浮窗：外框尺寸仍取 ShellLayout（逐格位置与旧版面一致）；
// 列表在框内的缩进改写**内边距**——旧实现是 +6/+3 的硬编码坐标，与盒模型各说一套
constexpr int kPausePadX = 5;
constexpr int kPausePadY = 2;

/// 绝对定位节点的 x/y 相对**父内容区**：把整屏坐标换过去（宽高仍按整框声明）
std::pair<int, int> offset_in(const ui::Rect& area, const ui::Rect& rect) {
    return {rect.x - area.x, rect.y - area.y};
}

/// 某控件当前的光标（没有状态就是 0）：宿主要读回组件记的光标才能对外观测
int widget_cursor(const ui::State& state, const char* screen_id, const char* widget_id) {
    const auto screen = state.screens.find(screen_id);
    if (screen == state.screens.end()) return 0;
    const auto widget = screen->second.widgets.find(widget_id);
    return widget == screen->second.widgets.end() ? 0 : widget->second.cursor;
}


/// ShellMode ↔ 屏栈 id：栈里只存字符串（ScreenStack 不依赖 shell），切换处做映射
const char* shell_mode_id(ShellMode mode) {
    switch (mode) {
        case ShellMode::boot: return "boot";
        case ShellMode::shelf: return "shelf";
        case ShellMode::settings: return "settings";
        case ShellMode::paused: return "paused";
        case ShellMode::mods: return "mods";
        case ShellMode::tape: return "tape";
        case ShellMode::cart_error: return "cart_error";
    }
    return "shelf";
}

bool shell_mode_from(std::string_view id, ShellMode& mode) {
    if (id == "boot") mode = ShellMode::boot;
    else if (id == "shelf") mode = ShellMode::shelf;
    else if (id == "settings") mode = ShellMode::settings;
    else if (id == "paused") mode = ShellMode::paused;
    else if (id == "mods") mode = ShellMode::mods;
    else if (id == "tape") mode = ShellMode::tape;
    else if (id == "cart_error") mode = ShellMode::cart_error;
    // 关于页是 settings 之上的普通浮层：对 App 仍报告 settings（Esc 路由不必改）
    else if (id == "about") mode = ShellMode::settings;
    // 存档管理同样是 settings 之上的浮层：对 App 仍报告 settings
    else if (id == "saves") mode = ShellMode::settings;
    // 按键重绑定也是 settings 之上的浮层：Esc 走同一条 to_shelf 路由
    else if (id == "controls") mode = ShellMode::settings;
    else return false;
    return true;
}

} // namespace

ShellMode Shell::mode() const {
    ShellMode mode = ShellMode::boot;
    if (!shell_mode_from(screens_.top(), mode)) return ShellMode::boot;
    return mode;
}

void Shell::push_screen(ShellMode mode, bool modal) {
    screens_.push(shell_mode_id(mode), modal);
}

void Shell::pop_screen() {
    // 正常路径总有根屏（shelf/paused）；空栈兜底回卡带架，避免 Shell 没有可画模式
    if (!screens_.pop()) screens_.push(shell_mode_id(ShellMode::shelf));
}

void Shell::reset_screen(ShellMode mode, bool modal) { screens_.reset(shell_mode_id(mode), modal); }

// ---------------------------------------------------------------- 状态

void Shell::set_skin(const Skin& skin) {
    skin_ = skin;
    style_ = ui::style_from_skin(skin);
    ui_theme_ = ui::theme_from_skin(skin);
}

void Shell::to_tape() {
    tape_over_saves_ = saves_open();  // 从存档管理打开：关闭时回列表而不是暂停菜单
    push_screen(ShellMode::tape);
    tape_.open();
    // 输入页的文本域状态也归零：不清的话上次没导完的码会留在框里（旧实现的 open 同样清缓冲）
    ui_state_.forget(kTapeScreen);
}

void Shell::set_tape(std::string cart_name, std::string code, bool available) {
    tape_.set_tape(std::move(cart_name), std::move(code), available);
}

void Shell::show_error(const std::string& message) {
    error_message_ = message;
    reset_screen(ShellMode::shelf);
    push_screen(ShellMode::cart_error, true);
}

void Shell::to_boot() {
    reset_screen(ShellMode::boot);
    boot_time_ = 0.0f;
}

void Shell::to_shelf() {
    // 按键重绑定是 settings 栈上的浮层：捕获中 Esc 只取消捕获（留在本屏），
    // 再按一次才 pop 回设置——与"关于/存档"的逐层返回语义一致
    if (controls_open()) {
        if (controls_.capturing()) {
            controls_.cancel_capture();
            if (control_capture_cancel_) control_capture_cancel_();
            return;
        }
        screens_.pop();
        return;
    }
    // 存档管理是 settings 栈上的浮层：Esc 先回设置（再按一次才回卡带架）
    if (saves_open()) {
        saves_.set_confirm(false);
        screens_.pop();
        return;
    }
    // 关于页是 settings 栈上的浮层：App 的 Esc 路由调到这里时先 pop 回设置，不离开设置。
    if (about_open()) {
        screens_.pop();
        return;
    }
    // App 的 Esc 路由在 Shell::update 之前执行：设置搜索中按 Esc 先退出搜索、留在设置，
    // 再按一次才回卡带架（与卡带架搜索"Esc 只清搜索"的语义一致）
    if (mode() == ShellMode::settings && settings_search_.active) {
        settings_search_clear(settings_search_);
        return;
    }
    reset_screen(ShellMode::shelf);
}

void Shell::to_paused() {
    // 从存档管理里打开的磁带码：Esc 先回存档列表，而不是暂停菜单
    if (tape_over_saves_) {
        tape_over_saves_ = false;
        screens_.pop();
        return;
    }
    reset_screen(ShellMode::paused);
    pause_cursor_ = 0;
    // 光标由组件按元素 id 记着：进屏时显式归位，否则会停在上次退出的那一项
    ui_state_.screen(kPausedScreen).widgets[kPauseMenu].cursor = 0;
}

// ---------------------------------------------------------------- 更新

Shell::Intent Shell::update(const Input& input, float dt) {
    time_ += dt;

    // 视窗样式的滑动缓动（指数逼近，与帧率无关）
    const float target = static_cast<float>(shelf_cursor_);
    shelf_pos_ += (target - shelf_pos_) * (1.0f - std::exp(-10.0f * dt));
    if (std::fabs(target - shelf_pos_) < 0.001f) shelf_pos_ = target;

    switch (mode()) {
        case ShellMode::boot:
            boot_time_ += dt;
            if (boot_time_ > kBootDuration || input.pressed(Key::start))  // Enter 跳过自检
                reset_screen(ShellMode::shelf);
            return {};
        case ShellMode::shelf: return update_shelf(input);
        case ShellMode::settings: return update_settings(input);
        case ShellMode::paused: return update_paused(input);
        case ShellMode::mods: return update_mods(input);
        case ShellMode::tape: return update_tape(input);
        case ShellMode::cart_error:
            if (input.pressed(Key::start)) return {.eject = true};  // Enter 返回卡带架
            return {};
    }
    return {};
}

Shell::Intent Shell::update_tape(const Input& input) {
    Intent intent;
    const ui::Rect content = content_rect();
    // 切页与滚动在**建树前**生效：这一帧敲进来的字符要落到当前这一页上
    tape_.update(input);
    // 磁带码的跨机传递：Y 复制本机码，P 直接拿剪贴板里的码导入（与手输后 Enter 同一条 App 路径）。
    // 剪贴板只由 App 注入的钩子访问，Shell 不依赖窗口
    if (clipboard_set_ && input.pressed("y") && !tape_.code().empty()) {
        clipboard_set_(tape_.code());
        tape_.set_result(tape::ScreenState::Result::copied);
    }
    if (clipboard_get_ && input.pressed("p")) {
        const std::string code = tape::ScreenState::compact_code(clipboard_get_());
        if (code.empty()) {
            tape_.set_result(tape::ScreenState::Result::clipboard_empty);
        } else if (!tape::ScreenState::is_valid_code(code)) {
            tape_.set_result(tape::ScreenState::Result::clipboard_invalid);
        } else {
            intent.tape_import = true;
            intent.tape_code = code;
        }
    }
    ui::Frame frame(kTapeScreen, ui_state_, ui_theme_, content, &input, ui::Keys::host());
    tape_.build(frame.root(), content, lang_, frame.field_text(tape::ScreenState::kFieldId));
    for (const ui::Event& event : frame.run()) {
        // 输入页的文本域提交 = 请求导入。查看页没有文本域，Enter 仍然什么都不做
        if (event.kind != ui::EventKind::submitted) continue;
        if (event.id != tape::ScreenState::kFieldId || event.text.empty()) continue;
        intent.tape_import = true;
        intent.tape_code = event.text;
    }
    return intent;
}

void Shell::build_paused_menu(ui::Node& root, const ui::Rect& area) const {
    const ui::Rect box = ui::Rect::centered(area, ShellLayout::kPauseW, ShellLayout::kPauseH);
    const std::pair<int, int> at = offset_in(area, box);
    ui::Node& dialog = root.add_box("paused/box", tr(lang_, Msg::pause_title));
    // 绝对定位节点的宽高按**整框**声明（含边框与内边距）；内边距再把列表摆到旧版面的位置
    dialog.props.absolute = true;
    dialog.props.x = at.first;
    dialog.props.y = at.second;
    dialog.props.width = box.w;
    dialog.props.height = box.h;
    dialog.props.padding = ui::Insets{kPausePadX, kPausePadY, kPausePadX, kPausePadY};
    dialog.props.border = ui::Border::single;
    dialog.props.opaque = true;
    dialog.props.gap = 0;

    ui::Node& menu = dialog.add_list(kPauseMenu, {tr(lang_, Msg::pause_resume),
                                                  tr(lang_, Msg::pause_tape),
                                                  tr(lang_, Msg::pause_eject)});
    menu.props.indent = 0;
    menu.props.text_gap = 2;
}

Shell::Intent Shell::update_paused(const Input& input) {
    Intent intent;
    const ui::Rect area = content_rect();
    // 上下移动、确认都由组件处理（焦点在列表上）；Esc = 继续，由 App 统一裁决
    ui::Frame frame(kPausedScreen, ui_state_, ui_theme_, area, &input, ui::Keys::host());
    build_paused_menu(frame.root(), area);

    for (const ui::Event& event : frame.run()) {
        if (event.kind != ui::EventKind::activated || event.id != kPauseMenu) continue;
        switch (event.index) {
            case 0: intent.resume = true; break;   // 继续游戏
            case 1:                                // 磁带码（App 据此填入本机的码）
                to_tape();
                intent.open_tape = true;
                break;
            default: intent.eject = true; break;   // 拔出卡带
        }
    }
    // 光标真源在组件里：读回给 cursor()，agent 读到的行号与画面高亮必须一致
    pause_cursor_ = widget_cursor(ui_state_, kPausedScreen, kPauseMenu);
    return intent;
}

// ---------------------------------------------------------------- 布局

ui::Rect Shell::content_rect() const { return phos::content_rect(skin_); }

// ---------------------------------------------------------------- 绘制

void Shell::draw_chassis(Screen& screen) const { draw_bezel(screen); }

void Shell::draw(Screen& screen) {
    draw_bezel(screen);
    switch (mode()) {
        case ShellMode::boot: draw_boot(screen); break;
        case ShellMode::shelf: draw_shelf(screen); break;
        case ShellMode::settings:
            if (controls_open()) {
                draw_controls(screen);
            } else if (saves_open()) {
                draw_saves(screen);
            } else if (about_open()) {
                draw_about(screen);
            } else {
                draw_settings(screen);
            }
            break;
        case ShellMode::paused: draw_paused(screen); break;
        case ShellMode::mods: draw_mods(screen); break;
        case ShellMode::tape: draw_tape(screen); break;
        case ShellMode::cart_error: draw_error(screen); break;
    }
}

void Shell::draw_bezel(Screen& screen) const {
    const ui::Rect content = content_rect();
    screen.fill(0, 0, screen.width(), screen.height(), U' ', style_.fg, style_.bg);

    if (!skin_.cabinet.empty()) return;  // 像素机壳在显示内容外单独呈现

    auto pad_to_grid = [&screen](std::string row) {
        row.resize(static_cast<size_t>(screen.width()), ' ');
        return row;
    };
    for (size_t i = 0; i < skin_.top.size() && static_cast<int>(i) < content.y; ++i)
        ui::print(screen, 0, static_cast<int>(i), pad_to_grid(skin_.top[i]),
                  style_.frame, style_.bg);
    for (size_t i = 0; i < skin_.bottom.size(); ++i) {
        const int y = content.bottom() + 1 + static_cast<int>(i);
        if (y < screen.height())
            ui::print(screen, 0, y, pad_to_grid(skin_.bottom[i]), style_.frame, style_.bg);
    }

    // 左右侧壁：字符按行轮换
    for (int row = 0; row < content.h; ++row) {
        const int y = content.y + row;
        for (int x = 0; x < content.x; ++x) {
            if (!skin_.left.empty())
                screen.put(x, y, static_cast<unsigned char>(skin_.left[row % skin_.left.size()]),
                           style_.frame, style_.bg);
            if (!skin_.right.empty()) {
                const char rc = skin_.right[row % skin_.right.size()];
                screen.put(screen.width() - 1 - x, y, static_cast<unsigned char>(rc),
                           style_.frame, style_.bg);
            }
        }
    }

    // 指示灯：待机时呼吸，卡带运行时常亮（机器被唤醒）
    for (const auto& lamp : skin_.lamps) {
        float glow = 1.0f;
        if (!lamps_solid_) {
            const float phase = std::fmod(time_ / lamp.period, 1.0f);
            glow = 0.35f + 0.65f * (0.5f + 0.5f * std::sin(phase * 6.28318f));
        }
        const Color color = scale_color(lamp.color, glow);
        if (lamp.x >= 0 && lamp.x < screen.width() && lamp.y >= 0 && lamp.y < screen.height())
            screen.put(lamp.x, lamp.y, U'*', color, style_.bg);
    }
}

void Shell::draw_chrome(Screen& screen, const std::string& title,
                        const std::string& right_text) const {
    const ui::Rect content = content_rect();
    ui::fill(screen, content, U' ', style_.fg, style_.bg);
    const int y = content.y + ShellLayout::kTitleY;
    const Color band = mix(style_.bg, style_.frame, .24f);
    screen.fill(content.x, content.y, content.w, 3, U' ', style_.fg, band);
    screen.print(content.x + 2, y, "///", style_.accent);
    screen.print(content.x + 7, y, title, style_.fg);
    const std::string label = right_text.empty() ? "PHOSPHOR  /  P-1" : right_text;
    screen.print(content.right() - text::display_width(label) - 1, y, label, style_.accent);
}

void Shell::draw_footer(Screen& screen, const std::string& hints) const {
    const ui::Rect area = content_rect();
    const int y = area.bottom() - ShellLayout::kFooterGap + 1;
    const Color band = mix(style_.bg, style_.frame, .18f);
    screen.fill(area.x, y - 1, area.w, 3, U' ', style_.fg, band);
    const auto line = text::truncate(hints, area.w - 4);
    const int x = area.x + (area.w - text::display_width(line)) / 2;
    screen.print(x, y, line, style_.fg);
    // 文案中的方括号定义键帽位置，中文和英文使用相同的渲染路径。
    for (auto i = line.find('['); i != std::string::npos; i = line.find('[', i + 1)) {
        const auto end = line.find(']', i);
        if (end == std::string::npos) break;
        const auto key = line.substr(i + 1, end - i - 1);
        screen.print(x + text::display_width(line.substr(0, i)), y, " " + key + " ",
                     style_.bg, style_.accent);
        i = end;
    }
}

void Shell::draw_boot(Screen& screen) const {
    if (external_boot_) return;  // 由启动动画包作画

    // 兜底：一个启动动画包都没有时，主机画内置自检（渲染见 shell/boot_view.cpp）
    boot::draw(screen, boot::BootContext{lang_, content_rect(), boot_time_, kBootLineInterval},
               style_);
}

void Shell::draw_paused(Screen& screen) {
    const ui::Rect area = content_rect();
    const auto box = ui::Rect::centered(area, ShellLayout::kPauseW, ShellLayout::kPauseH);
    const Color shadow = mix(style_.bg, style_.accent, .14f);
    screen.fill(box.x + 1, box.y + 1, box.w, box.h, U' ', shadow, shadow);
    draw_symbol(screen, area, Symbol::pause, style_, -12);
    ui::Frame frame(kPausedScreen, ui_state_, ui_theme_, area, nullptr, ui::Keys::host());
    build_paused_menu(frame.root(), area);
    frame.run();  // draw 路径只排布（输入在 update_paused 里已处理）
    frame.paint(screen);
    draw_footer(screen, tr(lang_, Msg::pause_footer));
}

void Shell::draw_tape(Screen& screen) {
    // 标题栏与页脚是全机统一的，所以由外壳画；页面文案编号由界面模块报出——
    // 模块不碰语言，它只说自己"现在是哪一页、页脚该提示什么"
    draw_chrome(screen, tr(lang_, Msg::tape_title), tr(lang_, tape_.page_hint()));
    const ui::Rect content = content_rect();
    ui::Frame frame(kTapeScreen, ui_state_, ui_theme_, content, nullptr, ui::Keys::host());
    tape_.build(frame.root(), content, lang_, frame.field_text(tape::ScreenState::kFieldId));
    frame.run();  // draw 路径只排布（输入在 update_tape 里已处理）
    frame.paint(screen);
    if (tape_.show_placeholder()) draw_symbol(screen, content, Symbol::tape, style_);
    draw_footer(screen, tr(lang_, tape_.footer_hint()));
}

void Shell::draw_error(Screen& screen) {
    const ui::Rect content = content_rect();

    ui::Frame frame("shell.error", ui_state_, ui_theme_, content, nullptr, ui::Keys::host());
    ui::Node& root = frame.root();
    draw_chrome(screen, tr(lang_, Msg::error_title), "P-1  /  ERROR");
    screen.print(content.x + 4, content.y + 7, "!  ", ui_theme_.danger, kKeepBg, 2);

    auto place = [&root](ui::Kind kind, std::string id, int x, int y, int w) -> ui::Node& {
        ui::Node& node = root.add(kind, std::move(id));
        node.props.absolute = true;
        node.props.x = x;
        node.props.y = y;
        node.props.width = w;
        return node;
    };

    ui::Node& body = place(ui::Kind::text, "error/body", 4, 11, content.w - 4);
    body.props.text = tr(lang_, Msg::error_body);

    ui::Node& message = place(ui::Kind::text, "error/message", 4, 14, 70);
    message.props.text = error_message_;
    message.props.overflow = ui::Overflow::wrap;
    message.props.lines = 12;

    draw_footer(screen, tr(lang_, Msg::error_footer));
    frame.run();
    frame.paint(screen);
}

} // namespace phos