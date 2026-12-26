#pragma once

#include <charconv>
#include <string>
#include <string_view>

namespace phos::ui {

// 由同一前缀生成和解析动态控件 id。拒绝负数、溢出、空编号与尾随字符。
struct RowIds {
    std::string_view prefix;

    std::string operator()(int row) const { return std::string(prefix) + std::to_string(row); }

    int index(std::string_view id) const {
        if (id.size() <= prefix.size() || id.substr(0, prefix.size()) != prefix) return -1;
        int row = 0;
        const char* first = id.data() + prefix.size();
        const char* end = id.data() + id.size();
        if (*first < '0' || *first > '9') return -1;
        const auto result = std::from_chars(first, end, row);
        return result.ec == std::errc{} && result.ptr == end ? row : -1;
    }
};

} // namespace phos::ui
