#include "api/score_api.hpp"

#include "api/host_api.hpp"
#include "cart/save_store.hpp"
#include "cart/cartridge.hpp"
#include "core/log.hpp"

#include <sol/sol.hpp>

#include <algorithm>
#include <charconv>
#include <optional>
#include <string>
#include <vector>

namespace phos {

namespace {

constexpr int kDefaultMax = 5;
constexpr int kMaxScores = 20;

/// 一个排行榜实例：固定容量、降序、写进当前卡带存档的指定键。
/// 存档不可用（manifest 没声明 save）时只在内存里工作——卡带不该为此写分支。
struct ScoreTable {
    HostContext* host = nullptr;
    int capacity = kDefaultMax;
    std::string key = "scores";
    std::vector<int> values;

    int slot = -1;
    std::optional<std::string> loaded;

    bool available() const { return host && host->save && host->save->writable(); }

    // 同一 SaveStore 对象会被切槽、磁带码导入和其他榜单复用。
    // 只在槽位或持久值变化时重读，保留只读模式下本局的成绩。
    void load() {
        if (!host || !host->save) return;
        const int current = host->cart ? host->cart->save_slot() : 0;
        auto raw = host->save->get(key);
        if (current == slot && loaded == raw) return;
        slot = current;
        loaded = std::move(raw);
        values.clear();
        if (!loaded) return;
        std::string_view rest(*loaded);
        while (!rest.empty()) {
            const auto comma = rest.find(',');
            const auto piece = rest.substr(0, comma);
            int score = 0;
            const auto end = piece.data() + piece.size();
            const auto result = std::from_chars(piece.data(), end, score);
            if (result.ec == std::errc{} && result.ptr == end && score >= 0)
                values.push_back(score);
            if (comma == std::string_view::npos) break;
            rest.remove_prefix(comma + 1);
        }
        std::sort(values.begin(), values.end(), std::greater<int>());
        if (static_cast<int>(values.size()) > capacity) values.resize(capacity);
    }

    void save() {
        if (!available()) return;
        std::string out;
        for (size_t i = 0; i < values.size(); ++i) {
            if (i > 0) out += ',';
            out += std::to_string(values[static_cast<size_t>(i)]);
        }
        if (host->save->set(key, out)) loaded = std::move(out);
        else log::warn("phos.score: cannot persist '" + key + "'");
    }

    /// 插入并返回名次（1 基）；没进榜返回 0
    int add(int value) {
        if (value < 0 || capacity <= 0) return 0;
        load();
        const auto it = std::upper_bound(values.begin(), values.end(), value, std::greater<int>());
        const int rank = static_cast<int>(it - values.begin()) + 1;
        if (rank > capacity) return 0;
        values.insert(it, value);
        if (static_cast<int>(values.size()) > capacity) values.pop_back();
        save();
        return rank;
    }

    int best() { load(); return values.empty() ? 0 : values.front(); }
};

std::string clean_key(const std::string& wanted) {
    if (wanted.empty() || wanted.size() > SaveStore::kMaxKeyLength) return "scores";
    if (wanted.find('=') != std::string::npos || wanted.find('\n') != std::string::npos)
        return "scores";
    return wanted;
}

} // namespace

void register_score_api(sol::state& lua, HostContext& host) {
    sol::table phos = lua["phos"];
    sol::table score = phos.create_named("score");

    lua.new_usertype<ScoreTable>(
        "phos.Score", sol::no_constructor,
        "available", [](const ScoreTable& t) { return t.available(); },
        "capacity", [](const ScoreTable& t) { return t.capacity; },
        "best", [](ScoreTable& t) { return t.best(); },
        "list",
        [](ScoreTable& t, sol::this_state ts) {
            t.load();
            sol::state_view view(ts);
            sol::table out = view.create_table();
            for (size_t i = 0; i < t.values.size(); ++i)
                out[static_cast<int>(i) + 1] = t.values[i];
            return out;
        },
        "add", [](ScoreTable& t, int value) { return t.add(value); },
        "clear",
        [](ScoreTable& t) {
            t.load();
            t.values.clear();
            t.save();
        },
        "key", [](const ScoreTable& t) { return t.key; });

    /// phos.score.new{ max = 5, key = "scores" }：构造时自动从存档装载
    score["new"] = [&host](sol::optional<sol::table> opts) {
        ScoreTable table;
        table.host = &host;
        if (opts) {
            sol::object max = (*opts)["max"];
            if (max.is<int>()) table.capacity = max.as<int>();
            if (max.is<double>()) table.capacity = static_cast<int>(max.as<double>());
            sol::object key = (*opts)["key"];
            if (key.is<std::string>()) table.key = clean_key(key.as<std::string>());
        }
        table.capacity = std::clamp(table.capacity, 1, kMaxScores);
        table.load();
        return table;
    };

    /// 便捷：取当前卡带某个榜的前 N 名（等价 new{...}:list()），不写盘
    score["top"] = [&host, &lua](sol::optional<int> count, sol::optional<std::string> key) {
        ScoreTable table;
        table.host = &host;
        table.capacity = std::clamp(count.value_or(kDefaultMax), 1, kMaxScores);
        table.key = clean_key(key.value_or("scores"));
        table.load();
        sol::table out = lua.create_table();
        for (size_t i = 0; i < table.values.size(); ++i)
            out[static_cast<int>(i) + 1] = table.values[i];
        return out;
    };
}

} // namespace phos
