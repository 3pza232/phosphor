#include "shell/shell.hpp"

#include "core/text.hpp"
#include "shell/messages.hpp"
#include "shell/symbol.hpp"

#include <algorithm>
#include <charconv>
#include <string_view>
#include <utility>

namespace phos {
namespace {

constexpr int kModsMinWidth = 38;               // MODS 浮窗最小宽度（短名字也别太窄）
constexpr int kModsPad = 6;                     // 列表左右留白：'>' 光标 + 文本起点 + 右边距
constexpr const char* kModsScreen = "shell.mods";
constexpr const char* kModsBox = "mods/box";
constexpr const char* kModsConfirm = "mods/confirm";
constexpr const char* kModsRowPrefix = "mods/row/";
// MODS 行：光标贴内容区左缘，文本从它 +3 列起；"[x] " 前缀由勾选控件自己画
constexpr int kModsIndent = 0;
constexpr int kModsTextGap = 3;
constexpr int kModsRowPadY = 1;   // 浮窗上下各留一行：行区从框内第二行起（旧版面同格）

std::string mods_row_id(int index) { return std::string(kModsRowPrefix) + std::to_string(index); }

/// 由元素 id 反解行号；不是 mod 行返回 false
bool mods_row_index(const std::string& id, int& index) {
    constexpr std::string_view prefix = kModsRowPrefix;
    if (id.rfind(prefix, 0) != 0) return false;
    const char* end = id.data() + id.size();
    const auto result = std::from_chars(id.data() + prefix.size(), end, index);
    return result.ec == std::errc{} && result.ptr == end && index >= 0;
}

/// MODS 浮窗的键位：A / 空格切换勾选、激活确认行。方向键**不交给组件**——
/// 单列光标要跨"滚动窗口"首尾循环，组件级的焦点导航在一个会重新排布的窗口里做不到
ui::Keys mods_keys() {
    ui::Keys keys;
    keys.confirm = {"a", "space"};
    // 方向键与 Tab 都不交给组件：旧版的 Mod 浮窗只认 A/空格，方向键由宿主做光标环绕
    keys.up.clear();
    keys.down.clear();
    keys.left.clear();
    keys.right.clear();
    keys.next_focus.clear();
    keys.prev_focus.clear();
    return keys;
}

} // namespace

void Shell::set_mods(std::vector<ModOption> mods) {
    mods_ = std::move(mods);
}

void Shell::open_mods() {
    if (mods_.empty()) return;   // 没有 mod 就没有可管理的东西
    push_screen(ShellMode::mods);
    // 勾选态 = 当前有效启用态（由 App 从 default_off + 两个配置列表算好）；
    // 快照存下来，"关掉又开回"才不会误判成变化
    mods_checked_.assign(mods_.size(), true);
    for (size_t i = 0; i < mods_.size(); ++i) mods_checked_[i] = mods_[i].enabled;
    // 快照只含现有 mod 的启用态：配置里指向已删除 mod 的陈旧项不算改动，
    // 否则打开后原样确认也会被判成"有变化"而平白重启
    mods_enabled_snapshot_ = mods_enabled_now();
    mods_cursor_ = 0;
}

std::vector<std::string> Shell::mods_enabled_now() const {
    std::vector<std::string> out;
    for (size_t i = 0; i < mods_.size(); ++i)
        if (i < mods_checked_.size() && mods_checked_[i]) out.push_back(mods_[i].id);
    return out;
}

bool Shell::mods_changed() const {
    // 集合语义比较：内容相同即"没变"，与列举顺序、按键历史无关
    auto normalize = [](std::vector<std::string> v) {
        std::sort(v.begin(), v.end());
        v.erase(std::unique(v.begin(), v.end()), v.end());
        return v;
    };
    return normalize(mods_enabled_now()) != normalize(mods_enabled_snapshot_);
}

ui::Rect Shell::mods_box() const {
    const ui::Rect content = content_rect();
    const int items = static_cast<int>(mods_.size()) + 1;  // + 确认（Esc 即取消）
    int h = items + 4;
    const int max_h = content.h - 8;
    if (h > max_h) h = max_h;
    if (h < 6) h = 6;
    // 宽度按最宽的 mod **显示名**算（含 "[x] " 前缀与左右留白），并给一个最小宽度；
    // 列表长时仍单列，只是更高的内容靠滚动容纳
    int w = kModsMinWidth;
    for (const ModOption& mod : mods_) {
        const std::string& name = lang_ == Lang::en ? mod.en : mod.zh;
        const int row = text::display_width("[x] ") + text::display_width(name);
        if (row + kModsPad > w) w = row + kModsPad;
    }
    const int max_w = content.w - 2;
    if (w > max_w) w = max_w;
    return ui::Rect::centered(content, w, h);
}

void Shell::build_mods_dialog(ui::Node& root, const ui::Rect& area) const {
    const ui::Rect box = mods_box();
    const int mods = static_cast<int>(mods_.size());
    const int items = mods + 1;                 // + 确认行（取消由 Esc 承担）
    const int visible = std::max(1, box.h - 4);  // 边框 + 上下各留一行

    ui::Node& dialog = root.add_box(kModsBox, tr(lang_, Msg::mods_title));
    dialog.props.absolute = true;
    dialog.props.x = box.x - area.x;
    dialog.props.y = box.y - area.y;
    dialog.props.width = box.w;
    dialog.props.height = box.h;
    dialog.props.padding = ui::Insets{0, kModsRowPadY, 0, kModsRowPadY};
    dialog.props.border = ui::Border::single;
    dialog.props.opaque = true;
    dialog.props.gap = 0;

    // 滚动窗口：让光标停在中间，首尾夹紧——公式与旧平滑滚动的**目标行**完全相同
    int first = 0;
    if (items > visible) first = std::clamp(mods_cursor_ - visible / 2, 0, items - visible);
    const int row_w = box.w - 2;  // 内容区宽（左右不留内边距）：行宽定死才能按列截断
    for (int index = first; index < first + visible && index < items; ++index) {
        if (index < mods) {
            const ModOption& mod = mods_[static_cast<size_t>(index)];
            const std::string& shown = lang_ == Lang::en ? mod.en : mod.zh;
            const bool on = index < static_cast<int>(mods_checked_.size()) && mods_checked_[index];
            ui::Node& row = dialog.add_checkbox(mods_row_id(index), shown.empty() ? mod.id : shown);
            row.props.width = row_w;
            row.props.indent = kModsIndent;
            row.props.text_gap = kModsTextGap;
            row.props.dim = !on;  // 未勾选 = 不生效：暗色，一眼能分辨（与旧版一致）
        } else {
            ui::Node& confirm = dialog.add_button(
                kModsConfirm, std::string("[ ") + tr(lang_, Msg::mods_confirm) + " ]");
            confirm.props.width = row_w;
            confirm.props.indent = kModsIndent;
            confirm.props.text_gap = kModsTextGap;
        }
    }
}

void Shell::sync_mods_checked(ui::Frame& frame) const {
    for (size_t i = 0; i < mods_.size(); ++i)
        frame.set_checked(mods_row_id(static_cast<int>(i)),
                          i < mods_checked_.size() && mods_checked_[i]);
}

Shell::Intent Shell::update_mods(const Input& input) {
    Intent intent;
    const int mods = static_cast<int>(mods_.size());
    const int items = mods + 1;  // 单列：N 个 mod 行 + 确认（取消由 Esc 承担）
    if (mods == 0) {             // 理论上不会（无 mod 打不开），兜底回架面
        pop_screen();
        return intent;
    }
    // 首尾循环（与旧版一致）。方向键由宿主处理：光标要在会重排的滚动窗口里循环
    if (input.pressed(Key::up))   mods_cursor_ = (mods_cursor_ + items - 1) % items;
    if (input.pressed(Key::down)) mods_cursor_ = (mods_cursor_ + 1) % items;

    const ui::Rect area = content_rect();
    ui::Frame frame(kModsScreen, ui_state_, ui_theme_, area, &input, mods_keys());
    build_mods_dialog(frame.root(), area);
    sync_mods_checked(frame);
    // 焦点只决定"哪一行显示光标/高亮"：A / 空格由组件翻成 changed / activated 事件
    ui_state_.screen(kModsScreen).focus =
        mods_cursor_ < mods ? mods_row_id(mods_cursor_) : std::string(kModsConfirm);

    for (const ui::Event& event : frame.run()) {
        int row = 0;
        if (event.kind == ui::EventKind::changed && mods_row_index(event.id, row)) {
            if (row >= 0 && row < static_cast<int>(mods_checked_.size()))
                mods_checked_[static_cast<size_t>(row)] = event.flag;
        } else if (event.kind == ui::EventKind::activated && event.id == kModsConfirm) {
            if (mods_changed()) {   // 没变就只关窗，不重启
                intent.mods_applied = true;
                // 按每个 mod 的 default_off 把新勾选态拆成两个列表：
                // 默认关的打开→mods_enabled；默认开的关闭→mods_disabled（其余都留在默认侧）
                for (size_t i = 0; i < mods_.size(); ++i) {
                    const ModOption& m = mods_[i];
                    const bool on = i < mods_checked_.size() && mods_checked_[i];
                    if (m.default_off) {
                        if (on) intent.mods_enabled.push_back(m.id);
                    } else if (!on) {
                        intent.mods_disabled.push_back(m.id);
                    }
                }
            }
            pop_screen();
        }
    }
    return intent;
}

void Shell::draw_mods(Screen& screen) {
    draw_chrome(screen, tr(lang_, Msg::mods_title), "");
    if (mods_box().y >= content_rect().y + 16)
        draw_symbol(screen, content_rect(), Symbol::chip, style_, -13);
    const ui::Rect area = content_rect();
    ui::Frame frame(kModsScreen, ui_state_, ui_theme_, area, nullptr);
    build_mods_dialog(frame.root(), area);
    sync_mods_checked(frame);
    frame.run();
    frame.paint(screen);
    draw_footer(screen, tr(lang_, Msg::mods_footer));
}

} // namespace phos
