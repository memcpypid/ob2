"""Reusable status badges, KPI cards, and page header widgets."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class StatusBadge(QLabel):
    """Compact colored pill badge for connection, voltage, and protocol status."""

    _PALETTES: dict[str, tuple[str, str, str]] = {
        "ok": ("#123524", "#2ea043", "#7ee787"),
        "warning": ("#3a2e08", "#d29922", "#f2cc60"),
        "error": ("#3d181a", "#da3633", "#ffa198"),
        "info": ("#142a46", "#388bfd", "#79c0ff"),
        "neutral": ("#21262d", "#484f58", "#c9d1d9"),
    }

    def __init__(
        self,
        text: str = "Disconnected",
        variant: str = "neutral",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.set_status(text, variant)

    def set_status(self, text: str, variant: str = "neutral") -> None:
        """Update badge text and color scheme."""
        bg, border, fg = self._PALETTES.get(variant, self._PALETTES["neutral"])
        self.setText(text)
        self.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border}; "
            "border-radius: 10px; padding: 3px 10px; font-size: 11px; font-weight: 600;"
        )


class InfoCard(QFrame):
    """Card widget displaying a label, prominent value, and optional subtitle."""

    def __init__(
        self,
        title: str,
        value: str = "—",
        detail: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setMinimumWidth(160)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        self._title = QLabel(title)
        self._title.setObjectName("CardLabel")
        self._value = QLabel(value)
        self._value.setObjectName("CardValue")
        self._value.setWordWrap(True)
        self._detail = QLabel(detail)
        self._detail.setObjectName("CardDetail")
        self._detail.setWordWrap(True)

        layout.addWidget(self._title)
        layout.addWidget(self._value)
        layout.addWidget(self._detail)
        layout.addStretch(1)

    def set_content(self, value: str, detail: str = "") -> None:
        """Update value and optional detail text."""
        self._value.setText(value)
        self._detail.setText(detail)
        self._detail.setVisible(bool(detail))


class PageHeader(QWidget):
    """Standard page header with title, subtitle, and optional right-side widgets."""

    def __init__(self, title: str, subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 4)

        text_box = QVBoxLayout()
        text_box.setSpacing(2)
        lbl_title = QLabel(title)
        lbl_title.setObjectName("PageTitle")
        text_box.addWidget(lbl_title)
        if subtitle:
            lbl_sub = QLabel(subtitle)
            lbl_sub.setObjectName("PageSubtitle")
            lbl_sub.setWordWrap(True)
            text_box.addWidget(lbl_sub)

        outer.addLayout(text_box, 1)
        self.actions_layout = QHBoxLayout()
        self.actions_layout.setSpacing(8)
        outer.addLayout(self.actions_layout)

