#include "storage/save_store.hpp"

#include "core/json_lite.hpp"
#include "core/log.hpp"

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#elif !defined(__EMSCRIPTEN__)
#include <fcntl.h>
#include <sys/file.h>
#include <unistd.h>
#endif

#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string_view>

namespace phos {

namespace {

/// 容器格式：第一行是带版本/卡带 id/校验和的头部，正文是一行 JSON 对象。
/// 旧格式（`key=value` 每行一条、无头部）继续可读，并在首次打开时自动升级；
/// 升级前留一份 `.v1` 备份——玩家的旧存档不该因为升级而变得不可回退。
constexpr std::string_view kMagic = "PHOSPHOR-SAVE";
constexpr int kFormatVersion = 2;

bool key_within_limits(const std::string& key) {
    return !key.empty() && key.size() <= SaveStore::kMaxKeyLength &&
           key.find('=') == std::string::npos && key.find('\n') == std::string::npos &&
           json::escaped_size(key).has_value();
}

/// 值树合法性：数字必须有限（NaN/inf 不是合法 JSON）、不允许 null
/// （null 与"键不存在"在 Lua 里无法区分，存下来只会读回一个缺项）
bool value_tree_valid(const SaveStore::Value& value, int depth = 0) {
    if (!value.duplicate_keys.empty()) return false;
    switch (value.kind) {
        case SaveStore::Value::Kind::null: return false;
        case SaveStore::Value::Kind::number: return std::isfinite(value.number);
        case SaveStore::Value::Kind::text: return json::escaped_size(value.text).has_value();
        case SaveStore::Value::Kind::array:
            if (depth >= SaveStore::kMaxTableDepth) return false;
            for (const SaveStore::Value& item : value.items)
                if (!value_tree_valid(item, depth + 1)) return false;
            return true;
        case SaveStore::Value::Kind::object:
            if (depth >= SaveStore::kMaxTableDepth) return false;
            for (const auto& [key, child] : value.members) {
                if (!json::escaped_size(key) || !value_tree_valid(child, depth + 1)) return false;
            }
            return true;
        default: return true;
    }
}

/// 入库校验：结构化值按其 JSON 文本计入 4096 上限（磁带码也按这份文本导出）；
/// 顶层的文本值另要求不含换行（保留旧版单行文本限制）
bool value_within_limits(const SaveStore::Value& value) {
    if (!value_tree_valid(value)) return false;
    switch (value.kind) {
        case SaveStore::Value::Kind::text:
            return value.text.size() <= SaveStore::kMaxValueLength &&
                   value.text.find('\n') == std::string::npos;
        case SaveStore::Value::Kind::number:
        case SaveStore::Value::Kind::boolean: return true;
        default: return value.dump().size() <= SaveStore::kMaxValueLength;
    }
}

int hex_nibble(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

uint32_t crc32(std::string_view data) {
    uint32_t crc = 0xFFFFFFFFu;
    for (unsigned char byte : data) {
        crc ^= byte;
        for (int bit = 0; bit < 8; ++bit)
            crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

std::string hex32(uint32_t value) {
    static const char* kDigits = "0123456789abcdef";
    std::string out(8, '0');
    for (int i = 7; i >= 0; --i) {
        out[static_cast<size_t>(i)] = kDigits[value & 0xFu];
        value >>= 4;
    }
    return out;
}

/// 正文：一份 JSON 对象（键升序、值树原样转 JSON），CRC 与落盘都只认这一份文本
std::string json_payload(const std::map<std::string, SaveStore::Value>& data) {
    return json::Value::dump_object(data);
}

// 锁住“检查旧版本 → 写临时文件 → 替换”整个区间。不能锁即将被替换的文件本身。
// Windows 的锁文件随句柄关闭而删除；Android 锁目录；浏览器在单线程虚拟文件系统内提交。
class SaveLock {
public:
#ifdef _WIN32
    explicit SaveLock(const std::string& path)
        : handle_(CreateFileA((path + ".lock").c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW,
                              FILE_ATTRIBUTE_TEMPORARY | FILE_FLAG_DELETE_ON_CLOSE, nullptr)) {}
    ~SaveLock() { if (held()) CloseHandle(handle_); }
    bool held() const { return handle_ != INVALID_HANDLE_VALUE; }
private:
    HANDLE handle_;
#elif defined(__EMSCRIPTEN__)
    explicit SaveLock(const std::string&) {}
    bool held() const { return true; }
#else
    explicit SaveLock(const std::string& path)
        : fd_(::open(std::filesystem::path(path).parent_path().c_str(), O_RDONLY | O_DIRECTORY)),
          held_(fd_ >= 0 && flock(fd_, LOCK_EX | LOCK_NB) == 0) {}
    ~SaveLock() { if (fd_ >= 0) ::close(fd_); }
    bool held() const { return held_; }
private:
    int fd_;
    bool held_;
#endif
    SaveLock(const SaveLock&) = delete;
    SaveLock& operator=(const SaveLock&) = delete;
};

bool unchanged(const std::string& path, const std::optional<std::string>& snapshot) {
    std::error_code ec;
    if (!snapshot) return !std::filesystem::exists(path, ec) && !ec;
    std::ifstream in(path, std::ios::binary);
    std::string current(snapshot->size(), '\0');
    return in.read(current.data(), current.size()) &&
           in.peek() == std::char_traits<char>::eof() && !in.bad() && current == *snapshot;
}

bool backup_legacy(const std::string& path, const std::optional<std::string>& snapshot) {
    namespace fs = std::filesystem;
    const auto base = path + ".v1";
    for (int i = 0; i < 1000; ++i) {
        const auto dest = i ? base + "." + std::to_string(i) : base;
        std::error_code ec;
        if (fs::copy_file(path, dest, fs::copy_options::none, ec)) return unchanged(dest, snapshot);
        if (ec != std::errc::file_exists) break;
    }
    return false;
}

/// 删掉半份写出的临时文件（失败路径的清理；删不掉也没有更好的补救）
void discard_tmp(const std::string& tmp) {
    std::error_code ec;
    if (std::filesystem::is_regular_file(tmp, ec)) std::filesystem::remove(tmp, ec);
}

/// 目录可写性探针：临时文件都建不出来，就永远改不成 .sav，此时老实降级只读
bool probe_writable(const std::string& path) {
    SaveLock lock(path);
    if (!lock.held()) return false;
    const auto tmp = path + ".tmp";
    std::ofstream probe(tmp, std::ios::trunc);
    if (!probe) return false;
    probe.close();
    discard_tmp(tmp);
    return true;
}

/// 旧格式解析（`key=value` 每行一条）：用于迁移与磁带码导入；值按文本处理
enum class Source { disk, tape };
using Entries = std::map<std::string, SaveStore::Value>;

bool parse_legacy(std::string_view text, Entries& out, Source source) {
    // 磁盘旧档兼容无效行，迁移前备份完整原件。磁带码导入必须每行都有效。
    if (!json::escaped_size(text)) return false;
    size_t begin = 0;
    while (begin <= text.size()) {
        const size_t end = text.find('\n', begin);
        std::string_view line = text.substr(
            begin, end == std::string_view::npos ? std::string_view::npos : end - begin);
        if (!line.empty() && line.back() == '\r') line.remove_suffix(1);
        const size_t eq = line.find('=');
        if (!line.empty()) {
            const std::string key(line.substr(0, eq));
            const bool valid = eq != std::string_view::npos && key_within_limits(key) &&
                               line.size() - eq - 1 <= SaveStore::kMaxValueLength &&
                               (out.size() < SaveStore::kMaxEntries || out.count(key));
            if (source == Source::tape && (!valid || out.count(key))) return false;
            if (valid) out[key] = SaveStore::Value::of_text(std::string(line.substr(eq + 1)));
        }
        if (end == std::string_view::npos) break;
        begin = end + 1;
    }
    return !out.empty();
}

struct Header {
    std::string cart_id;
    uint32_t crc = 0;
    std::string payload;
};

bool parse_v2(std::string_view text, Header& header) {
    const size_t newline = text.find('\n');
    if (newline == std::string_view::npos) return false;
    std::istringstream line{std::string(text.substr(0, newline))};
    std::string magic;
    int version = 0;
    std::string crc_hex;
    line >> magic >> version >> header.cart_id >> crc_hex;
    std::string trailing;
    if (magic != kMagic || version != kFormatVersion || (line >> trailing)) return false;
    if (crc_hex.size() != 8) return false;
    uint32_t crc = 0;
    for (char c : crc_hex) {
        const int nibble = hex_nibble(c);
        if (nibble < 0) return false;
        crc = (crc << 4) | static_cast<uint32_t>(nibble);
    }
    header.crc = crc;
    header.payload = std::string(text.substr(newline + 1));
    return true;
}

std::string encode(const Entries& data, const std::string& cart_id) {
    const auto payload = json_payload(data);
    return std::string(kMagic) + " " + std::to_string(kFormatVersion) + " " + cart_id +
           " " + hex32(crc32(payload)) + "\n" + payload;
}

bool decode_v2(std::string_view text, const std::string& cart_id, Entries& out) {
    Header header;
    if (!parse_v2(text, header) || header.cart_id != cart_id ||
        crc32(header.payload) != header.crc) return false;

    json::Value root;
    std::string error;
    if (!root.parse(header.payload, error) || root.kind != json::Value::Kind::object ||
        !root.duplicate_keys.empty() || root.members.size() > SaveStore::kMaxEntries)
        return false;
    for (const auto& [key, value] : root.members)
        if (!key_within_limits(key) || !value_within_limits(value)) return false;
    out = std::move(root.members);
    return true;
}

bool has_header(std::string_view text) {
    return text.substr(0, kMagic.size()) == kMagic &&
           text.substr(kMagic.size(), 1) != "=";
}

} // namespace

std::string save_text(const SaveStore::Value& value) {
    if (value.kind == SaveStore::Value::Kind::text) return value.text;
    return value.dump();
}

bool SaveStore::open(const std::string& save_dir, const std::string& cart_id, int slot) {
    namespace fs = std::filesystem;
    data_.clear();
    snapshot_.reset();
    if (slot < 0) slot = 0;
    if (slot > kMaxSlot) slot = kMaxSlot;
    cart_id_ = cart_id;
    directory_ = save_dir;
    slot_ = slot;
    const std::string suffix = slot > 0 ? ".s" + std::to_string(slot) : std::string();
    path_ = (fs::path(save_dir) / (cart_id + suffix + ".sav")).string();
    writable_ = false;
    if (save_dir.empty()) return false;

    std::error_code ec;
    fs::create_directories(save_dir, ec);
    std::error_code exists_ec;
    const bool exists = fs::exists(path_, exists_ec);
    if (exists_ec) return false;
    if (!exists) {
        writable_ = !ec && probe_writable(path_);
        return writable_;
    }

    // 只解析完整快照。旧格式容许跳过坏行，短读或尾部增长时误迁移会覆盖原档。
    std::ifstream in(path_, std::ios::binary | std::ios::ate);
    const std::streamoff bytes = in.tellg();
    if (bytes <= 0 || bytes > static_cast<std::streamoff>(kMaxCodeChars / 2)) {
        log::warn("save: unreadable or invalid file size " + path_);
        return false;
    }
    std::string text(static_cast<size_t>(bytes), '\0');
    in.seekg(0);
    if (!in.read(text.data(), bytes) || in.peek() != std::char_traits<char>::eof() || in.bad())
        return false;
    in.close();

    // 带版本头的文件只走对应的解码器，未知版本或损坏文件不得回落到旧档迁移。
    const bool versioned = has_header(text);
    const bool loaded = versioned ? decode_v2(text, cart_id, data_)
                                  : parse_legacy(text, data_, Source::disk);
    if (!loaded) {
        log::warn("save: invalid or unsupported file " + path_);
        return false;
    }
    snapshot_ = std::move(text);
    writable_ = !ec && probe_writable(path_);
    if (!versioned && writable_ && !flush(data_, true)) {
        log::warn("save: cannot safely upgrade " + path_ + " to format 2");
        writable_ = false;
    }
    return true;
}

std::optional<SaveStore::Value> SaveStore::get_value(const std::string& key) const {
    auto it = data_.find(key);
    if (it == data_.end()) return std::nullopt;
    return it->second;
}

std::optional<std::string> SaveStore::get(const std::string& key) const {
    auto value = get_value(key);
    if (!value) return std::nullopt;
    return save_text(*value);
}

bool SaveStore::set(const std::string& key, const Value& value) {
    if (!writable_ || !key_within_limits(key) || !value_within_limits(value)) return false;

    auto it = data_.find(key);
    if (it == data_.end()) {
        if (data_.size() >= kMaxEntries) return false;
        data_.emplace(key, value);
        if (flush(data_)) return true;
        data_.erase(key);  // 写盘失败：回滚到本实例的旧快照
        return false;
    }
    const Value previous = it->second;
    it->second = value;
    if (flush(data_)) return true;
    it->second = previous;
    return false;
}

bool SaveStore::select_slot(int slot) {
    if (directory_.empty() || slot < 0 || slot > kMaxSlot) return false;
    SaveStore candidate;
    if (!candidate.open(directory_, cart_id_, slot)) return false;
    *this = std::move(candidate);
    return true;
}

bool SaveStore::erase_many(const std::set<std::string>& keys) {
    if (!writable_ || keys.empty() || keys.size() > kMaxEntries) return false;
    auto next = data_;
    for (const auto& key : keys) {
        if (!key_within_limits(key)) return false;
        next.erase(key);
    }
    if (next.size() == data_.size()) return erase(*keys.begin());
    if (!flush(next)) return false;
    data_.swap(next);
    return true;
}

bool SaveStore::erase(const std::string& key) {
    if (!writable_) return false;
    auto it = data_.find(key);
    if (it == data_.end()) {
        // 幂等删除仍需确认没有其他会话在打开后新增这个键。
        SaveLock lock(path_);
        return lock.held() && unchanged(path_, snapshot_);
    }

    auto node = data_.extract(it);
    if (flush(data_)) return true;
    data_.insert(std::move(node));  // 写盘失败：把节点放回去
    return false;
}

bool SaveStore::flush(const std::map<std::string, Value>& data, bool migrating) {
    SaveLock lock(path_);
    if (!lock.held()) return false;
    if (!unchanged(path_, snapshot_)) {
        log::warn("save: file changed since open, reload before writing " + path_);
        return false;
    }
    if (migrating && !backup_legacy(path_, snapshot_)) return false;
    auto next = encode(data, cart_id_);
    const std::string tmp = path_ + ".tmp";
    std::ofstream out(tmp, std::ios::trunc | std::ios::binary);
    if (!out) return false;

    out << next;
    out.flush();
    out.close();
    if (!out) {
        discard_tmp(tmp);
        return false;
    }

    std::error_code ec;
    std::filesystem::rename(tmp, path_, ec);
    if (ec) {
        discard_tmp(tmp);
        return false;
    }
    snapshot_ = std::move(next);
    return true;
}

std::string SaveStore::export_code() const {
    if (data_.empty()) return {};
    static const char* kHex = "0123456789ABCDEF";
    const std::string payload = encode(data_, cart_id_);

    std::string code;
    code.reserve(payload.size() * 2);
    for (unsigned char c : payload) {
        code += kHex[c >> 4];
        code += kHex[c & 0x0F];
    }
    return code;
}

bool SaveStore::import_code(const std::string& code) {
    if (!writable_) return false;

    std::string payload;
    int high = -1;
    for (char c : code) {
        if (c == ' ' || c == '\n' || c == '\r' || c == '\t') continue;
        const int digit = hex_nibble(c);
        if (digit < 0 || payload.size() >= kMaxCodeChars / 2) return false;
        if (high < 0) {
            high = digit;
        } else {
            payload += static_cast<char>((high << 4) | digit);
            high = -1;
        }
    }
    if (high >= 0 || payload.empty()) return false;

    Entries next;
    const bool valid = has_header(payload) ? decode_v2(payload, cart_id_, next)
                                           : parse_legacy(payload, next, Source::tape);
    if (!valid || next.empty() || !flush(next)) return false;
    data_.swap(next);
    return true;
}

bool SaveStore::set_many(const Entries& changes) {
    if (!writable_ || changes.empty() || changes.size() > kMaxEntries) return false;
    Entries next = data_;
    for (const auto& [key, value] : changes) {
        if (!key_within_limits(key) || !value_within_limits(value)) return false;
        next[key] = value;
    }
    if (next.size() > kMaxEntries || !flush(next)) return false;
    data_.swap(next);
    return true;
}

} // namespace phos
