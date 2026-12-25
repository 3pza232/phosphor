#pragma once

#include <cstddef>

namespace phos {

struct SaveLimits {
    static constexpr std::size_t kMaxKeyLength = 64;
    static constexpr std::size_t kMaxValueLength = 4096;
    static constexpr std::size_t kMaxEntries = 256;
    // JSON 控制字符最多展开为六字节，另计头部、分隔符和十六进制编码。
    static constexpr std::size_t kMaxCodeChars =
        2 * (128 + kMaxEntries * (6 * (kMaxKeyLength + kMaxValueLength) + 8));
    static constexpr int kMaxSlot = 9;
};

} // namespace phos
