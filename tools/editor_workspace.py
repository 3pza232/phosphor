"""工作区文件选择、预览与文本、地图草稿切换。"""

import os
from pathlib import Path
import wave

from PIL import Image

from editor_code import LIMIT, TEXT
from editor_colors import colors as palette
from editor_map import MapEditor
import editor_settings as preferences
from editor_watch import shared_read


class WorkspaceFiles:
    def map_active(self):
        return bool(self.editor and self.editor.winfo_manager() and self.tabs.select() == str(self.files_page))

    def map_dirty(self):
        return bool(self.editor and self.editor.rows != self.editor.saved)

    def file_panel(self, panel):
        for widget in (self.source_view, self.code_view, self.editor, self.draft, self.code_draft):
            if widget is not None:
                widget.pack_forget()
        if panel != self.editor and self.map_dirty():
            self.draft.pack(anchor="w", pady=(0, 6))
        if panel != self.code_view and self.code_view.dirty:
            self.code_draft.pack(anchor="w", pady=(0, 6))
        panel.pack(fill="both", expand=True)

    def show_source(self, text, *, diff=False):
        self.file_panel(self.source_view)
        self.source_view.show(text, diff=diff)

    def show_draft(self):
        self.pin_view()
        self.file_panel(self.editor)
        self.tabs.select(self.files_page)

    def show_code(self):
        self.pin_view()
        self.file_panel(self.code_view)
        self.tabs.select(self.files_page)
        self.code_view.body.focus_set()

    def reselect(self, event):
        row = self.tree.identify_row(event.y)
        if row and self.tree.selection() == (row,) and not self.tree.get_children(row):
            self.inspect(event)

    def tree_file(self, row):
        if not row or not self.project:
            return None
        path = self.project / row
        if self.project in path.parents and path.resolve() == path and path.is_file():
            return path
        return None

    def open_external(self, event=None):
        row = self.tree.identify_row(event.y) if event else self.tree.focus()
        path = self.tree_file(row)
        if path:
            try:
                os.startfile(path)
                self.status.set("已交给系统默认应用    ·    " + row)
            except OSError as error:
                self.status.set(f"无法用默认应用打开 {row}    ·    {error}")
            return "break"

    def file_menu(self, event):
        row = self.tree.identify_row(event.y)
        path = self.tree_file(row)
        if not path:
            return
        self.tree.selection_set(row)
        self.tree.focus(row)
        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(str(path))
            self.status.set("已复制文件路径")

        return preferences.popup(self.root, event.x_root, event.y_root, [
            ("复制路径", copy, palette.SOFT),
            ("用默认应用打开", self.open_external, palette.INK),
            ("打开所在目录", lambda: os.startfile(path.parent), palette.SOFT),
        ])

    def show_map(self, path):
        # 地图只在首次打开对应文件时创建，切回同一份草稿不重读磁盘。
        if self.editor is None:
            self.editor = MapEditor(self.files_page, self.status.set, lambda: self.schedule(1))
            self.editor.project = self.project
            self.editor.shortcut_hint(self.options["save"])
        if not (self.map_dirty() and self.editor.path == path) and not self.editor.open(path):
            return False
        self.show_draft()
        return True

    def inspect(self, event):
        selection = self.tree.selection()
        if not selection or not self.project:
            return
        self.pin_view()
        name = Path(selection[0])
        path = self.tree_file(selection[0])
        if not path:
            return
        try:
            suffix = path.suffix.lower()
            if suffix in (".png", ".jpg", ".jpeg", ".wav"):
                self.media.open(name, shared_read(path, 64 * 1024**2))
                self.tabs.select(self.media)
            elif suffix == ".map":
                if not self.show_map(path):
                    return
            else:
                data = shared_read(path, LIMIT)
                if suffix in TEXT or path.name == ".gitignore":
                    if not self.code_view.open_file(self.project, path, data):
                        return
                    self.show_code()
                else:
                    self.show_source(f"{name.as_posix()}    /    只读预览    ·    双击使用系统应用\n\n"
                                     + data.decode("utf-8-sig", "replace"))
                    self.tabs.select(1)
            self.status.set(str(path))
        except (OSError, ValueError, EOFError, wave.Error, Image.DecompressionBombError) as error:
            self.status.set(str(error)[:110])
