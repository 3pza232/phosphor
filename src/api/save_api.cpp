#include "api/save_api.hpp"

#include "api/host_api.hpp"
#include "api/inspect.hpp"
#include "storage/save_store.hpp"

#include <sol/sol.hpp>

#include <array>
#include <cmath>
#include <limits>
#include <cstdio>
#include <cstdlib>
#include <set>
#include <tuple>
#include <utility>

namespace phos {
namespace {

/// Lua 表的键 → 字符串：文本原样、数字/布尔转文本；表/函数/userdata 键拒绝
bool save_key_from_lua(const sol::object& key, std::string& out) {
    if (key.get_type() == sol::type::string) {
        out = key.as<std::string>();
        return true;
    }
    if (is_lua_integer(key)) {
        out = std::to_string(key.as<lua_Integer>());
        return true;
    }
    if (key.is<double>()) {
        const double number = key.as<double>();
        if (!std::isfinite(number)) return false;
        char buffer[32];
        // 保留已有的短键。只有无法还原原值时才增加精度，避免相邻键被舍入到同一个名字。
        for (int digits = 6; digits <= std::numeric_limits<double>::max_digits10; ++digits) {
            std::snprintf(buffer, sizeof(buffer), "%.*g", digits, number);
            if (std::strtod(buffer, nullptr) == number) break;
        }
        out = buffer;
        return true;
    }
    if (key.is<bool>()) {
        out = key.as<bool>() ? "true" : "false";
        return true;
    }
    return false;
}

// 两种操作共享同一套 Lua 映射。写入边转换边扣预算，测量只累计字节数，
// 以表身份和剩余深度缓存子树大小，不展开共享引用，也不改变最终的 JSON 语义。
class SaveConversion {
    using Value = SaveStore::Value;
    using Size = lua_Integer;
    static constexpr int max_depth = SaveStore::kMaxTableDepth;
    std::array<const void*, max_depth> path_{};
    std::map<std::pair<const void*, int>, Size> sizes_;
    Size remaining_;

    bool spend(Size n) {
        if (n < 0 || n > remaining_) return false;
        remaining_ -= n;
        return true;
    }

    bool visit(const sol::object& value, Value* out, int depth) {
        switch (value.get_type()) {
            case sol::type::boolean: {
                const bool b = value.as<bool>();
                if (out) *out = Value::of_boolean(b);
                return spend(b ? 4 : 5);
            }
            case sol::type::number: {
                const bool integer = is_lua_integer(value);
                auto number = integer ? Value::of_integer(value.as<lua_Integer>())
                                      : Value::of_number(value.as<double>());
                if (!std::isfinite(number.number)) return false;
                if (out) {
                    *out = std::move(number);
                    return spend(1);  // 写入只需保守下界，精确长度由 SaveStore 校验。
                }
                return spend(static_cast<Size>(number.dump().size()));
            }
            case sol::type::string: {
                auto text = value.as<std::string_view>();
                if (text.size() > static_cast<uint64_t>(remaining_)) return false;
                const auto bytes = json::escaped_size(text);
                if (!bytes || !spend(depth ? *bytes + 2 : text.size())) return false;
                if (out) *out = Value::of_text(std::string(text));
                return true;
            }
            case sol::type::table: return table(value.as<sol::table>(), out, depth);
            default: return false;
        }
    }

    bool table(const sol::table& t, Value* out, int depth) {
        if (depth >= max_depth) return false;
        const void* id = t.pointer();
        for (int i = 0; i < depth; ++i) if (path_[i] == id) return false;
        path_[depth] = id;
        const auto key = std::make_pair(id, depth);
        if (!out) {
            auto it = sizes_.find(key);
            if (it != sizes_.end()) return spend(it->second);
        }
        const Size before = remaining_;
        if (!spend(2)) return false;  // [] 或 {}
        Size count = 0, largest = 0;
        for (const auto& item : t) {
            if (!is_lua_integer(item.first)) {
                count = 0;
                break;
            }
            const Size index = item.first.as<Size>();
            if (index <= 0) {
                count = 0;
                break;
            }
            // 即使每个元素都只有一字节，也不能无界扫描或预分配数组。
            if (++count > remaining_) return false;
            if (index > largest) largest = index;
        }
        if (count && largest == count) {
            if (!spend(count - 1) || count > remaining_) return false;
            if (out) {
                *out = Value::of_array();
                out->items.resize(static_cast<size_t>(count));
            }
            for (Size i = 0; i < count; ++i) {
                Value* child = out ? &out->items[static_cast<size_t>(i)] : nullptr;
                if (!visit(t.raw_get<sol::object>(i + 1), child, depth + 1)) return false;
            }
        } else {
            if (out) *out = Value::of_object();
            std::set<std::string> keys;
        lua_Integer last = 0;
            bool first = true;
            for (const auto& item : t) {
                if (!first && !spend(1)) return false;
                first = false;
                std::string name;
                if (item.first.get_type() == sol::type::string &&
                    item.first.as<std::string_view>().size() > static_cast<uint64_t>(remaining_))
                    return false;
                if (!save_key_from_lua(item.first, name)) return false;
                const auto bytes = json::escaped_size(name);
                if (!bytes || !spend(*bytes + 3)) return false;  // 引号和冒号
                Value* child = nullptr;
                if (out) {
                    auto [it, inserted] = out->members.try_emplace(std::move(name));
                    if (!inserted) return false;
                    child = &it->second;
                } else if (!keys.insert(std::move(name)).second) return false;
                if (!visit(item.second, child, depth + 1)) return false;
            }
        }
        if (!out) sizes_.emplace(key, before - remaining_);
        return true;
    }

public:
    bool convert(const sol::object& input, Value& out) {
        remaining_ = SaveStore::kMaxValueLength;
        return visit(input, &out, 0);
    }

    Size measure(const sol::object& input) {
        constexpr Size limit = std::numeric_limits<Size>::max();
        remaining_ = limit;
        return visit(input, nullptr, 0) ? limit - remaining_ : -1;
    }
};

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
        return std::make_tuple(SaveConversion{}.measure(value), SaveStore::kMaxValueLength);
    };
    save["available"] = [&host]() { return host.save != nullptr; };
    // 值可以是文本/数字/布尔，也可以是表：连续 1..n 整数键 = 数组，其余 = 对象
    // （键转字符串），嵌套深度 ≤ 8。函数/userdata/环等存不下的值返回 false——
    // 卡带据此降级，而不是以为"已经存下了"
    save["write"] = [&host](const std::string& key, const sol::object& value) -> bool {
        if (!host.save) return false;
        json::Value stored;
        if (!SaveConversion{}.convert(value, stored)) return false;
        return host.save->set(key, stored);  // 落盘失败也要如实回报，卡带才好降级
    };
    // read 返回同构值：标量原类型，表按写入时的结构还原（数组 1..n、对象字符串键）
    save["read"] = [&host, &lua](const std::string& key) -> sol::object {
        if (!host.save) return sol::nil;
        auto value = host.save->get_value(key);
        if (!value) return sol::nil;
        return json_value_to_lua(lua.lua_state(), *value);
    };
    // 存档槽：0 = 默认档，1..9 = 独立槽位（同一卡带的多份进度/多存档）
    save["slot"] = [&host](int slot) -> bool {
        return host.save && host.save->select_slot(slot);
    };
    save["slot_index"] = [&host]() -> int {
        return host.save ? host.save->slot() : 0;
    };
    save["erase"] = [&host](const std::string& key) -> bool {
        return host.save && host.save->erase(key);
    };
    save["erase_many"] = [&host](const sol::object& input) {
        if (!host.save || !input.is<sol::table>()) return false;
        std::set<std::string> keys;
        lua_Integer last = 0;
        for (const auto& item : input.as<sol::table>()) {
            if (!is_lua_integer(item.first) || item.second.get_type() != sol::type::string ||
                keys.size() >= SaveStore::kMaxEntries) return false;
            const auto index = item.first.as<lua_Integer>();
            const auto name = item.second.as<std::string_view>();
            if (index < 1 || name.empty() || name.size() > SaveStore::kMaxKeyLength ||
                !keys.emplace(name).second) return false;
            if (index > last) last = index;
        }
        return last == static_cast<lua_Integer>(keys.size()) && host.save->erase_many(keys);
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
        for (const auto& entry : input.as<sol::table>()) {
            if (entry.first.get_type() != sol::type::string ||
                changes.size() >= SaveStore::kMaxEntries) return false;
            const auto name = entry.first.as<std::string_view>();
            if (name.empty() || name.size() > SaveStore::kMaxKeyLength) return false;
            auto& value = changes[std::string(name)];
            if (!SaveConversion{}.convert(entry.second, value)) return false;
        }
        return host.save->set_many(changes);
    };
}

} // namespace phos
