"""Tab strip and page visibility, independent of page contents."""

from __future__ import annotations

import tkinter as tk

from slactive.desktop.theme import CREAM, FONT, INK
from slactive.desktop.widgets import make_card


class TabPages:
    def __init__(self, parent: tk.Misc, tab_width: int = 100) -> None:
        self.pages: dict[str, tk.Frame] = {}
        self.labels: list[tuple[str, str, str]] = []
        self.active_page: str | None = None
        self._tab_width = tab_width
        self.tabs = tk.Canvas(parent, bg=CREAM, height=34, highlightthickness=0)
        self.tabs.pack(fill="x")
        self.tabs.bind("<Configure>", lambda _event: self.draw())
        self.content = make_card(parent, tabbed=True, pady=9)

    def add(self, name: str, label: str, page: object, color: str) -> None:
        self.pages[name] = page.frame  # type: ignore[attr-defined]
        self.labels.append((name, label, color))
        if self.active_page is None:
            self.show(name)

    def draw(self) -> None:
        ink = INK
        self.tabs.delete("all")
        width = max(1, self.tabs.winfo_width() - 4)
        self.tabs.create_line(0, 33, width, 33, fill=ink, width=2)
        step = self._tab_width + 6
        for index, (name, label, color) in enumerate(self.labels):
            left = 1 + index * step
            right = left + self._tab_width
            selected = name == self.active_page
            top = 2 if selected else 6
            tag = "tab_" + name
            self.tabs.create_polygon(
                left,
                33,
                left,
                top + 6,
                left + 6,
                top,
                right - 6,
                top,
                right,
                top + 6,
                right,
                33,
                fill="white" if selected else color,
                outline=ink,
                width=2,
                tags=tag,
            )
            if selected:
                self.tabs.create_line(left + 1, 33, right - 1, 33, fill="white", width=3)
            self.tabs.create_text(
                (left + right) / 2,
                19,
                text=label,
                fill=ink,
                font=(FONT, 8, "bold"),
                tags=tag,
            )
            self.tabs.tag_bind(tag, "<Button-1>", lambda _event, p=name: self.show(p))
            self.tabs.tag_bind(tag, "<Enter>", lambda _event: self.tabs.config(cursor="hand2"))
            self.tabs.tag_bind(tag, "<Leave>", lambda _event: self.tabs.config(cursor=""))

    def show(self, name: str) -> None:
        for page in self.pages.values():
            page.pack_forget()
        self.pages[name].pack(fill="x")
        self.active_page = name
        self.draw()
