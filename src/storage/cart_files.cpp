#include "storage/cart_files.hpp"

#include "core/defaults.hpp"
#include "core/log.hpp"
#include "core/mods.hpp"

#include <miniz.h>

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <mutex>

namespace phos {

namespace {

/// 包根目录名（目录卡带）/ 文件名去扩展名（.phos）——即 mods 目录所用的卡带 id
std::string cart_id_of(const std::string& cart_path) {
    namespace fs = std::filesystem;
    fs::path p(cart_path);
    if (fs::is_directory(p)) return p.filename().string();
    return p.stem().string();
}

std::optional<std::size_t> disk_size(const std::filesystem::path& path) {
    std::error_code ec;
    if (!std::filesystem::is_regular_file(path, ec)) return std::nullopt;
    const auto bytes = std::filesystem::file_size(path, ec);
    if (ec || bytes > SIZE_MAX) return std::nullopt;
    return static_cast<std::size_t>(bytes);
}

std::optional<std::string> read_disk_file(const std::filesystem::path& path) {
    std::error_code ec;
    if (!std::filesystem::is_regular_file(path, ec)) return std::nullopt;
    // 用同一个打开的文件测长和读取，避免原子替换时拿旧长度截断新脚本。
    std::ifstream in(path, std::ios::binary | std::ios::ate);
    const std::streamoff bytes = in.tellg();
    if (bytes < 0) return std::nullopt;
    if (static_cast<std::uintmax_t>(bytes) > kMaxAssetBytes) {
        log::warn("asset too large, refusing to read: " + path.string());
        return std::nullopt;
    }
    std::string data(static_cast<size_t>(bytes), '\0');
    in.seekg(0);
    if (!in.read(data.data(), static_cast<std::streamsize>(bytes)) ||
        in.peek() != std::char_traits<char>::eof() || in.bad()) return std::nullopt;
    return data;
}

} // namespace

struct CartFiles::Archive {
    mz_zip_archive zip{};
    std::mutex mutex;
    ~Archive() { if (zip.m_pState) mz_zip_reader_end(&zip); }

    int locate(const std::string& name, mz_zip_archive_file_stat& stat) {
        const int idx = mz_zip_reader_locate_file(&zip, name.c_str(), nullptr, 0);
        if (idx < 0 || !mz_zip_reader_file_stat(&zip, idx, &stat)) return -1;
        return idx;
    }
};

bool CartFiles::path_safe(const std::string& p) {
    // 拒绝越界与绝对路径
    return !p.empty() && p[0] != '/' && p[0] != '\\' &&
           p.find('\0') == std::string::npos && p.find("..") == std::string::npos &&
           p.find(':') == std::string::npos;
}

CartFiles CartFiles::open(const std::string& cart_path) {
    CartFiles cf;
    namespace fs = std::filesystem;
    std::error_code ec;
    if (!fs::is_directory(cart_path, ec)) {
        if (!fs::is_regular_file(cart_path, ec)) return cf;
        auto archive = std::make_shared<Archive>();
        if (!mz_zip_reader_init_file(&archive->zip, cart_path.c_str(), 0)) return cf;
        cf.archive_ = std::move(archive);
    }
    cf.cart_path_ = cart_path;

    // 卡带 id：覆盖层按键 `<卡带id>/<路径>` 查找（mod.lua 的 overrides 注册，见 core/mods.hpp）
    cf.cart_id_ = cart_id_of(cart_path);

    cf.valid_ = true;
    return cf;
}

std::optional<std::string> CartFiles::read(const std::string& inner_path) const {
    if (!valid_ || !path_safe(inner_path)) return std::nullopt;

    // 覆盖层优先：任意 mod 可替换包内文件（manifest 除外——身份必须稳定）
    if (inner_path != "manifest.lua") {
        const std::string over = mod_override(cart_id_, inner_path);
        if (!over.empty()) {
            if (auto overridden = read_disk_file(over)) return overridden;
        }
    }
    return read_packed(inner_path);
}

std::optional<std::string> CartFiles::read_packed(const std::string& inner_path) const {
    namespace fs = std::filesystem;

    if (!archive_) return read_disk_file(fs::path(cart_path_) / inner_path);

    std::lock_guard<std::mutex> lock(archive_->mutex);
    mz_zip_archive_file_stat stat{};
    const int idx = archive_->locate(inner_path, stat);
    if (idx < 0) return std::nullopt;
    if (stat.m_uncomp_size > kMaxAssetBytes) {
        log::warn("asset too large, refusing to read: " + inner_path);
        return std::nullopt;
    }
    std::string out(static_cast<size_t>(stat.m_uncomp_size), '\0');
    if (!mz_zip_reader_extract_to_mem(&archive_->zip, idx, out.data(), out.size(), 0))
        return std::nullopt;
    return out;
}

bool CartFiles::exists(const std::string& inner_path) const {
    return size(inner_path).has_value();
}

std::optional<std::size_t> CartFiles::size(const std::string& inner_path) const {
    namespace fs = std::filesystem;
    if (!valid_ || !path_safe(inner_path)) return std::nullopt;

    // 覆盖层优先（与 read 同一套查找）
    if (inner_path != "manifest.lua") {
        const std::string over = mod_override(cart_id_, inner_path);
        if (!over.empty()) {
            if (auto bytes = disk_size(over)) return bytes;
        }
    }
    if (!archive_) return disk_size(fs::path(cart_path_) / inner_path);
    std::lock_guard<std::mutex> lock(archive_->mutex);
    mz_zip_archive_file_stat stat{};
    if (archive_->locate(inner_path, stat) < 0 || stat.m_uncomp_size > SIZE_MAX) return std::nullopt;
    return static_cast<std::size_t>(stat.m_uncomp_size);
}

std::vector<std::string> CartFiles::entries(const std::string& prefix) const {
    namespace fs = std::filesystem;
    std::vector<std::string> out;
    if (!valid_) return out;

    if (!archive_) {
        std::error_code ec;
        for (fs::recursive_directory_iterator it(cart_path_, ec), end; it != end && !ec;
             it.increment(ec)) {
            if (!it->is_regular_file(ec)) continue;
            out.push_back(fs::relative(it->path(), cart_path_, ec).generic_string());
        }
    } else {
        std::lock_guard<std::mutex> lock(archive_->mutex);
        auto* zip = &archive_->zip;
        const mz_uint count = mz_zip_reader_get_num_files(zip);
        for (mz_uint i = 0; i < count; ++i) {
            const auto len = mz_zip_reader_get_filename(zip, i, nullptr, 0);
            if (len <= 1) continue;
            std::string name(len, '\0');
            if (mz_zip_reader_get_filename(zip, i, name.data(), len) != len) continue;
            name.pop_back();
            if (name.back() != '/') out.emplace_back(std::move(name));
        }
    }

    if (!prefix.empty())
        out.erase(std::remove_if(out.begin(), out.end(),
                                 [&prefix](const std::string& path) {
                                     return path.compare(0, prefix.size(), prefix) != 0;
                                 }),
                  out.end());

    std::sort(out.begin(), out.end());
    out.erase(std::unique(out.begin(), out.end()), out.end());
    return out;
}

} // namespace phos
