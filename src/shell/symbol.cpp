#include "shell/symbol.hpp"

#include "shell/finish.hpp"

#include <string_view>

namespace phos {
namespace {

using Sprite = std::string_view[9];

constexpr Sprite kDisk{
    "  AAAAFFFFAAA  ", "  AAAA..FFAAA  ", "  AAAAFFFFAAA  ",
    "  AAAAAAAAAAA  ", "  ADDDDDDDDDA  ", "  ADFFFFFFFDA  ",
    "  ADDDDDDDDDA  ", "  ADFFFFDDDDA  ", "  AAAAAAAAAAA  ",
};
constexpr Sprite kTape{
    " AAAAAAAAAAAAA ", "ADDDDDDDDDDDDDA", "ADDFFDDDDDDFFDA",
    "ADF..FAAAAF..FA", "ADDFFDDDDDDFFDA", "ADDDDDDDDDDDDDA",
    "AAAAFFFFFFFAAAA", "AADDDDDDDDDDDAA", " AAAAAAAAAAAAA ",
};
constexpr Sprite kChip{
    "   A A A A A   ", "  FFFFFFFFFFF  ", " AFDDDDDDDDDF A",
    "  FDDAAAAADDF  ", " AFDDADDDADDF A", "  FDDAAAAADDF  ",
    " AFDDDDDDDDDF A", "  FFFFFFFFFFF  ", "   A A A A A   ",
};
constexpr Sprite kPause{
    "", "  AAAA   AAAA  ", "  FFFA   FFFA  ", "  FFFA   FFFA  ",
    "  FFFA   FFFA  ", "  FFFA   FFFA  ", "  FFFA   FFFA  ",
    "  DDDD   DDDD  ", "",
};

const Sprite& sprite(Symbol symbol) {
    switch (symbol) {
        case Symbol::disk: return kDisk;
        case Symbol::tape: return kTape;
        case Symbol::chip: return kChip;
        case Symbol::pause: return kPause;
    }
    return kDisk;
}

} // namespace

void draw_symbol(Screen& screen, const ui::Rect& area, Symbol symbol, const ui::Style& style,
                 int offset_y) {
    const Color shade = finish::mix(style.bg, style.frame, .6f);
    int y = area.y + area.h / 2 - 4 + offset_y;
    for (auto row : sprite(symbol)) {
        int x = area.x + (area.w - static_cast<int>(row.size())) / 2;
        for (char ch : row) {
            if (ch != ' ' && ch != '.') {
                const Color c = ch == 'A' ? style.accent : ch == 'F' ? style.fg : shade;
                screen.back(x, y, c);
            }
            ++x;
        }
        ++y;
    }
}

} // namespace phos
