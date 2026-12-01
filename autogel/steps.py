"""Folding step sections for the autogel panel.

Each step (Picture, Lanes, Bands, Ladder, Results, Figure, plus Compare lanes and Display) is a
header button above its content. The header shows a round badge - the step's number, a green ✓
once it is done, blue for the step that is next - its title and a one-line summary ("10 lanes,
gel area marked"); clicking it folds or unfolds the content.
"""
from __future__ import annotations

from qtpy.QtCore import Qt
from qtpy.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

# Colours that work on napari's dark and light themes (text keeps the theme's own colour).
DONE_BG, DONE_FG = "#1e4d3c", "#5fd3a5"
CURRENT_BG = "#2f7bd8"
PANEL_STYLE = f"""
QPushButton#stepHeader {{
    text-align: left; padding: 0; border: 1px solid rgba(128, 128, 128, 0.40); border-radius: 8px;
    background: rgba(128, 128, 128, 0.10);
}}
QPushButton#stepHeader:hover {{ background: rgba(128, 128, 128, 0.20); }}
QPushButton#stepHeader[current="true"] {{ border: 1px solid #5b8fd6; }}
QLabel#stepTitle {{ font-weight: 600; background: transparent; }}
QLabel#stepSummary {{ color: rgba(150, 156, 166, 1); background: transparent; }}
QLabel#stepArrow {{ background: transparent; }}
QLabel#stepBadge {{
    min-width: 22px; max-width: 22px; min-height: 22px; max-height: 22px; border-radius: 11px;
    font-weight: 700; font-size: 11px; background: transparent;
    border: 1px solid rgba(128, 128, 128, 0.75);
}}
QLabel#stepBadge[state="done"] {{ background: {DONE_BG}; color: {DONE_FG}; border: 0; }}
QLabel#stepBadge[state="current"] {{ background: {CURRENT_BG}; color: #ffffff; border: 0; }}
QFrame#stepBody {{ border: 0; margin: 0 0 4px 0; }}
QPushButton#primary {{
    background: #2f7bd8; color: #ffffff; border: 0; border-radius: 7px;
    padding: 9px 12px; font-weight: 600;
}}
QPushButton#primary:hover {{ background: #3b88e6; }}
QPushButton#primary:disabled {{ background: rgba(47, 123, 216, 0.45); }}
QLabel#statusStrip {{
    background: rgba(47, 123, 216, 0.18); border-radius: 8px; padding: 8px 10px;
}}
"""


def _label(name: str) -> QLabel:
    lab = QLabel()
    lab.setObjectName(name)
    lab.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    return lab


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
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(10, 7, 10, 7)
        hl.setSpacing(10)
        self.badge = _label("stepBadge")
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setVisible(number is not None)
        self.lbl_title = _label("stepTitle")
        self.lbl_title.setText(title)
        self.lbl_summary = _label("stepSummary")
        # a long summary must not widen the panel: it is cut, the tooltip has it in full
        self.lbl_summary.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.lbl_arrow = _label("stepArrow")
        hl.addWidget(self.badge)
        hl.addWidget(self.lbl_title)
        hl.addWidget(self.lbl_summary, 1)
        hl.addWidget(self.lbl_arrow)
        self.header.setMinimumHeight(38)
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
        self.frame.setVisible(on)
        self._render()

    def set_state(self, done: bool | None = None, summary: str | None = None, current: bool | None = None):
        if done is not None:
            self.done = done
        if summary is not None:
            self.summary = summary
        if current is not None:
            self.current = current
        self._render()

    def text(self) -> str:
        """The header as one line of text (for tests and screen readers)."""
        badge = "✓" if self.done else (str(self.number) if self.number is not None else "")
        return "  ".join(p for p in (badge, self.title, self.summary) if p)

    # ------------------------------------------------------------------ drawing
    def _toggled(self, on: bool):
        self.frame.setVisible(on)
        self._render()

    def _render(self):
        state = "done" if self.done else ("current" if self.current else "todo")
        self.badge.setText("✓" if self.done else (str(self.number) if self.number is not None else ""))
        self.lbl_summary.setText(self.summary)
        self.lbl_arrow.setText("▾" if self.expanded else "▸")
        self.header.setToolTip(self.summary or self.title)
        self.header.setAccessibleName(f"{self.title}: {'done' if self.done else 'not done'}"
                                      + (f", {self.summary}" if self.summary else ""))
        for w, prop, val in ((self.badge, "state", state), (self.header, "current", self.current)):
            if w.property(prop) != val:
                w.setProperty(prop, val)
                w.style().unpolish(w)
                w.style().polish(w)
