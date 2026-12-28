#include "api/save_api.hpp"

#include "api/host_api.hpp"
#include "cart/cartridge.hpp"

#include <sol/sol.hpp>

#include <cmath>
#include <cstdio>
#include <set>
#include <tuple>
#include <utility>

namespace phos {
namespace {

/// 存档表值的嵌套上限：卡带写的表最多 8 层（与文档一致），再深写入失败
constexpr int kMaxSaveDepth = 8;

/// Lua 表的键 → 字符串：文本原样、数字/布尔转文本；表/函数/userdata 键拒绝
bool save_key_from_lua(const sol::object& key, std::string& out) {
    if (key.is<std::string>()) {
        out = key.as<std::string>();
        return true;
    }
    if (key.is<long long>()) {
        out = std::to_string(key.as<long long>());
        return true;
    }
    if (key.is<double>()) {
        const double number = key.as<double>();
        if (!std::isfinite(number)) return false;
        char buffer[32];
        std::snprintf(buffer, sizeof(buffer), "%g", number);
        out = buffer;
        return true;
    }
    if (key.is<bool>()) {
        out = key.as<bool>() ? "true" : "false";
        return true;
    }
    return false;
}

/// Lua 值 → 存档值：连续 1..n 整数键的表是数组，其余表是对象。
/// 函数/userdata/thread、环引用、超过深度的表一律拒绝——写入失败好过存下半份。
/// 遇到第一个非法值就返回 false，调用方据此向卡带回报失败。
bool save_value_from_lua(const sol::object& value, json::Value& out, int depth,
                         std::set<const void*>& path) {
    switch (value.get_type()) {
        case sol::type::boolean: out = json::Value::of_boolean(value.as<bool>()); return true;
        case sol::type::number: {
            // 先看 Lua 实际表示，避免 INT64_MAX 在 double 中先舍入成 2^63。
            auto* state = value.lua_state();
            value.push();
            const bool integer = lua_isinteger(state, -1);
            lua_pop(state, 1);
            if (integer) {
                out = json::Value::of_integer(value.as<lua_Integer>());
                return true;
            }
            const double number = value.as<double>();
            if (!std::isfinite(number)) return false;  // NaN/inf 写进 JSON 会得到非法文档
            out = json::Value::of_number(number);
            return true;
        }
        case sol::type::string: out = json::Value::of_text(value.as<std::string>()); return true;
        case sol::type::table: break;
        default: return false;
    }
    if (depth <= 0) return false;  // 超深：存档只收 8 层以内的表

    const sol::table table = value.as<sol::table>();
    const void* identity = table.pointer();
    if (identity && !path.insert(identity).second) return false;  // 环引用
    struct PopPath {
        std::set<const void*>& path;
        const void* identity;
        ~PopPath() {
            if (identity) path.erase(identity);
        }
    } pop{path, identity};

    // 连续 1..n 整数键 = 数组（空表按对象处理：{} 与 [] 对读的人来说一样）
    size_t count = 0;
    long long max_key = 0;
    bool sequence = true;
    for (const auto& entry : table) {
        if (!entry.first.is<long long>()) {
            sequence = false;
            break;
        }
        const long long key = entry.first.as<long long>();
        if (key < 1) {
            sequence = false;
            break;
        }
        ++count;
        if (key > max_key) max_key = key;
    }
    if (sequence && count > 0 && static_cast<size_t>(max_key) == count) {
        out = json::Value::of_array();
        out.items.reserve(count);
        for (long long i = 1; i <= max_key; ++i) {
            json::Value item;
            if (!save_value_from_lua(table[i], item, depth - 1, path)) return false;
            out.items.push_back(std::move(item));
        }
        return true;
    }

    out = json::Value::of_object();
    for (const auto& entry : table) {
        std::string key;
        if (!save_key_from_lua(entry.first, key)) return false;
        json::Value item;
        if (!save_value_from_lua(entry.second, item, depth - 1, path)) return false;
        // 键转字符串后撞车（如 [1] 与 ["1"]）会静默丢一个：拒绝比丢数据诚实
        if (!out.members.emplace(std::move(key), std::move(item)).second) return false;
    }
    return true;
}

/// 存档值 → Lua 值：read 返回与写入时同构的表（数组 1..n、对象字符串键）
sol::object save_value_to_lua(lua_State* state, const json::Value& value) {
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
                table[static_cast<int>(i) + 1] = save_value_to_lua(state, value.items[i]);
            return table;
        }
        case json::Value::Kind::object: {
            sol::table table = sol::state_view(state).create_table();
            for (const auto& [key, child] : value.members)
                table[key] = save_value_to_lua(state, child);
            return table;
        }
        default: return sol::nil;
    }
}

} // namespace

void register_save_api(sol::state& lua, HostContext& host) {
    sol::table phos = lua["phos"];
    // --- phos.save（需 manifest 声明 save = true） ---
    sol::table save = phos.create_named("save");
    save["status"] = [&host, &lua]() {
        const auto* store = host.save;
        return lua.create_table_with("available", store != nullptr, "writable", store && store->writable(),
                                     "entries", store ? store->size() : 0, "limit", SaveStore::kMaxEntries,
                                     "value_limit", SaveStore::kMaxValueLength);
    };
    save["measure"] = [](const sol::object& value) {
        json::Value stored;
        std::set<const void*> path;
        const bool ok = save_value_from_lua(value, stored, kMaxSaveDepth, path);
        const auto bytes = ok ? static_cast<lua_Integer>(save_text(stored).size()) : -1;
        return std::make_tuple(bytes, SaveStore::kMaxValueLength);
    };
    save["available"] = [&host]() { return host.save != nullptr; };
    // 值可以是文本/数字/布尔，也可以是表：连续 1..n 整数键 = 数组，其余 = 对象
    // （键转字符串），嵌套深度 ≤ 8。函数/userdata/环等存不下的值返回 false——
    // 卡带据此降级，而不是以为"已经存下了"
    save["write"] = [&host](const std::string& key, const sol::object& value) -> bool {
        if (!host.save) return false;
        json::Value stored;
        std::set<const void*> path;
        if (!save_value_from_lua(value, stored, kMaxSaveDepth, path)) return false;
        return host.save->set(key, stored);  // 落盘失败也要如实回报，卡带才好降级
    };
    // read 返回同构值：标量原类型，表按写入时的结构还原（数组 1..n、对象字符串键）
    save["read"] = [&host, &lua](const std::string& key) -> sol::object {
        if (!host.save) return sol::nil;
        auto value = host.save->get_value(key);
        if (!value) return sol::nil;
        return save_value_to_lua(lua.lua_state(), *value);
    };
    // 存档槽：0 = 默认档，1..9 = 独立槽位（同一卡带的多份进度/多存档）
    save["slot"] = [&host](int slot) -> bool {
        return host.cart && host.cart->open_save_slot(slot);
    };
    save["slot_index"] = [&host]() -> int {
        return host.cart ? host.cart->save_slot() : 0;
    };
    save["erase"] = [&host](const std::string& key) -> bool {
        return host.save && host.save->erase(key);
    };
    save["export"] = [&host]() -> std::string {
        return host.save ? host.save->export_code() : std::string();
    };
    save["import"] = [&host](const std::string& code) -> bool {
        return host.save && host.save->import_code(code);
    };
    save["write_many"] = [&host](const sol::object& input) {
        if (!host.save || !input.is<sol::table>()) return false;
        std::map<std::string, SaveStore::Value> changes;
        std::set<const void*> path;
        for (const auto& entry : input.as<sol::table>()) {
            if (entry.first.get_type() != sol::type::string ||
                changes.size() >= SaveStore::kMaxEntries) return false;
            auto& value = changes[entry.first.as<std::string>()];
            if (!save_value_from_lua(entry.second, value, kMaxSaveDepth, path)) return false;
        }
        return host.save->set_many(changes);
    };
}

} // namespace phos
