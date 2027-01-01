#include "app/save_catalog.hpp"

#include "storage/save_store.hpp"
#include "core/cart_info.hpp"
#include "core/log.hpp"

#include <algorithm>
#include <chrono>
#include <ctime>
#include <filesystem>
#include <utility>

namespace phos {
namespace {

/// 存档文件的修改时间 → 界面展示串（本地时区；文件时钟与系统时钟在 C++17 只能近似换算）
std::string format_file_time(std::filesystem::file_time_type time) {
    using namespace std::chrono;
    const auto delta = time - std::filesystem::file_time_type::clock::now();
    const auto system_time =
        system_clock::now() + duration_cast<system_clock::duration>(delta);
    const std::time_t seconds = system_clock::to_time_t(system_time);
    std::tm local{};
#ifdef _WIN32
    localtime_s(&local, &seconds);
#else
    localtime_r(&seconds, &local);
#endif
    char stamp[24];
    std::strftime(stamp, sizeof(stamp), "%Y-%m-%d %H:%M", &local);
    return stamp;
}

} // namespace

SaveCatalog::SaveCatalog(std::string directory) : directory_(std::move(directory)) {}

std::vector<save::Entry> SaveCatalog::scan() const {
    std::vector<save::Entry> entries;
    std::error_code ec;
    if (!std::filesystem::is_directory(directory_, ec)) return entries;

    std::filesystem::directory_iterator it(directory_, ec), end;
    for (; !ec && it != end; it.increment(ec)) {
        const auto& item = *it;
        if (!item.is_regular_file(ec)) continue;
        const std::string name = item.path().filename().string();
        // 命名规则：<id>.sav（槽 0）与 <id>.s{1..9}.sav；其余文件不认识，跳过
        if (name.size() <= 4 || name.compare(name.size() - 4, 4, ".sav") != 0) continue;
        std::string stem = name.substr(0, name.size() - 4);

        save::Entry entry;
        entry.slot = 0;
        if (stem.size() >= 3 && stem[stem.size() - 3] == '.' && stem[stem.size() - 2] == 's' &&
            stem.back() >= '1' && stem.back() <= '9') {
            entry.slot = stem.back() - '0';
            stem.resize(stem.size() - 3);
        }
        if (!is_valid_cart_id(stem)) continue;

        entry.cart_id = stem;
        entry.path = item.path().string();
        entry.bytes = std::filesystem::file_size(item.path(), ec);
        if (ec) {
            ec.clear();
            entry.bytes = 0;
        }
        entry.modified = format_file_time(item.last_write_time(ec));
        entries.push_back(std::move(entry));
    }

    std::sort(entries.begin(), entries.end(), [](const save::Entry& a, const save::Entry& b) {
        if (a.cart_id != b.cart_id) return a.cart_id < b.cart_id;
        return a.slot < b.slot;
    });
    return entries;
}

bool SaveCatalog::remove(const save::Entry& entry) const {
    std::error_code ec;
    const std::filesystem::path path(entry.path);
    if (!is_valid_cart_id(entry.cart_id) || entry.slot < 0 || entry.slot > SaveStore::kMaxSlot)
        return false;
    const auto suffix = entry.slot ? ".s" + std::to_string(entry.slot) : "";
    if (path != std::filesystem::path(directory_) / (entry.cart_id + suffix + ".sav")) return false;
    if (!std::filesystem::remove(path, ec) && !ec) return false;
    if (ec) {
        log::warn("save delete failed: " + entry.path + " | " + ec.message());
        return false;
    }
    log::info("save deleted: " + entry.path);
    return true;
}

bool SaveCatalog::export_code(const save::Entry& entry, std::string& cart_name, std::string& code) const {
    if (!is_valid_cart_id(entry.cart_id) || entry.slot < 0 || entry.slot > SaveStore::kMaxSlot)
        return false;
    SaveStore store;
    if (!store.open(directory_, entry.cart_id, entry.slot)) return false;
    cart_name = entry.cart_id;
    code = store.export_code();
    return true;
}

} // namespace phos
