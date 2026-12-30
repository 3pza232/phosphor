#pragma once

#include <string>

#include <sol/sol.hpp>

namespace phos {

namespace json { struct Value; }

bool is_lua_integer(const sol::object& value);
/// 存档与联机共用解码后的 JSON 值映射，保留有符号 64 位整数及带 NUL 的表键。
sol::object json_value_to_lua(lua_State* state, const json::Value& value);

/// 消息序列化超出预算时返回空串，调用者不可发送半份 JSON。
std::string lua_message_json(const sol::object& value, size_t max_bytes);

/// 把 Lua 值转成 JSON 片段，供 agent 侧观测（`state.query`）。
///
/// 支持 number / string / boolean / nil；表按 `max_depth` 递归展开为对象，
/// 超出深度的表记为 `{"__table":N}`（N = Lua 原始长度），循环引用自动截断。
/// 单份观测超过 256 KiB 时用 {"__truncated":true} 替代，避免共享表重复展开耗尽内存。
std::string lua_value_to_json(const sol::object& value, int max_depth);

} // namespace phos
