-- 主题在多个 render 调用之间复用，局部属性只作用在单个面板。
local styles = { "single", "line", "rounded", "double", "heavy", "corners" }
local themes = {
  { surface = { 24, 39, 47 }, border = "green", text = "white", accent = "green",
    highlight_row = true, selection_bg = { 34, 77, 68 }, selection_fg = "white" },
  { surface = { 48, 36, 37 }, border = "yellow", text = "white", accent = "yellow",
    highlight_row = true, selection_bg = { 101, 67, 41 }, selection_fg = "white" },
}
local current, pending = 1, {}

function update()
  for _, event in ipairs(pending) do
    if event.kind == "activated" then current = event.index end
  end
  pending = {}
end

function draw()
  local theme = themes[current]
  local en = phos.sys.language() == "en"
  phos.screen.clear()
  phos.ui.render{
    screen = "header", input = false, theme = theme, rect = { x = 5, y = 3, w = 70, h = 3 },
    kind = "column", gap = 1, children = {
      { kind = "text", text = en and "PANEL WORKSHOP" or "面 板 工 坊", accent = true },
      { kind = "text", text = en and "Borders and titles" or "边框与标题对齐", dim = true },
    },
  }
  for i, style in ipairs(styles) do
    local col = (i - 1) % 3
    phos.ui.render{
      screen = style, theme = theme, input = false,
      rect = { x = 5 + col * 24, y = 8 + ((i - 1) // 3) * 10, w = 22, h = 8 },
      kind = "box", border = style, opaque = true, padding = { x = 2, y = 1 },
      title = "0" .. i, title_color = "white", title_align = ({ "start", "center", "end" })[col + 1],
      children = {
        { kind = "text", text = style:upper(), align_h = "center" },
        { kind = "bar", ratio = i / #styles },
      },
    }
  end
  pending = phos.ui.render{
    screen = "themes", theme = theme,
    rect = { x = 5, y = 29, w = 70, h = 10 },
    kind = "box", title = en and "COLOR THEME" or "界面配色",
    border = "rounded", border_color = "gray", title_color = theme.accent,
    opaque = true, padding = { x = 3, y = 1 }, gap = 2, children = {
      { kind = "list", id = "choices", height = 2, indent = 1, text_gap = 3,
        items = en and { "Jade", "Amber" } or { "青玉", "琥珀" } },
      { kind = "hint", bindings = {
        { "down", en and "Select" or "选择" }, { "a", en and "Apply" or "应用" },
      } },
    },
  }
end

function debug_state() return { theme = current } end
