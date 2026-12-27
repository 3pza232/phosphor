#include "api/host_modules.hpp"
#include "api/host_api.hpp"
#include "api/text_field.hpp"
#include "core/log.hpp"

#include <sol/sol.hpp>

namespace phos {

namespace {

/// 动作表查询：未注册返回 nullptr（调用方据此走"默认映射同名虚拟键"）
const std::vector<std::string>* action_keys_for(const HostContext& host, const std::string& name) {
    const auto it = host.input_actions.find(name);
    return it == host.input_actions.end() ? nullptr : &it->second;
}

/// 动作名/绑定键名的最小合法性：可见 ASCII、非空、长度受限（虚拟键名本来就长这样）
bool valid_input_name(const std::string& name) {
    if (name.empty() || name.size() > 64) return false;
    for (unsigned char c : name) {
        if (c < 33 || c > 126) return false;
    }
    return true;
}

} // namespace

void register_input_api(sol::state& lua, HostContext& host) {
    sol::table phos = lua["phos"];
    // --- phos.input ---
    sol::table input = phos.create_named("input");
    // 键就是名字：主机不做白名单，任何名字都能查（没见过 = 一直是松开）。
    // 卡带因此可以要多少键就多少键，也能读存档里的绑定名直接查状态
    input["down"] = [&host](const std::string& key) { return host.input->down(key); };
    input["pressed"] = [&host](const std::string& key) { return host.input->pressed(key); };
    input["released"] = [&host](const std::string& key) { return host.input->released(key); };

    // 动作映射：把"跳跃/确认/左"绑到一组虚拟键，查询时任一键满足即为真。
    // keys 省略或 nil = 只查询；未注册的动作默认映射同名虚拟键（action_down("left")==down("left")）。
    // 动作表按脚本会话存在（HostContext::input_actions，HostCartBinding 清理），不写盘、不跨卡带。
    input["action"] = [&host, &lua](const std::string& name,
                                    sol::optional<sol::object> keys) -> sol::object {
        if (!valid_input_name(name)) {
            log::warn("phos.input.action: invalid action name");
            return sol::nil;
        }
        if (keys && keys->get_type() != sol::type::nil) {
            std::vector<std::string> list;
            const sol::object value = *keys;
            if (value.is<std::string>()) {
                list.push_back(value.as<std::string>());
            } else if (value.is<sol::table>()) {
                const sol::table table = value.as<sol::table>();
                // 只接受数组形态：带字符串键的表不是"键列表"，按非法处理
                for (const auto& entry : table) {
                    if (!entry.first.is<long long>()) {
                        log::warn("phos.input.action: keys must be an array of strings");
                        return sol::nil;
                    }
                }
                for (std::size_t i = 1; i <= table.size(); ++i) {
                    const sol::object item = table[static_cast<int>(i)];
                    if (!item.is<std::string>()) {
                        log::warn("phos.input.action: keys must be an array of strings");
                        return sol::nil;
                    }
                    list.push_back(item.as<std::string>());
                }
            } else {
                log::warn("phos.input.action: keys must be a string or an array of strings");
                return sol::nil;
            }
            if (list.size() > 16) {
                log::warn("phos.input.action: too many keys (max 16)");
                return sol::nil;
            }
            for (const std::string& key : list) {
                if (!valid_input_name(key)) {
                    log::warn("phos.input.action: invalid key name");
                    return sol::nil;
                }
            }
            host.input_actions[name] = std::move(list);
        }
        // 返回当前键列表；未注册时返回 { name }，与默认映射一致
        sol::table out = lua.create_table();
        if (const std::vector<std::string>* current = action_keys_for(host, name)) {
            for (std::size_t i = 0; i < current->size(); ++i)
                out[static_cast<int>(i) + 1] = (*current)[i];
        } else {
            out[1] = name;
        }
        return sol::make_object(lua, out);
    };
    input["action_down"] = [&host](const std::string& name) {
        return host.input && action_state(*host.input, name, action_keys_for(host, name),
                                          ActionState::down);
    };
    input["action_pressed"] = [&host](const std::string& name) {
        return host.input && action_state(*host.input, name, action_keys_for(host, name),
                                          ActionState::pressed);
    };
    input["action_released"] = [&host](const std::string& name) {
        return host.input && action_state(*host.input, name, action_keys_for(host, name),
                                          ActionState::released);
    };
    input["mouse"] = [&host, &lua]() {
        const auto& p = host.input->pointer;
        return lua.create_table_with("x", p.x, "y", p.y, "dx", p.dx, "dy", p.dy,
                                     "wheel", p.wheel, "inside", p.inside, "focused", p.focused,
                                     "captured", p.capture);
    };
    input["capture_mouse"] = [&host](bool on) { host.input->pointer.capture = on; };
    input["key_name"] = [](const std::string& key) { return key_display_name(key); };
    // 本帧输入的文本（UTF-8；可含多字节字符与退格 '\b'）
    input["text"] = [&host]() { return host.input->text(); };
    // 已按住的秒数：长按类手感（"按住越走越快"）不必由卡带自己攒计时
    input["duration"] = [&host](const std::string& key) { return host.input->duration(key); };
    // 主机见过的所有键名（内置十颗排在最前）：写"按任意键改绑定"这类界面时遍历它
    input["keys"] = [&host, &lua]() {
        sol::table out = lua.create_table();
        int index = 1;
        for (const std::string& name : host.input->names()) out[index++] = name;
        return out;
    };

    // 本帧新按下的键（任意一个），返回虚拟键名或 nil。
    // 给"让玩家按一个键来完成绑定"用：拿到名字可以存进存档，
    // 再用 phos.input.key_name() 显示成键盘上真实的键。
    // 主机保留键（Esc / F2）不在其中——它们永远属于主机。
    input["any_pressed"] = [&host, &lua]() -> sol::object {
        const std::string name = host.input->any_pressed();
        if (name.empty()) return sol::nil;
        return sol::make_object(lua, name);
    };

    // --- phos.input.field：文本输入框缓冲 ---
    // 过滤、按码点退格、限长都交给主机的 TextInput（与磁带码输入同一套实现），
    // 卡带只管 feed() 与读 value()——"删掉一个中文字"因此不会变成半个字符。
    lua.new_usertype<CartTextField>(
        "phos.TextField", sol::no_constructor,
        "feed",
        [&host](CartTextField& self) {
            self.feed(host.time, host.input->text());
            // 声明"要收中文"的框被喂的**这一帧**，举手告诉主机打开系统输入法（见 HostContext::ime_wanted）
            if (self.ime()) host.ime_wanted = true;
        },
        "clear", &CartTextField::clear, "value", sol::property(&CartTextField::value),
        "count", sol::property(&CartTextField::count));

    input["field"] = [&lua](sol::optional<sol::table> cfg) -> CartTextField {
        std::string preset = "any";
        std::size_t max_chars = 0;
        bool ime = false;
        bool has_custom = false;
        sol::protected_function custom;
        if (cfg) {
            sol::object filter = (*cfg)["filter"];
            if (filter.is<std::string>()) {
                preset = filter.as<std::string>();
            } else if (filter.is<sol::function>()) {
                custom = filter.as<sol::protected_function>();
                has_custom = true;
            }
            sol::object limit = (*cfg)["max"];
            if (limit.is<double>() || limit.is<int>()) {
                const int requested = limit.as<int>();
                max_chars = requested > 0 ? static_cast<std::size_t>(requested) : 0;
            }
            sol::object ime_flag = (*cfg)["ime"];
            if (ime_flag.is<bool>()) ime = ime_flag.as<bool>();
        }

        text::TextInput::Filter accept = text::TextInput::accept_any;
        if (has_custom) {
            // 卡带自己给的过滤器：回调出错按"不接受"处理，绝不把输入通道带崩
            accept = [custom](char32_t cp) mutable {
                const auto result = custom(static_cast<lua_Integer>(cp));
                return result.valid() && result.get<bool>();
            };
        } else if (preset == "printable") {
            accept = text::TextInput::accept_printable;
        } else if (preset == "ascii") {
            accept = text::TextInput::accept_ascii;
        } else if (preset == "digits") {
            accept = text::TextInput::accept_digits;
        } else if (preset == "hex") {
            accept = text::TextInput::accept_hex;
        } else if (preset == "letters") {
            accept = text::TextInput::accept_letters;
        } else if (preset != "any") {
            // 写错预设名不该静默变成"全收"，那会让卡带以为过滤生效了
            log::warn("phos.input.field: unknown filter '" + preset + "', using 'any'");
        }
        return CartTextField(std::move(accept), max_chars, ime);
    };
}

} // namespace phos
