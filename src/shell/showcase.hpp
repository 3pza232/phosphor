#pragma once

#include "shell/shelf_view.hpp"

namespace phos::shelf {

void draw_showcase(Screen& screen, const ui::Rect& content, const ShelfView& view,
                   const ui::Style& style);

} // namespace phos::shelf
