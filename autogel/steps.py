"""Folding step sections for the autogel panel.

Each step (Picture, Lanes, Bands, Ladder, Results, Figure, plus Compare lanes and Display) is a
header button above its content. The header shows the step's number - a ✓ once it is done - its
title and a one-line summary ("10 lanes, gel area marked"); clicking it folds or unfolds the
content. After each main action the panel opens the next step and folds the finished ones.
"""
from __future__ import annotations

from qtpy.QtCore import Qt
from qtpy.QtWidgets import QFrame, QPushButton, QSizePolicy, QVBoxLayout, QWidget

# Colours that work on napari's dark and light themes (text keeps the theme's own colour).
PANEL_STYLE = """
QPushButton#stepHeader {
    text-align: left; padding: 9px 12px; font-weight: 600;
    border: 1px solid rgba(128, 128, 128, 0.40); border-radius: 8px;
    background: rgba(128, 128, 128, 0.10);
}
QPushButton#stepHeader:hover { background: rgba(128, 128, 128, 0.20); }
QPushButton#stepHeader[current="true"] { border: 1px solid #5b8fd6; }
QPushButton#stepHeader[done="true"] { color: palette(text); }
QFrame#stepBody { border: 0; margin: 0 0 4px 0; }
QPushButton#primary {
    background: #2f7bd8; color: #ffffff; border: 0; border-radius: 7px;
    padding: 9px 12px; font-weight: 600;
}
QPushButton#primary:hover { background: #3b88e6; }
QPushButton#primary:disabled { background: rgba(47, 123, 216, 0.45); }
QLabel#statusStrip {
    background: rgba(47, 123, 216, 0.18); border-radius: 8px; padding: 8px 10px;
}
"""


class StepSection(QWidget):
    """Header button + content. ``number`` None for sections without a step number."""

    def __init__(self, title: str, body: QWidget, number: int | None = None, parent=None):
        super().__init__(parent)
        self.title, self.number, self.body = title, number, body
        self.done, self.summary, self.current = False, "", False
        self.header = QPushButton()
        self.header.setObjectName("stepHeader")
        self.header.setCheckable(True)
        self.header.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.header.toggled.connect(self._toggled)
        frame = QFrame()
        frame.setObjectName("stepBody")
        fl = QVBoxLayout(frame)
        fl.setContentsMargins(0, 2, 0, 4)
        fl.addWidget(body)
        self.frame = frame
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(self.header)
        lay.addWidget(frame)
        self._render()
        self.set_expanded(True)

    # ------------------------------------------------------------------ state
    @property
    def expanded(self) -> bool:
        return self.header.isChecked()

    def set_expanded(self, on: bool):
        self.header.setChecked(on)
        self._show_body(on)

    def set_state(self, done: bool | None = None, summary: str | None = None, current: bool | None = None):
        if done is not None:
            self.done = done
        if summary is not None:
            self.summary = summary
        if current is not None:
            self.current = current
        self._render()

    # ------------------------------------------------------------------ drawing
    def _toggled(self, on: bool):
        self._show_body(on)

    def _show_body(self, on: bool):
        self.frame.setVisible(on)
        self._render()

    def _render(self):
        badge = "✓" if self.done else (str(self.number) if self.number is not None else "")
        arrow = "▾" if self.expanded else "▸"
        parts = [p for p in (badge, self.title) if p]
        text = f"{arrow}  " + "   ".join(parts)
        if self.summary and not self.expanded:
            text += f"   ·   {self.summary}"
        self.header.setText(text)
        self.header.setToolTip(self.summary or self.title)
        self.header.setAccessibleName(f"{self.title}: {'done' if self.done else 'not done'}"
                                      + (f", {self.summary}" if self.summary else ""))
        for prop, val in (("done", self.done), ("current", self.current)):
            if self.header.property(prop) != val:
                self.header.setProperty(prop, val)
                self.header.style().unpolish(self.header)
                self.header.style().polish(self.header)
