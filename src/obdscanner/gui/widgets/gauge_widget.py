"""Custom QPainter semicircular radial gauge widget for live OBD-II values."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget


class AnalogGaugeWidget(QWidget):
    """Lightweight semicircular gauge displaying title, value, unit, and arc progress."""

    def __init__(
        self,
        title: str,
        unit: str = "",
        min_value: float = 0.0,
        max_value: float = 100.0,
        precision: int = 0,
        theme: str = "dark",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._title = title
        self._unit = unit
        self._min = min_value
        self._max = max(max_value, min_value + 1.0)
        self._precision = precision
        self._value: float | None = None
        self._theme = theme
        self.setMinimumSize(175, 130)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def configure(
        self,
        title: str,
        unit: str,
        min_value: float,
        max_value: float,
        precision: int = 0,
    ) -> None:
        self._title = title
        self._unit = unit
        self._min = min_value
        self._max = max(max_value, min_value + 1.0)
        self._precision = precision
        self._value = None
        self.update()

    def set_value(self, value: float | None) -> None:
        self._value = value
        self.update()

    def set_theme(self, theme: str) -> None:
        self._theme = "light" if theme == "light" else "dark"
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        is_light = self._theme == "light"
        bg_card = QColor("#ffffff" if is_light else "#161b22")
        border_card = QColor("#d0d7de" if is_light else "#26303c")
        track_color = QColor("#e1e6ec" if is_light else "#26303c")
        text_primary = QColor("#1f2328" if is_light else "#f0f6fc")
        text_muted = QColor("#656d76" if is_light else "#8b949e")
        accent = QColor("#0969da" if is_light else "#58a6ff")
        warn_color = QColor("#cf222e" if is_light else "#f85149")

        w = float(self.width())
        h = float(self.height())
        painter.setBrush(bg_card)
        painter.setPen(QPen(border_card, 1))
        painter.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 8, 8)

        # Semicircle arc geometry
        margin = 18.0
        arc_size = min(w - margin * 2, (h - 32.0) * 2.0)
        arc_rect = QRectF((w - arc_size) / 2.0, 22.0, arc_size, arc_size)

        track_pen = QPen(track_color, 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawArc(arc_rect, 180 * 16, -180 * 16)

        if self._value is not None:
            ratio = (self._value - self._min) / (self._max - self._min)
            clamped = max(0.0, min(1.0, ratio))
            active_color = warn_color if clamped >= 0.85 else accent
            val_pen = QPen(active_color, 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(val_pen)
            span_angle = int(round(-180.0 * 16.0 * clamped))
            painter.drawArc(arc_rect, 180 * 16, span_angle)

        # Title
        title_font = QFont(self.font())
        title_font.setPointSize(9)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(text_muted)
        painter.drawText(QRectF(8, 6, w - 16, 18), Qt.AlignmentFlag.AlignCenter, self._title)

        # Center value
        val_text = (
            "—"
            if self._value is None
            else (
                f"{self._value:.0f}"
                if self._precision == 0
                else f"{self._value:.{self._precision}f}"
            )
        )
        val_font = QFont(self.font())
        val_font.setPointSize(16)
        val_font.setBold(True)
        painter.setFont(val_font)
        painter.setPen(text_primary)
        painter.drawText(QRectF(8, h * 0.44, w - 16, 30), Qt.AlignmentFlag.AlignCenter, val_text)

        # Unit
        unit_font = QFont(self.font())
        unit_font.setPointSize(9)
        painter.setFont(unit_font)
        painter.setPen(text_muted)
        painter.drawText(QRectF(8, h * 0.72, w - 16, 18), Qt.AlignmentFlag.AlignCenter, self._unit)

