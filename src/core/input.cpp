#include "core/input.hpp"

#include <algorithm>
#include <cctype>

namespace phos {

namespace {

/// 少数几个"显示名和键名不一样"的键：其余按大写显示
constexpr std::pair<const char*, const char*> kDisplayAliases[] = {
    {"mouse1", "LMB"}, {"mouse2", "RMB"}, {"mouse3", "MMB"},
    {"start", "ENTER"}, {"select", "SHIFT"}, {"space", "SPACE"},
    {"comma", ","},     {"period", "."},     {"slash", "/"},
    {"semicolon", ";"}, {"apostrophe", "'"}, {"minus", "-"},
    {"equal", "="},     {"lbrace", "["},     {"rbrace", "]"},
    {"backslash", "\\"}, {"grave", "`"},     {"tab", "TAB"},
    {"insert", "INS"},  {"delete", "DEL"},   {"pageup", "PGUP"},
    {"pagedown", "PGDN"}, {"capslock", "CAPS"}, {"scrolllock", "SCRLK"},
    {"numlock", "NUMLK"}, {"printscreen", "PRTSC"},
    {"kpdecimal", "KP."}, {"kpdivide", "KP/"}, {"kpmultiply", "KP*"},
    {"kpsubtract", "KP-"}, {"kpadd", "KP+"},  {"kpequal", "KP="},
    {"control", "CTRL"}, {"alt", "ALT"}, {"super", "SUPER"},
};

} // namespace

std::string key_display_name(std::string_view name) {
    for (const auto& [key, shown] : kDisplayAliases)
        if (name == key) return shown;
    std::string out;
    if (name.size() == 1) {
        // 字母按大写显示（"a" → "A"），数字与符号原样
        out.push_back(static_cast<char>(std::toupper(static_cast<unsigned char>(name[0]))));
        return out;
    }
    bool first = true;
    for (char c : name) {  // 其余整体大写："f1" → "F1"、"left" → "LEFT"
        const bool lowered = !first && std::isdigit(static_cast<unsigned char>(out.back()));
        out.push_back(static_cast<char>(
            lowered ? c : std::toupper(static_cast<unsigned char>(c))));
        first = false;
    }
    return out;
}

std::optional<InputAction> input_action_from(std::string_view name, bool down) {
    const std::string text(name);
    if (is_host_key(text)) return InputAction{{}, down, text};
    if (text.empty()) return std::nullopt;
    // 任何非空名字都是合法虚拟键：主机不做白名单，卡带想用哪个键就是哪个键
    return InputAction{text, down, {}};
}

int Input::find(std::string_view name) const {
    for (size_t i = 0; i < names_.size(); ++i)
        if (names_[i] == name) return static_cast<int>(i);
    return -1;
}

Input::KeyState Input::state(std::string_view name) const {
    const int i = find(name);
    return i < 0 ? KeyState{} : keys_[static_cast<size_t>(i)];
}

void Input::set_key(std::string_view name, bool down) {
    if (name.empty()) return;
    const int i = find(name);
    if (i < 0) {
        if (!down) return;
        names_.emplace_back(name);
        keys_.emplace_back();
    }
    auto& key = i < 0 ? keys_.back() : keys_[static_cast<size_t>(i)];
    if (key.down == down) return;
    key.down = down;
    if (down) {
        key.pressed = true;
        key.since = frame_;
    } else {
        key.released = true;
    }
}

float Input::duration(std::string_view name) const {
    const auto key = state(name);
    // 先减整数帧再转秒，长时间运行后仍能精确区分相邻两帧。
    return key.down ? static_cast<float>(frame_ - key.since) / kLogicFps : 0.0f;
}

void Input::push_text(std::string text) {
    text_ += std::move(text);
}

std::string Input::any_pressed() const {
    for (size_t i = 0; i < names_.size(); ++i)
        if (keys_[i].pressed) return names_[i];
    return {};
}

void Input::release_all() {
    pointer.dx = pointer.dy = pointer.wheel = 0;
    for (auto& key : keys_) {
        key.released |= key.down;
        key.down = false;
        key.pressed = false;
    }
}

void Input::suspend() {
    // 系统取消触摸可能先于暂停，焦点和生命周期通知也可能重复到达。
    pointer.dx = pointer.dy = pointer.wheel = 0;
    pointer.inside = false;
    text_.clear();
    for (auto& key : keys_) {
        key.released = key.was_down;
        key.down = key.pressed = false;
    }
}

void Input::reset_session() {
    const bool focused = pointer.focused;
    pointer = {};
    pointer.focused = focused;
    text_.clear();
    frame_ = 0;
    // 保留内置键和向量容量，丢弃运行时注册的虚拟键。
    const size_t count = kBuiltinKeyNames.size();
    names_.resize(count);
    keys_.assign(count, KeyState{});
}

bool action_state(const Input& input, std::string_view name,
                  const std::vector<std::string>* keys, ActionState state) {
    if (!keys) {
        // 未注册：默认映射同名虚拟键（不建表、不分配）
        switch (state) {
            case ActionState::down: return input.down(name);
            case ActionState::pressed: return input.pressed(name);
            case ActionState::released: return input.released(name);
        }
        return false;
    }
    for (const std::string& key : *keys) {
        const bool hit = state == ActionState::down     ? input.down(key)
                         : state == ActionState::pressed ? input.pressed(key)
                                                         : input.released(key);
        if (hit) return true;  // 多键任一满足
    }
    return false;  // 已注册但空表：恒 false
}

} // namespace phos
