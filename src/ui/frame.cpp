#include "ui/frame.hpp"

namespace phos::ui {

Keys Keys::host() {
    Keys keys;
    keys.confirm = {"start"};
    keys.cancel = {"escape"};
    return keys;
}

Keys Keys::pad() {
    Keys keys;
    keys.confirm = {"a"};
    keys.cancel = {"b"};
    return keys;
}

Frame::Frame(std::string screen_id, State& state, const Theme& theme, Rect area,
             const Input* input, Keys keys)
    : screen_id_(std::move(screen_id)),
      state_(state),
      theme_(theme),
      area_(area),
      input_(input),
      keys_(std::move(keys)) {
    root_ = make_root(screen_id_);
    root_.props.gap = 0;
}

WidgetState& Frame::widget(std::string_view id) {
    return state_.screen(screen_id_).widgets[std::string(id)];
}

const WidgetState* Frame::find_widget(std::string_view id) const {
    const auto screen = state_.screens.find(screen_id_);
    if (screen == state_.screens.end()) return nullptr;
    const auto it = screen->second.widgets.find(std::string(id));
    return it == screen->second.widgets.end() ? nullptr : &it->second;
}

bool Frame::checked(std::string_view id) const {
    const WidgetState* state = find_widget(id);
    return state && state->checked;
}

void Frame::set_checked(std::string_view id, bool value) { widget(id).checked = value; }

void Frame::ensure_checked(std::string_view id, bool value) {
    if (find_widget(id)) return;
    widget(id).checked = value;
}

void Frame::ensure_field_text(std::string_view id, std::string value) {
    if (find_widget(id) && find_widget(id)->input) return;
    set_field_text(id, std::move(value));
}

const std::string& Frame::field_text(std::string_view id) const {
    const WidgetState* state = find_widget(id);
    if (!state || !state->input) return scratch_text_;
    return state->input->value();
}

void Frame::set_field_text(std::string_view id, std::string value) {
    WidgetState& state = widget(id);
    if (!state.input) state.input = std::make_unique<text::TextInput>();
    state.input->clear();
    state.input->apply(value);
}

} // namespace phos::ui
