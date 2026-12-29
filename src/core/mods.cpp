#include "core/mods.hpp"

#include <algorithm>
#include <mutex>

namespace phos {

namespace {

/// 覆盖表与两个 mod 列表：由上层（App）在启动期一次性喂入，之后只读。
/// 覆盖表是纯数据（键→落盘路径），本层不扫描目录、不碰 Lua
struct Registry {
    std::mutex override_mutex; // 后台读图与主线程重载 Mod 可能重叠
    std::vector<std::string> disabled;  // 默认开但被关掉的 mod id
    std::vector<std::string> enabled;   // 默认关但被打开的 mod id
    std::map<std::string, std::string> overrides;  // "<目标id>/<路径>" → 落盘路径
};

Registry& registry() {
    static Registry r;
    return r;
}

bool contains(const std::vector<std::string>& ids, const std::string& id) {
    return std::find(ids.begin(), ids.end(), id) != ids.end();
}

} // namespace

std::string mod_override(const std::string& target_id, const std::string& rel_path) {
    if (target_id.empty() || rel_path.empty()) return {};
    std::lock_guard<std::mutex> lock(registry().override_mutex);
    const std::map<std::string, std::string>& overrides = registry().overrides;
    if (overrides.empty()) return {};
    const auto it = overrides.find(target_id + "/" + rel_path);
    return it == overrides.end() ? std::string() : it->second;
}

void set_overrides(std::map<std::string, std::string> table) {
    std::lock_guard<std::mutex> lock(registry().override_mutex);
    registry().overrides = std::move(table);
}

void set_disabled(const std::vector<std::string>& ids) {
    registry().disabled = ids;
}

void set_enabled(const std::vector<std::string>& ids) {
    registry().enabled = ids;
}

bool mod_enabled(const std::string& id, bool default_off) {
    const Registry& r = registry();
    return default_off ? contains(r.enabled, id) : !contains(r.disabled, id);
}

} // namespace phos
