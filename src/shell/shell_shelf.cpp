#include "shell/shell.hpp"

#include "shell/layout.hpp"
#include "shell/messages.hpp"

#include <algorithm>
#include <numeric>
#include <utility>

namespace phos {

namespace {
constexpr const char* kShelfScreen = "shell.shelf";
constexpr const char* kShelfSearchField = "shelf/search";
constexpr int kShelfSearchMaxW = 38;  // 搜索浮窗宽度上限（窄屏按可用宽度收缩）
/// 搜索框：居中覆盖标题栏，保留两侧的藏带室标题和计数
ui::Rect search_box(const ui::Rect& content) {
    const int room = content.w - 4;
    const int w = std::min(room, kShelfSearchMaxW);
    return ui::Rect{content.x + (content.w - w) / 2, content.y + ShellLayout::kTitleY, w, 3};
}

} // namespace

void Shell::set_carts(std::vector<CartInfo> carts) {
    carts_ = std::move(carts);
    if (shelf_cursor_ >= static_cast<int>(carts_.size())) shelf_cursor_ = 0;
    refresh_shelf_results();
    shelf_pos_ = static_cast<float>(shelf_cursor_);
}

std::string Shell::cart_path_at(int index) const {
    if (index < 0 || index >= static_cast<int>(carts_.size())) return {};
    return carts_[index].path;
}

std::string Shell::cart_id_at(int index) const {
    if (index < 0 || index >= static_cast<int>(carts_.size())) return {};
    return carts_[index].id;
}

void Shell::focus_cart(const std::string& id) {
    if (id.empty()) return;
    for (size_t i = 0; i < carts_.size(); ++i) {
        if (carts_[i].id == id) {
            if (shelf_positions_[i] < 0) cancel_shelf_search();
            shelf_cursor_ = static_cast<int>(i);
            shelf_pos_ = static_cast<float>(i);  // 视窗样式不要滑一段动画，直接落位
            return;
        }
    }
}

void Shell::cancel_shelf_search() {
    shelf_search_.cancel();
    refresh_shelf_results();
}

void Shell::refresh_shelf_results() {
    filtered_carts_.clear();
    if (shelf_search_.query().empty()) {
        shelf_order_.resize(carts_.size());
        std::iota(shelf_order_.begin(), shelf_order_.end(), 0);
        shelf_positions_ = shelf_order_;
        return;
    }
    shelf_order_ = shelf_search_.match(carts_);
    shelf_positions_.assign(carts_.size(), -1);
    filtered_carts_.reserve(shelf_order_.size());
    for (int index : shelf_order_) {
        shelf_positions_[index] = static_cast<int>(filtered_carts_.size());
        filtered_carts_.push_back(carts_[index]);
    }
    if (!shelf_order_.empty() && shelf_positions_[shelf_cursor_] < 0)
        shelf_cursor_ = shelf_order_.front();
}

int Shell::shown_cursor() const {
    return shelf_order_.empty() ? 0 : std::max(0, shelf_positions_[shelf_cursor_]);
}

Shell::Intent Shell::update_shelf(const Input& input) {
    Intent intent;

    // 输入框开着时，这一帧敲的字符全进查询串：方向键、插卡、搜索键都让位给打字。
    // 结算放在这里而不是让 App 代为转发——搜索是架面自己的状态
    if (shelf_search_.editing()) {
        if (!input.text().empty()) {
            shelf_search_.apply_text(input.text());
            refresh_shelf_results();
        }
        if (input.pressed(Key::start)) shelf_search_.commit();
        // Esc 在这里不处理：架面上的 Esc 是主机关机键，由 App::handle_escape 统一裁决
        return intent;
    }
    if (input.pressed("f")) shelf_search_.begin_edit();
    // M：打开 Mod 管理器（仅当有 mod 时）。架面上的自定义键，与 F 搜索同级
    if (!mods_.empty() && input.pressed("m")) {
        open_mods();
        return intent;
    }

    if (!shelf_order_.empty()) {
        const int n = static_cast<int>(shelf_order_.size());
        if (shelf_positions_[shelf_cursor_] < 0) shelf_cursor_ = shelf_order_.front();
        auto move = [&](int delta) {
            // 自定义卡带架声明的列数可能远大于卡带数。
            const int at = static_cast<int>(((static_cast<long long>(shown_cursor()) + delta) % n + n) % n);
            shelf_cursor_ = shelf_order_[at];
        };

        const bool external = bool(shelf_painter_);  // 内容包接管时的二维导航
        const int cols = shelf_cols();            // 0 = 包未声明列数
        if (input.pressed(Key::left))  move(-1);
        if (input.pressed(Key::right)) move(1);
        if (input.pressed(Key::up)) {
            if (external)
                move(-(cols > 0 ? cols : 1));  // 逐行上移；无列数声明也至少动一格
            else if (shelf_index_ == 0)
                move(-1);  // 列表样式下用上下键更符合直觉（内置行为不变）
        }
        if (input.pressed(Key::down)) {
            if (external)
                move(cols > 0 ? cols : 1);
            else if (shelf_index_ == 0)
                move(1);
        }
    }

    // 主机界面按 PC 习惯：Enter 插卡，Esc 返回/关机，F2 进设置（F2 由 App 转发到 open_settings）
    if (input.pressed(Key::start) && !shelf_order_.empty() && carts_[shelf_cursor_].error.empty()) {
        intent.insert_cart = true;
        intent.cart_index = shelf_cursor_;
    }
    return intent;
}

ShelfView Shell::shelf_view(const std::vector<CartInfo>& shown, int cursor) const {
    // 搜索生效时不做滑动动效：那个动效状态是按**整表**下标攒的，过滤后下标含义变了，
    // 混用会让图标来回窜。瞬时定位更好——搜东西时没人想等动画
    const float position = shelf_search_.visible() ? static_cast<float>(cursor) : shelf_pos_;
    // 内置样式只区分 list / window；有画家 = 内容区由内容包接管（external 标记）
    const ShelfStyle style = shelf_index_ == 0 ? ShelfStyle::list : ShelfStyle::window;
    return ShelfView{&shown, style,         cursor, position,          lang_,
                     static_cast<bool>(shelf_painter_), ui_theme_, time_, skin_.landscape};
}

void Shell::draw_shelf(Screen& screen) {
    const auto& shown = shelf_search_.query().empty() ? carts_ : filtered_carts_;
    const int cursor = shown_cursor();
    const std::string counter = shown.empty()
        ? std::string("0 / 0")
        : std::to_string(cursor + 1) + " / " + std::to_string(shown.size());
    draw_chrome(screen, tr(lang_, Msg::shelf_title), counter);

    const ui::Rect content = content_rect();
    shelf_layered_ = false;
    shelf::draw(screen, content, shelf_view(shown, cursor), style_, shelf_painter_);

    if (shelf_layered_ && !shelf_search_.visible()) return;
    if (shelf_search_.visible()) {
        // 浮窗外框仍用绘制原语：它的标题是**这道浮层**的一部分，这里保持逐字节不变
        const ui::Rect box = search_box(content);
        ui::fill(screen, box, U' ', style_.fg, style_.bg);
        ui::frame(screen, box, tr(lang_, Msg::shelf_search_title), style_);

        // 输入行是一个真正的文本域：查询串的真源仍在 ShelfSearch（它参与匹配与输入法判定），
        // 所以这里用"只排布/绘制"的帧，字符结算仍在 update_shelf 里——界面状态不存两份
        ui::Frame frame(kShelfScreen, ui_state_, ui_theme_, content, nullptr, ui::Keys::host());
        ui::Node& field = frame.root().add(ui::Kind::field, kShelfSearchField);
        field.props.absolute = true;
        field.props.x = box.x + 2 - content.x;
        field.props.y = box.y + 1 - content.y;
        field.props.width = box.w - 4;
        field.props.text = shelf_search_.editing() ? "_" : "";  // 空查询时的光标占位
        // 未输入时不抢焦点：否则已确认的搜索框会多挂一个光标，看起来像还在打字
        field.props.enabled = shelf_search_.editing();
        frame.set_field_text(kShelfSearchField, shelf_search_.query());
        frame.run();  // draw 路径只排布
        frame.paint(screen);
    }

    if (!shelf_search_.visible()) {
        std::string hints = tr(lang_, Msg::shelf_insert_hint);
        if (!mods_.empty()) hints += std::string("   ") + tr(lang_, Msg::mods_hint);
        draw_footer(screen, hints);
    } else if (shown.empty() && !carts_.empty())
        draw_footer(screen, tr(lang_, Msg::shelf_search_empty));
    else
        draw_footer(screen, tr(lang_, Msg::shelf_search_hint));

    // 输入框与提示始终位于外部脚本图层之上，文字视图和窗口复用同一次排版。
    if (shelf_layered_) {
        if (shelf_overlay_.width() != content.w || shelf_overlay_.height() != content.h)
            shelf_overlay_.resize(content.w, content.h);
        shelf_overlay_.clear_transparent();
        auto copy = [&](ui::Rect rect) {
            for (int y = rect.y; y < rect.y + rect.h; ++y)
                for (int x = rect.x; x < rect.x + rect.w; ++x)
                    shelf_overlay_.set(x - content.x, y - content.y, screen.at(x, y));
        };
        copy(search_box(content));
        copy({content.x, content.bottom() - ShellLayout::kFooterGap, content.w, 3});
    }
}

} // namespace phos
