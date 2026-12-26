#include "shell/shell.hpp"

#include "core/defaults.hpp"
#include "shell/messages.hpp"
#include "shell/settings_view.hpp"
#include "shell/symbol.hpp"

#include <algorithm>
#include <utility>

namespace phos {

namespace {
constexpr char kSettingsScreen[] = "shell.settings";
} // namespace

void Shell::open_about() {
    settings_search_clear(settings_search_);
    screens_.push("about");
}

bool Shell::about_open() const { return screens_.top() == "about"; }

void Shell::set_fonts(std::vector<std::string> names, int active) {
    font_names_ = std::move(names);
    if (active >= 0 && active < static_cast<int>(font_names_.size()))
        font_index_ = active;
}

void Shell::set_font_size(int px, int min_px, int max_px) {
    font_px_ = px;
    font_min_ = min_px;
    font_max_ = max_px;
}

void Shell::set_skins(std::vector<std::string> names, int active) {
    skin_names_ = std::move(names);
    if (active >= 0 && active < static_cast<int>(skin_names_.size()))
        skin_index_ = active;
}

void Shell::set_boots(std::vector<std::string> names, int active) {
    boot_names_ = std::move(names);
    if (active >= 0 && active < static_cast<int>(boot_names_.size()))
        boot_index_ = active;
}

void Shell::set_sounds(std::vector<std::string> names, int active) {
    sound_names_ = std::move(names);
    if (active >= 0 && active < static_cast<int>(sound_names_.size()))
        sound_index_ = active;
}

void Shell::set_shelves(std::vector<ShelfOption> options, int active) {
    shelf_options_ = std::move(options);
    const int count = 2 + static_cast<int>(shelf_options_.size());
    shelf_index_ = (active >= 0 && active < count) ? active : 1;  // 越界回退 window
}

void Shell::open_settings() {
    // 设置只在**卡带架**（主机主界面）唤起。暂停/磁带码等是在运行中的卡带之上开的浮层，
    // 从那里跳进设置会让"关掉设置回哪去"变得含糊；卡带运行时读盘/换卡也不该被打断
    if (mode() != ShellMode::shelf) return;
    push_screen(ShellMode::settings);
    settings_cursor_ = 0;
    settings_search_clear(settings_search_);  // 每次进设置都是完整列表
}

bool Shell::settings_on_sound_row() const {
    // 关于页/存档管理是 settings 之上的浮层：它们没有"音效行"，
    // 别让底下的旧光标在浮层里误触发试听
    return !about_open() && !saves_open() && !controls_open() &&
           mode() == ShellMode::settings &&
           static_cast<SettingId>(settings_cursor_) == SettingId::sound_pack;
}

void Shell::set_save_hooks(SaveListFn list, SaveDeleteFn remove, SaveCodeFn code) {
    save_list_ = std::move(list);
    save_delete_ = std::move(remove);
    save_code_ = std::move(code);
}

bool Shell::saves_open() const { return screens_.top() == "saves"; }

void Shell::open_saves() {
    settings_search_clear(settings_search_);  // 与关于页同一规则：进浮层先收起搜索
    screens_.push("saves");
    saves_.open();
    if (save_list_) saves_.set_entries(save_list_());
    ui_state_.forget(save::ScreenState::kScreenId);  // 焦点从第一项开始，不沿用上次屏幕
}

Shell::Intent Shell::update_saves(const Input& input) {
    Intent intent;
    const ui::Rect area = content_rect();
    ui::Frame frame(save::ScreenState::kScreenId, ui_state_, ui_theme_, area, &input,
                    ui::Keys::host());
    saves_.build(frame.root(), area, lang_);

    for (const ui::Event& event : frame.run()) {
        if (event.kind == ui::EventKind::cancelled) {
            saves_.set_confirm(false);
            pop_screen();
            break;
        }

        // 列表行是 option：Enter 产生 changed(confirm=true)，而非 activated；
        // 左右键的 changed(delta) 只是浏览，不该触发导出
        const int index = save::ScreenState::rows.index(event.id);
        if (index >= 0) {
            const bool open_code =
                event.kind == ui::EventKind::activated ||
                (event.kind == ui::EventKind::changed && event.confirm);
            if (!open_code) continue;

            // Enter 在一行存档上 = 查看导出码：数据由 App 钩子读（复用 SaveStore 的导出逻辑），
            // 然后进既有磁带码界面；关掉磁带码会回到存档列表（见 to_paused）
            saves_.select(index);
            const save::Entry* entry = saves_.selected_entry();
            if (!entry || !save_code_) continue;
            std::string cart_name;
            std::string code;
            if (save_code_(*entry, cart_name, code)) {
                const bool available = !code.empty();  // 先判定再 move，避免看空串
                set_tape(std::move(cart_name), std::move(code), available);
            } else {
                set_tape(entry->cart_id, std::string(), false);  // 读不出：按"无存档"处理
            }
            to_tape();
            return intent;
        }
        if (event.kind != ui::EventKind::activated) continue;

        if (event.id == save::ScreenState::kBackId) {
            saves_.set_confirm(false);
            pop_screen();
            break;
        }
        if (event.id == save::ScreenState::kDeleteId) {
            saves_.set_confirm(true);
            break;
        }
        if (event.id == save::ScreenState::kCancelId) {
            saves_.set_confirm(false);
            break;
        }
        if (event.id == save::ScreenState::kConfirmId) {
            const save::Entry* entry = saves_.selected_entry();
            const bool removed = entry && save_delete_ && save_delete_(*entry);
            saves_.set_confirm(false);
            if (removed && save_list_) {
                saves_.set_entries(save_list_());  // 删除后刷新列表
                // 行 id 是按下标编的：删掉一条后旧焦点可能指向不存在的行，重置到第一项
                ui_state_.forget(save::ScreenState::kScreenId);
            }
            break;
        }
    }

    // 焦点行即选中项：上下移动后，删除/导出目标必须跟着变
    const std::string& focused = frame.focused_id();
    const int focused_index = save::ScreenState::rows.index(focused);
    if (focused_index >= 0) saves_.select(focused_index);
    return intent;
}

void Shell::set_control_hooks(ControlsListFn list, ControlsSaveFn save, CaptureFn start,
                               CaptureFn cancel) {
    control_list_ = std::move(list);
    control_save_ = std::move(save);
    control_capture_start_ = std::move(start);
    control_capture_cancel_ = std::move(cancel);
}

bool Shell::controls_open() const { return screens_.top() == "controls"; }

void Shell::open_controls() {
    settings_search_clear(settings_search_);  // 与关于/存档浮层同一规则：进浮层先收起搜索
    screens_.push("controls");
    controls_.open();
    if (control_list_) controls_.set_bindings(control_list_());
    if (control_capture_cancel_) control_capture_cancel_();  // 上一轮没取消的捕获先关掉
    ui_state_.forget(controls::kScreenId);
}

void Shell::set_clipboard_hooks(ClipboardGetFn get, ClipboardSetFn set) {
    clipboard_get_ = std::move(get);
    clipboard_set_ = std::move(set);
}

void Shell::on_key_captured(const std::string& physical) {
    if (!controls_open() || !controls_.capturing()) return;
    const std::string action = controls_.selected_action();
    const std::string replaced = controls_.apply_capture(physical);
    if (control_save_) control_save_(controls_.bindings());
    const bool en = lang_ == Lang::en;
    // 冲突策略：同一物理键已绑别的动作时**覆盖并在页面提示**（不静默吞掉旧绑定）
    if (!replaced.empty())
        controls_.set_status(en ? physical + " was bound to " + replaced + "; now " + action
                                : physical + " 原绑定 " + replaced + "，已覆盖为 " + action);
    else
        controls_.set_status(en ? physical + " -> " + action : physical + " -> " + action);
}

Shell::Intent Shell::update_controls(const Input& input) {
    Intent intent;
    const ui::Rect area = content_rect();
    ui::Frame frame(controls::kScreenId, ui_state_, ui_theme_, area, &input,
                    ui::Keys::host());
    controls_.build(frame.root(), area, lang_);

    for (const ui::Event& event : frame.run()) {
        if (event.kind == ui::EventKind::cancelled) {
            const bool was_capturing = controls_.capturing();
            controls_.cancel_capture();
            if (control_capture_cancel_) control_capture_cancel_();
            if (!was_capturing) pop_screen();
            break;
        }
        if (event.kind != ui::EventKind::activated) continue;
        if (event.id == controls::kBackId || event.id == controls::kCancelId) {
            controls_.cancel_capture();
            if (control_capture_cancel_) control_capture_cancel_();
            if (event.id == controls::kBackId) pop_screen();
            break;
        }
        const int index = controls::rows.index(event.id);
        if (index < 0) continue;
        controls_.select(index);
        if (controls_.capturing()) break;  // 已在捕获：忽略再次激活
        controls_.begin_capture();
        if (control_capture_start_) control_capture_start_();
        break;
    }

    // 焦点行同步选中：上下移动后，Enter 重绑的是当前高亮项
    const std::string& focused = frame.focused_id();
    if (const int index = controls::rows.index(focused); index >= 0) controls_.select(index);
    return intent;
}

void Shell::set_fps(int fps) {
    // 落进档位表：手改配置写了个表外的数（如 75）时，界面不能显示一个不会生效的值
    auto dist = [fps](int value) { return value > fps ? value - fps : fps - value; };
    fps_ = kFpsChoices[0];
    for (int i = 1; i < kFpsChoiceCount; ++i)
        if (dist(kFpsChoices[i]) < dist(fps_)) fps_ = kFpsChoices[i];
}

void Shell::set_crt_level(int level) {
    crt_level_ = level < 0 ? 0 : (level >= kCrtLevelCount ? kCrtLevelCount - 1 : level);
}

void Shell::set_music_volume(int volume) {
    music_volume_ = volume < 0 ? 0 : (volume > 100 ? 100 : volume);
}

void Shell::set_sfx_volume(int volume) {
    sfx_volume_ = volume < 0 ? 0 : (volume > 100 ? 100 : volume);
}

Shell::Intent Shell::update_settings(const Input& input) {
    Intent intent;
    if (controls_open()) return update_controls(input);  // 重绑定浮层：捕获/冲突有自己的状态
    if (saves_open()) return update_saves(input);  // 存档管理浮层有自己的选中/确认逻辑
    if (about_open()) return intent;  // 关于页只画/等 Esc；输入由 App 的 Esc 路由处理

    // F5：请求 App 重扫内容包（skin/sound/boot/font/shelf）；当前卡带与卡带脚本不重载
    if (input.pressed("f5")) intent.reload_content = true;

    // F4：按键重绑定（数据/捕获由 App 钩子注入；Esc 由 App 转到 to_shelf() 并 pop 回设置）
    if (input.pressed("f4")) {
        open_controls();
        return intent;
    }

    // F3：打开存档管理（列表数据由 App 钩子注入；Esc 由 App 转到 to_shelf() 并 pop 回设置）
    if (input.pressed("f3")) {
        open_saves();
        return intent;
    }

    // F1：在设置里打开关于页（settings 栈上 push；Esc pop 回设置）
    if (input.pressed("f1")) {
        open_about();
        return intent;
    }

    const ui::Rect area = settings_area();
    const SettingsContext ctx = make_settings_context();

    // 搜索：/ 进入；编辑期间把本帧文本交给 settings_view 的纯函数。
    // 方向键/Enter 仍由组件处理，所以"过滤后上下选、Enter 改值"保持原语义。
    if (settings_search_.active) {
        if (!input.pressed("slash")) settings_search_apply_text(settings_search_, input.text());
    } else if (input.pressed("slash")) {
        settings_search_begin(settings_search_);
    }

    // 界面只声明"有哪些行、当前值是什么"；上下换焦点、左右改值、事件语义由组件层负责
    ui::Frame frame(kSettingsScreen, ui_state_, ui_theme_, area, &input, ui::Keys::host());
    build_settings(frame.root(), ctx, area, &settings_search_);

    for (const ui::Event& event : frame.run()) {
        if (event.kind == ui::EventKind::cancelled) {
            if (settings_search_.active) {
                settings_search_clear(settings_search_);
            } else {
                pop_screen();
            }
            break;
        }
        if (event.kind != ui::EventKind::changed && event.kind != ui::EventKind::activated) continue;
        const SettingId id = setting_from_row(event.id);
        if (id == SettingId::count) continue;
        if (event.kind == ui::EventKind::activated) {
            if (id == SettingId::back) {
                settings_search_clear(settings_search_);
                pop_screen();
            }
            continue;
        }

        const int step = event.delta;
        auto cycle = [](int index, int count, int by) {
            if (count <= 0) return 0;
            return ((index + by) % count + count) % count;
        };
        auto pick_next = [&](const std::vector<std::string>& names, int& index) {
            if (names.empty() || step == 0) return false;
            index = cycle(index, static_cast<int>(names.size()), step);
            return true;
        };

        switch (id) {
            case SettingId::bezel:
                bezel_ = static_cast<Bezel>(cycle(static_cast<int>(bezel_),
                                                   static_cast<int>(kBezelNames.size()), step));
                intent.bezel_changed = true;
                intent.bezel = bezel_;
                break;
            case SettingId::theme:
                if (pick_next(skin_names_, skin_index_)) {
                    intent.skin_changed = true;
                    intent.skin_index = skin_index_;
                }
                break;
            case SettingId::font:
                if (pick_next(font_names_, font_index_)) {
                    intent.font_changed = true;
                    intent.font_index = font_index_;
                }
                break;
            case SettingId::font_size: {
                const int count = font_max_ - font_min_ + 1;
                if (count <= 0 || step == 0) break;
                int at = font_px_ >= font_min_ && font_px_ <= font_max_ ? font_px_ - font_min_ : 0;
                at = cycle(at, count, step);
                font_px_ = font_min_ + at;
                intent.font_size_changed = true;
                intent.font_size = font_px_;
                break;
            }
            case SettingId::scanlines:
                if (step != 0) {
                    crt_level_ = cycle(crt_level_, kCrtLevelCount, step);
                    intent.crt_changed = true;
                }
                break;
            case SettingId::fps: {
                if (step == 0) break;
                int at = 0;
                for (int i = 0; i < kFpsChoiceCount; ++i)
                    if (kFpsChoices[i] == fps_) at = i;
                fps_ = kFpsChoices[cycle(at, kFpsChoiceCount, step)];
                intent.fps_changed = true;
                break;
            }
            case SettingId::sound_pack:
                // 左右 = 换音效包（App 立即用新包试听）；确认 = 只试听当前包，不切换
                if (event.confirm) {
                    intent.preview_sound = true;
                } else if (pick_next(sound_names_, sound_index_)) {
                    intent.sound_changed = true;
                    intent.sound_index = sound_index_;
                }
                break;
            case SettingId::music_volume:
                if (event.confirm) break;
                music_volume_ = std::clamp(music_volume_ + step * kVolumeStep, 0, 100);
                intent.music_volume_changed = true;
                break;
            case SettingId::sfx_volume:
                if (event.confirm) break;
                sfx_volume_ = std::clamp(sfx_volume_ + step * kVolumeStep, 0, 100);
                intent.sfx_volume_changed = true;
                break;
            case SettingId::boot:
                if (pick_next(boot_names_, boot_index_)) {
                    intent.boot_changed = true;
                    intent.boot_index = boot_index_;
                }
                break;
            case SettingId::shelf_view: {
                const int count = 2 + static_cast<int>(shelf_options_.size());
                if (step == 0) break;
                shelf_index_ = cycle(shelf_index_, count, step);
                intent.shelf_style_changed = true;
                intent.shelf_index = shelf_index_;
                break;
            }
            case SettingId::language:
                if (step == 0) break;
                lang_ = lang_ == Lang::zh ? Lang::en : Lang::zh;  // 两选一，直接翻面
                intent.language_changed = true;
                break;
            default:
                break;
        }
    }

    // 焦点即光标：state.query.cursor 与"音效行试听"都读这一个值，不再各存一份
    const std::string& focused = frame.focused_id();
    const SettingId row = setting_from_row(focused);
    if (row != SettingId::count) {
        const int index = setting_item_index(row);
        if (index >= 0) settings_cursor_ = index;
    } else if (settings_search_.active) {
        settings_cursor_ = -1;  // 过滤到 0 项：没有行被选中，别让旧光标骗过"音效行试听"
    }
    return intent;
}

ui::Rect Shell::settings_area() const {
    const ui::Rect content = content_rect();
    return {content.x + 4, content.y + 5, content.w - 8, content.h - 9};
}

SettingsContext Shell::make_settings_context() const {
    SettingsContext ctx;
    ctx.bezel = bezel_;
    ctx.skins = skin_names_;
    ctx.fonts = font_names_;
    ctx.boots = boot_names_;
    ctx.sounds = sound_names_;
    ctx.skin_index = skin_index_;
    ctx.font_index = font_index_;
    ctx.boot_index = boot_index_;
    ctx.sound_index = sound_index_;
    ctx.crt_level = crt_level_;
    ctx.fps = fps_;
    ctx.music_volume = music_volume_;
    ctx.sfx_volume = sfx_volume_;
    // 内容包显示名按**当前界面语言**解析：语言一切换，同一帧的设置行就跟着变
    ctx.shelves.clear();
    for (const ShelfOption& option : shelf_options_)
        ctx.shelves.push_back(lang_ == Lang::en ? option.en : option.zh);
    ctx.shelf_index = shelf_index_;
    ctx.font_px = font_px_;
    ctx.lang = lang_;
    ctx.theme = ui_theme_;
    return ctx;
}

void Shell::draw_settings(Screen& screen) {
    draw_chrome(screen, tr(lang_, Msg::settings_title), "");

    const ui::Rect area = settings_area();
    ui::Frame frame(kSettingsScreen, ui_state_, ui_theme_, area, nullptr, ui::Keys::host());
    build_settings(frame.root(), make_settings_context(), area, &settings_search_);
    frame.run();  // draw 路径只排布（输入在 update_settings 里已处理）
    frame.paint(screen);

    draw_footer(screen, tr(lang_, Msg::settings_footer));
}

void Shell::draw_controls(Screen& screen) {
    const bool en = lang_ == Lang::en;
    draw_chrome(screen, en ? "CONTROLS" : "按键设置", "");
    const ui::Rect area = content_rect();
    ui::Frame frame(controls::kScreenId, ui_state_, ui_theme_, area, nullptr,
                    ui::Keys::host());
    controls_.build(frame.root(), area, lang_);
    frame.run();  // draw 路径只排布（输入在 update_controls 里已处理）
    frame.paint(screen);
    draw_footer(screen, en ? "[Enter] Rebind   [Esc] Back to settings"
                           : "[Enter] 重绑定   [Esc] 返回设置");
}

void Shell::draw_saves(Screen& screen) {
    const bool en = lang_ == Lang::en;
    draw_chrome(screen, en ? "SAVES" : "存档管理", "");

    const ui::Rect area = content_rect();
    ui::Frame frame(save::ScreenState::kScreenId, ui_state_, ui_theme_, area, nullptr,
                    ui::Keys::host());
    saves_.build(frame.root(), area, lang_);
    frame.run();  // draw 路径只排布（输入在 update_saves 里已处理）
    frame.paint(screen);

    if (saves_.empty() && !saves_.confirming())
        draw_symbol(screen, area, Symbol::disk, style_);
    draw_footer(screen, en ? "[Enter] Select   [Esc] Back" : "[Enter] 确认   [Esc] 返回");
}

void Shell::draw_about(Screen& screen) {
    const bool en = lang_ == Lang::en;
    draw_chrome(screen, en ? "ABOUT" : "关于", "");

    const ui::Rect area = settings_area();
    ui::Frame frame("shell.about", ui_state_, ui_theme_, area, nullptr, ui::Keys::host());
    build_about(frame.root(), lang_, area);
    frame.run();  // 关于页无输入：Esc 由 App 转发到 to_shelf()（pop 回设置）
    frame.paint(screen);

    draw_footer(screen, en ? "[Esc] Back to settings" : "[Esc] 返回设置");
}

} // namespace phos
