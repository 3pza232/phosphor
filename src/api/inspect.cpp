#include "api/inspect.hpp"

#include "core/json_lite.hpp"

#include <array>
#include <cmath>
#include <string_view>

namespace phos {

// 必须看原始类型。INT64_MAX 经 double 舍入后会变成 2^63。
bool is_lua_integer(const sol::object& value) {
    if (value.get_type() != sol::type::number) return false;
    auto* state = value.lua_state();
    value.push();
    const bool integer = lua_isinteger(state, -1);
    lua_pop(state, 1);
    return integer;
}

sol::object json_value_to_lua(lua_State* state, const json::Value& value) {
    switch (value.kind) {
        case json::Value::Kind::text: return sol::make_object(state, value.text);
        case json::Value::Kind::number: {
            if (value.integer)
                return sol::make_object(state, static_cast<lua_Integer>(*value.integer));
            // 兼容旧文件与以小数形式保存的安全整数。
            const double n = value.number;
            if (std::abs(n) < 0x1p53 && std::trunc(n) == n)
                return sol::make_object(state, static_cast<lua_Integer>(n));
            return sol::make_object(state, n);
        }
        case json::Value::Kind::boolean: return sol::make_object(state, value.boolean);
        case json::Value::Kind::array: {
            sol::table table = sol::state_view(state).create_table();
            for (size_t i = 0; i < value.items.size(); ++i)
                table[static_cast<int>(i) + 1] = json_value_to_lua(state, value.items[i]);
            return table;
        }
        case json::Value::Kind::object: {
            sol::table table = sol::state_view(state).create_table();
            // 常规字符串下标经 lua_setfield，会截断含 NUL 的合法 JSON 键。
            for (const auto& [key, child] : value.members)
                table.raw_set(key, json_value_to_lua(state, child));
            return table;
        }
        default: return sol::nil;
    }
}

namespace {

size_t raw_length(const sol::table& table) {
    table.push();
    const auto length = lua_rawlen(table.lua_state(), -1);
    lua_pop(table.lua_state(), 1);
    return length;
}

// #t 可能调用 __len，且即使是原始长度也不能证明索引连续。
bool is_sequence(const sol::table& table, size_t length) {
    if (!length) return false;
    size_t count = 0;
    for (const auto& entry : table) {
        if (!is_lua_integer(entry.first)) return false;
        const auto key = entry.first.as<lua_Integer>();
        if (key < 1 || static_cast<uint64_t>(key) > length) return false;
        ++count;
    }
    return count == length;
}

class Writer {
    std::string out_;
    const size_t limit_;
    // 只比较祖先，兄弟分支共享同一张表时仍各自输出。按剩余深度倒序存放。
    std::array<const void*, 8> path_{};

    bool append(std::string_view text) {
        if (text.size() > limit_ - out_.size()) return false;
        out_.append(text);
        return true;
    }

    bool quote(const sol::object& value) {
        const auto text = value.as<std::string_view>();
        return text.size() <= limit_ - out_.size() && append(json::quote(text));
    }

    bool table(const sol::table& t, size_t depth) {
        const auto id = t.pointer();
        const size_t n = raw_length(t);
        bool stop = !depth;
        for (size_t i = depth; i < path_.size() && !stop; ++i) stop = path_[i] == id;
        if (stop) return append("{\"__table\":") && append(std::to_string(n)) && append("}");
        path_[depth - 1] = id;
        if (is_sequence(t, n)) {
            if (!append("[") || n > limit_ - out_.size()) return false;
            for (size_t i = 1; i <= n; ++i) {
                if (i > 1 && !append(",")) return false;
                if (!write(t.raw_get<sol::object>(i), depth - 1)) return false;
            }
            return append("]");
        }
        if (!append("{")) return false;
        bool first = true;
        for (const auto& entry : t) {
            const bool string_key = entry.first.get_type() == sol::type::string;
            if (!string_key && !is_lua_integer(entry.first)) continue;
            if (!first && !append(",")) return false;
            first = false;
            if (string_key) {
                if (!quote(entry.first)) return false;
            } else if (!append("\"") || !append(std::to_string(entry.first.as<lua_Integer>())) ||
                       !append("\"")) return false;
            if (!append(":") || !write(entry.second, depth - 1)) return false;
        }
        return append("}");
    }

    bool write(const sol::object& value, size_t depth) {
        switch (value.get_type()) {
            case sol::type::number:
                if (is_lua_integer(value)) return append(std::to_string(value.as<lua_Integer>()));
                // 与存档共用浮点序列化，避免窄化溢出。非有限数编码为 JSON null。
                return append(json::Value::of_number(value.as<double>()).dump());
            case sol::type::string: return quote(value);
            case sol::type::boolean: return append(value.as<bool>() ? "true" : "false");
            case sol::type::table: return table(value.as<sol::table>(), depth);
            case sol::type::function: return append("{\"__type\":\"function\"}");
            case sol::type::userdata: return append("{\"__type\":\"userdata\"}");
            case sol::type::thread: return append("{\"__type\":\"thread\"}");
            default: return append("null");
        }
    }

public:
    explicit Writer(size_t limit) : limit_(limit) {}

    std::string encode(const sol::object& value, int depth) {
        if (depth < 0 || static_cast<size_t>(depth) > path_.size() || !write(value, depth)) return {};
        return std::move(out_);
    }
};

} // namespace

std::string lua_value_to_json(const sol::object& value, int max_depth) {
    auto result = Writer(256 * 1024).encode(value, max_depth);
    if (result.empty()) return "{\"__truncated\":true}";
    return result;
}

std::string lua_message_json(const sol::object& value, size_t max_bytes) {
    return Writer(max_bytes).encode(value, 8);
}

} // namespace phos
