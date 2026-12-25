#pragma once

#include "core/screen.hpp"
#include "core/ui.hpp"

namespace phos {

enum class Symbol { disk, tape, chip, pause };

void draw_symbol(Screen& screen, const ui::Rect& area, Symbol symbol, const ui::Style& style,
                 int offset_y = 0);

} // namespace phos
