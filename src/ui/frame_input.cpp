#include "ui/frame.hpp"

#include "core/screen.hpp"
#include "core/surface.hpp"
#include "core/text.hpp"
#include "ui/layout.hpp"

#include <algorithm>
#include <cmath>

namespace phos::ui {

namespace {

text::TextInput::Filter filter_for(FieldFilter filter) {
    switch (filter) {
        case FieldFilter::ascii: return text::TextInput::accept_ascii;
        case FieldFilter::digits: return text::TextInput::accept_digits;
        case FieldFilter::hex: return text::TextInput::accept_hex;
        case FieldFilter::letters: return text::TextInput::accept_letters;
        case FieldFilter::any: return text::TextInput::accept_any;
        case FieldFilter::printable:
        default: return text::TextInput::accept_printable;
    }
}

void ensure_visible(WidgetState& state, int count, int visible) {
    if (count <= 0) {
        state.cursor = 0;
        state.scroll = 0;
        return;
    }
    state.cursor = std::clamp(state.cursor, 0, count - 1);
    if (visible < 1) visible = 1;
    if (state.cursor < state.scroll) state.scroll = state.cursor;
    if (state.cursor >= state.scroll + visible) state.scroll = state.cursor - visible + 1;
    state.scroll = std::clamp(state.scroll, 0, std::max(0, count - visible));
}

/// 列表/选项/勾选等可聚焦项的下标：找不到返回 -1
int index_of(const std::vector<Node*>& nodes, const std::string& id) {
    for (size_t i = 0; i < nodes.size(); ++i)
        if (nodes[i]->id == id) return static_cast<int>(i);
    return -1;
}

bool any_pressed(const Input& input, const std::vector<std::string>& names) {
    for (const std::string& name : names)
        if (input.pressed(name)) return true;
    return false;
}

/// scroll：把状态里的偏移写回节点（首次用声明值初始化）；布局只认节点字段
void sync_scroll_nodes(Node& node, State& state, const std::string& screen_id) {
    if (node.kind == Kind::scroll) {
        WidgetState& widget_state = state.screen(screen_id).widgets[node.id];
        if (!widget_state.scroll_ready) {
            widget_state.scroll = std::max(0, node.props.scroll);
            widget_state.scroll_x = std::max(0, node.props.scroll_x);
            widget_state.scroll_ready = true;
        }
        node.props.scroll = widget_state.scroll;
        node.props.scroll_x = widget_state.scroll_x;
    }
    for (Node& child : node.children) sync_scroll_nodes(child, state, screen_id);
}

Node* find_descendant(Node& node, const std::string& id) {
    if (node.id == id) return &node;
    for (Node& child : node.children)
        if (Node* found = find_descendant(child, id)) return found;
    return nullptr;
}

/// 焦点进入 scroll 视口外时把它滚进来；返回是否发生变化（需要重新布局）
bool follow_focus_scroll(Node& node, const std::string& focus, State& state,
                         const std::string& screen_id) {
    bool changed = false;
    if (node.kind == Kind::scroll) {
        Node* focused = find_descendant(node, focus);
        if (focused && (node.inner.h > 0 || node.inner.w > 0)) {
            WidgetState& widget_state = state.screen(screen_id).widgets[node.id];
            const int top = node.inner.y;
            const int bottom = node.inner.y + node.inner.h;
            int desired = widget_state.scroll;
            if (focused->rect.y < top) {
                desired -= top - focused->rect.y;
            } else if (focused->rect.y + focused->rect.h > bottom) {
                desired += focused->rect.y + focused->rect.h - bottom;
            }
            desired = std::max(0, desired);
            if (!node.children.empty()) {
                const Node& last = node.children.back();
                const int content_bottom =
                    last.rect.y + last.rect.h - (node.inner.y - widget_state.scroll);
                desired = std::min(desired, std::max(0, content_bottom - node.inner.h));
            }
            if (desired != widget_state.scroll) {
                widget_state.scroll = desired;
                node.props.scroll = desired;
                changed = true;
            }

            // 横向同一套规则：焦点左右出视口时刚好滚进来，右界按内容右边缘钳制
            const int left = node.inner.x;
            const int right = node.inner.x + node.inner.w;
            int desired_x = widget_state.scroll_x;
            if (focused->rect.x < left) {
                desired_x -= left - focused->rect.x;
            } else if (focused->rect.x + focused->rect.w > right) {
                desired_x += focused->rect.x + focused->rect.w - right;
            }
            desired_x = std::max(0, desired_x);
            if (!node.children.empty()) {
                const Node& last = node.children.back();
                const int content_right =
                    last.rect.x + last.rect.w - (node.inner.x - widget_state.scroll_x);
                desired_x = std::min(desired_x, std::max(0, content_right - node.inner.w));
            }
            if (desired_x != widget_state.scroll_x) {
                widget_state.scroll_x = desired_x;
                node.props.scroll_x = desired_x;
                changed = true;
            }
        }
    }
    for (Node& child : node.children)
        if (follow_focus_scroll(child, focus, state, screen_id)) changed = true;
    return changed;
}

} // namespace

std::vector<Event> Frame::run() {
    ScreenState& screen = state_.screen(screen_id_);
    sync_scroll_nodes(root_, state_, screen_id_);
    measure(root_, area_.w, theme_);
    arrange(root_, area_, theme_);
    std::vector<Node*> focusables;
    collect_focusables(root_, focusables);

    focused_id_.clear();
    int focus_index = 0;
    if (!focusables.empty()) {
        focus_index = index_of(focusables, screen.focus);
        if (focus_index < 0) focus_index = 0;
        screen.focus = focusables[static_cast<size_t>(focus_index)]->id;
        focused_id_ = screen.focus;
    }
    ime_requested_ = false;
    if (!input_) return {};

    // 文本只喂给聚焦的输入框（其余控件不消费）
    Node* focused = focusables.empty() ? nullptr : focusables[static_cast<size_t>(focus_index)];
    if (focused && focused->kind == Kind::field) {
        WidgetState& state = widget(focused->id);
        if (!state.input)
            state.input = std::make_unique<text::TextInput>(filter_for(focused->props.filter),
                                                            static_cast<size_t>(
                                                                std::max(0, focused->props.max_chars)));
        state.input->apply(input_->text());
        ime_requested_ = true;
    }

    std::vector<Event> events;
    // 方向键：点按立即生效；按住超过延迟后按固定帧间隔重复（列表翻长页时不必连点）。
    // 延迟/间隔来自主题度量：skin.lua 的 ui.metrics 可覆盖，默认 18/3 帧（≈300ms/50ms@60Hz）。
    // 这里再夹一次下限：Theme 可被代码直接构造，坏值不应把重复逻辑变成除零/死循环
    const int repeat_delay = std::max(1, theme_.metrics.repeat_delay);
    const int repeat_interval = std::max(1, theme_.metrics.repeat_interval);
    const auto nav = [&screen, this, repeat_delay, repeat_interval](const std::string& key,
                                                                    bool pressed) {
        if (pressed) {
            screen.repeat_key = key;
            screen.repeat_frames = 0;
            return true;
        }
        if (!input_->down(key)) {
            if (screen.repeat_key == key) {
                screen.repeat_key.clear();
                screen.repeat_frames = 0;
            }
            return false;
        }
        if (screen.repeat_key != key) {
            screen.repeat_key = key;
            screen.repeat_frames = 0;
            return false;
        }
        ++screen.repeat_frames;
        if (screen.repeat_frames < repeat_delay) return false;
        return (screen.repeat_frames - repeat_delay) % repeat_interval == 0;
    };
    const bool up = nav(keys_.up, input_->pressed(keys_.up));
    const bool down = nav(keys_.down, input_->pressed(keys_.down));
    const bool next_focus = input_->pressed(keys_.next_focus);
    const bool prev_focus = input_->pressed(keys_.prev_focus);
    const bool left = nav(keys_.left, input_->pressed(keys_.left));
    const bool right = nav(keys_.right, input_->pressed(keys_.right));
    const bool confirm = any_pressed(*input_, keys_.confirm);
    const bool cancel = any_pressed(*input_, keys_.cancel);

    if (cancel) {
        Event event;
        event.kind = EventKind::cancelled;
        event.id = focused_id_;
        events.push_back(std::move(event));
    }

    handle_focus_nav(focusables, events, up, down, left, right, confirm, next_focus, prev_focus);
    // 焦点若被滚出视口，把滚动偏移追上去并重新布局一次（只有真正变化才重排）
    if (follow_focus_scroll(root_, focused_id_, state_, screen_id_)) {
        measure(root_, area_.w, theme_);
        arrange(root_, area_, theme_);
    }
    return events;
}

void Frame::handle_focus_nav(std::vector<Node*>& focusables, std::vector<Event>& events, bool up,
                             bool down, bool left, bool right, bool confirm, bool next_focus,
                             bool prev_focus) {
    if (focusables.empty()) return;

    ScreenState& screen = state_.screen(screen_id_);
    int focus_index = index_of(focusables, focused_id_);
    if (focus_index < 0) focus_index = 0;

    // Tab / Shift(Tab) 显式换焦点：列表用上下移动光标，靠它才能离开列表去表单控件
    if (next_focus || prev_focus) {
        const int count = static_cast<int>(focusables.size());
        const int step = next_focus ? 1 : -1;
        focus_index = ((focus_index + step) % count + count) % count;
        screen.focus = focusables[static_cast<size_t>(focus_index)]->id;
        focused_id_ = screen.focus;
        return;
    }

    // 方向键落入列表内部：列表自己移动光标（焦点留在列表上），这是"一个列表就是一屏"的形态
    if (focusables[static_cast<size_t>(focus_index)]->kind == Kind::list) {
        Node& list = *focusables[static_cast<size_t>(focus_index)];
        WidgetState& state = widget(list.id);
        const int count = static_cast<int>(list.props.items.size());
        const int step = (up ? -1 : 0) + (down ? 1 : 0);
        if (step != 0 && count > 0) {
            int next = state.cursor;
            for (int guard = 0; guard < count; ++guard) {
                next = (next + step + count) % count;
                const bool disabled = static_cast<size_t>(next) < list.props.disabled.size() &&
                                      list.props.disabled[static_cast<size_t>(next)];
                if (!disabled) break;
            }
            state.cursor = next;
            ensure_visible(state, count, list.inner.h);
        }
        if (confirm && count > 0) {
            const int cursor = std::clamp(state.cursor, 0, count - 1);
            const bool disabled = static_cast<size_t>(cursor) < list.props.disabled.size() &&
                                  list.props.disabled[static_cast<size_t>(cursor)];
            if (!disabled) {
                Event event;
                event.kind = EventKind::activated;
                event.id = list.id;
                event.index = cursor;
                events.push_back(std::move(event));
            }
        }
        return;
    }

    // 表单形态：上下换焦点，左右改值，确认激活
    if (up || down) {
        const int count = static_cast<int>(focusables.size());
        focus_index = (focus_index + (down ? 1 : -1) + count) % count;
        screen.focus = focusables[static_cast<size_t>(focus_index)]->id;
        focused_id_ = screen.focus;
    }

    Node& focused = *focusables[static_cast<size_t>(focus_index)];
    WidgetState& state = widget(focused.id);

    if (focused.kind == Kind::option) {
        int delta = 0;
        if (left && !right) delta = -1;
        else if (right && !left) delta = 1;
        else if (confirm && !left && !right) delta = 1;
        if (delta != 0) {
            Event event;
            event.kind = EventKind::changed;
            event.id = focused.id;
            event.delta = delta;
            event.confirm = confirm && !left && !right;
            events.push_back(std::move(event));
        }
        return;
    }
    if (focused.kind == Kind::checkbox) {
        if (confirm) {
            state.checked = !state.checked;
            Event event;
            event.kind = EventKind::changed;
            event.id = focused.id;
            event.flag = state.checked;
            events.push_back(std::move(event));
        }
        return;
    }
    if (focused.kind == Kind::button) {
        if (confirm) {
            Event event;
            event.kind = EventKind::activated;
            event.id = focused.id;
            events.push_back(std::move(event));
        }
        return;
    }
    if (focused.kind == Kind::field) {
        ensure_visible(state, 1, 1);
        if (confirm) {
            Event event;
            event.kind = EventKind::submitted;
            event.id = focused.id;
            event.text = state.input ? state.input->value() : std::string();
            events.push_back(std::move(event));
        }
    }
}

} // namespace phos::ui
