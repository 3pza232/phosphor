#pragma once

#include <cstdint>
#include <string>

namespace phos::net::frame {

inline void append_u32_be(std::string& out, std::uint32_t value) {
    out.push_back(static_cast<char>((value >> 24) & 0xFF));
    out.push_back(static_cast<char>((value >> 16) & 0xFF));
    out.push_back(static_cast<char>((value >> 8) & 0xFF));
    out.push_back(static_cast<char>(value & 0xFF));
}

inline std::uint32_t read_u32_be(const unsigned char* p) {
    return (static_cast<std::uint32_t>(p[0]) << 24) | (static_cast<std::uint32_t>(p[1]) << 16) |
           (static_cast<std::uint32_t>(p[2]) << 8) | static_cast<std::uint32_t>(p[3]);
}

/// [uint32 大端长度][载荷]
inline std::string make_frame(const std::string& payload) {
    std::string frame;
    frame.reserve(payload.size() + 4);
    append_u32_be(frame, static_cast<std::uint32_t>(payload.size()));
    frame += payload;
    return frame;
}

/// 信封（第一段）与数据（第二段）用换行分隔：信封是紧凑 JSON（无裸换行），
/// 数据段可以含数组/嵌套——原样透传，不做二次解析。
inline std::string make_payload(const std::string& envelope_json, const std::string& data_json) {
    return envelope_json + "\n" + data_json;
}

} // namespace phos::net::frame
