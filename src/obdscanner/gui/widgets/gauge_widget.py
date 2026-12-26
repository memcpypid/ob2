"""Multi-style automotive gauge widget: Semicircular Arc, 270° Radial Dial, and Digital Tile."""

from __future__ import annotations

import math
from enum import Enum

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPaintEvent,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QSizePolicy, QWidget


class GaugeStyle(str, Enum):
    """Supported visual rendering styles for AnalogGaugeWidget."""

    ARC = "arc"
    DIAL = "dial"
    DIGITAL = "digital"


class AnalogGaugeWidget(QWidget):
    """Modern automotive instrument widget supporting Arc, Radial Dial, and Digital styles."""

    def __init__(
        self,
        title: str,
        unit: str = "",
        min_value: float = 0.0,
        max_value: float = 100.0,
        precision: int = 0,
        theme: str = "dark",
        style: GaugeStyle | str = GaugeStyle.ARC,
        accent_color: str = "#58a6ff",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._title = title
        self._unit = unit
        self._min = float(min_value)
        self._max = max(float(max_value), float(min_value) + 1.0)
        self._precision = precision
        self._value: float | None = None
        self._min_seen: float | None = None
        self._max_seen: float | None = None
        self._theme = "light" if theme == "light" else "dark"
        self._style = style if isinstance(style, GaugeStyle) else GaugeStyle(style)
        self._accent = QColor(accent_color)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._apply_size_hint()

    @property
    def gauge_style(self) -> GaugeStyle:
        return self._style

    def configure(
        self,
        title: str,
        unit: str,
        min_value: float,
        max_value: float,
        precision: int = 0,
        accent_color: str | None = None,
    ) -> None:
        self._title = title
        self._unit = unit
        self._min = float(min_value)
        self._max = max(float(max_value), float(min_value) + 1.0)
        self._precision = precision
        if accent_color is not None:
            self._accent = QColor(accent_color)
        self.reset_value()

    def reset_value(self) -> None:
        self._value = None
        self._min_seen = None
        self._max_seen = None
        self.update()

    def set_value(self, value: float | None) -> None:
        self._value = value
        if value is not None:
            self._min_seen = value if self._min_seen is None else min(self._min_seen, value)
            self._max_seen = value if self._max_seen is None else max(self._max_seen, value)
        self.update()

    def set_theme(self, theme: str) -> None:
        self._theme = "light" if theme == "light" else "dark"
        self.update()

    def set_style(self, style: GaugeStyle | str) -> None:
        self._style = style if isinstance(style, GaugeStyle) else GaugeStyle(style)
        self._apply_size_hint()
        self.updateGeometry()
        self.update()

    def set_accent_color(self, color: str) -> None:
        self._accent = QColor(color)
        self.update()

    def _apply_size_hint(self) -> None:
        if self._style == GaugeStyle.DIAL:
            self.setMinimumSize(185, 190)
            self.setMaximumHeight(230)
        elif self._style == GaugeStyle.DIGITAL:
            self.setMinimumSize(175, 110)
            self.setMaximumHeight(130)
        else:
            self.setMinimumSize(175, 140)
            self.setMaximumHeight(165)

    def _format_num(self, value: float | None) -> str:
        if value is None:
            return "—"
        if self._precision == 0:
            return f"{value:.0f}"
        return f"{value:.{self._precision}f}"

    def _format_tick(self, value: float) -> str:
        span = self._max - self._min
        if span >= 2000:
            return f"{value / 1000.0:.1f}k" if value % 1000 else f"{int(value / 1000)}k"
        if abs(value) >= 10 or float(value).is_integer():
            return f"{value:.0f}"
        return f"{value:.1f}"

    def _clamped_ratio(self, value: float) -> float:
        return max(0.0, min(1.0, (value - self._min) / (self._max - self._min)))

    def _palette(self) -> dict[str, QColor]:
        is_light = self._theme == "light"
        return {
            "bg_top": QColor("#ffffff" if is_light else "#1b222c"),
            "bg_bot": QColor("#f6f8fa" if is_light else "#11161d"),
            "border": QColor("#d0d7de" if is_light else "#2b3544"),
            "track": QColor("#dde3ea" if is_light else "#26303d"),
            "tick": QColor("#8c959f" if is_light else "#566374"),
            "text": QColor("#1f2328" if is_light else "#f0f6fc"),
            "muted": QColor("#656d76" if is_light else "#8b949e"),
            "accent": QColor(self._accent),
            "warn": QColor("#cf222e" if is_light else "#ff6b6b"),
            "needle": QColor("#cf222e" if is_light else "#ff7b72"),
            "hub": QColor("#24292f" if is_light else "#e6edf3"),
        }

    def paintEvent(self, event: QPaintEvent) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self._palette()

        w = float(self.width())
        h = float(self.height())
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, pal["bg_top"])
        grad.setColorAt(1.0, pal["bg_bot"])
        painter.setBrush(grad)
        painter.setPen(QPen(pal["border"], 1.2))
        painter.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 10, 10)

        # Subtle top accent bar
        painter.setPen(Qt.PenStyle.NoPen)
        accent_bar = QColor(pal["accent"])
        accent_bar.setAlpha(200)
        painter.setBrush(accent_bar)
        painter.drawRoundedRect(QRectF(16, 2, max(20.0, w - 32), 2.5), 1.5, 1.5)

        if self._style == GaugeStyle.DIAL:
            self._paint_dial(painter, w, h, pal)
        elif self._style == GaugeStyle.DIGITAL:
            self._paint_digital(painter, w, h, pal)
        else:
            self._paint_arc(painter, w, h, pal)

    def _paint_arc(
        self,
        painter: QPainter,
        w: float,
        h: float,
        pal: dict[str, QColor],
    ) -> None:
        # Title
        title_font = QFont(self.font())
        title_font.setPointSize(8 if len(self._title) > 22 else 9)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(pal["muted"])
        elided_title = painter.fontMetrics().elidedText(
            self._title, Qt.TextElideMode.ElideRight, int(w - 20)
        )
        painter.drawText(QRectF(10, 7, w - 20, 18), Qt.AlignmentFlag.AlignCenter, elided_title)

        arc_size = min(w - 42.0, (h - 62.0) * 1.95)
        cx = w / 2.0
        arc_top = 28.0
        arc_rect = QRectF(cx - arc_size / 2.0, arc_top, arc_size, arc_size)

        # Base track
        painter.setPen(QPen(pal["track"], 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(arc_rect, 180 * 16, -180 * 16)

        # Redline zone hint (85%..100%)
        warn_arc = QColor(pal["warn"])
        warn_arc.setAlpha(110)
        painter.setPen(QPen(warn_arc, 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(arc_rect, int(27 * 16), int(-27 * 16))

        # Active progress glow + arc
        if self._value is not None:
            clamped = self._clamped_ratio(self._value)
            active = pal["warn"] if clamped >= 0.85 else pal["accent"]
            glow = QColor(active)
            glow.setAlpha(55)
            painter.setPen(QPen(glow, 16, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            span = int(round(-180.0 * 16.0 * clamped))
            painter.drawArc(arc_rect, 180 * 16, span)

            painter.setPen(QPen(active, 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(arc_rect, 180 * 16, span)

        # Center value + unit
        val_font = QFont(self.font())
        val_font.setPointSize(17)
        val_font.setBold(True)
        painter.setFont(val_font)
        painter.setPen(pal["text"])
        painter.drawText(
            QRectF(8, h * 0.43, w - 16, 30),
            Qt.AlignmentFlag.AlignCenter,
            self._format_num(self._value),
        )

        unit_font = QFont(self.font())
        unit_font.setPointSize(9)
        painter.setFont(unit_font)
        painter.setPen(pal["muted"])
        painter.drawText(QRectF(8, h * 0.67, w - 16, 16), Qt.AlignmentFlag.AlignCenter, self._unit)

        # Footer min / max pills
        self._draw_minmax_footer(painter, w, h, pal)

    def _paint_dial(
        self,
        painter: QPainter,
        w: float,
        h: float,
        pal: dict[str, QColor],
    ) -> None:
        # Title at top
        title_font = QFont(self.font())
        title_font.setPointSize(8 if len(self._title) > 22 else 9)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(pal["muted"])
        elided_title = painter.fontMetrics().elidedText(
            self._title, Qt.TextElideMode.ElideRight, int(w - 20)
        )
        painter.drawText(QRectF(10, 7, w - 20, 18), Qt.AlignmentFlag.AlignCenter, elided_title)

        dial_d = min(w - 28.0, h - 52.0)
        radius = dial_d / 2.0
        cx = w / 2.0
        cy = 28.0 + radius

        # Dial sweep: 225 deg (bottom-left) clockwise to -45 deg (bottom-right) => 270 deg span
        start_deg = 225.0
        span_deg = -270.0
        arc_rect = QRectF(cx - radius + 6, cy - radius + 6, (radius - 6) * 2, (radius - 6) * 2)

        # Outer ring
        painter.setPen(QPen(pal["track"], 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(arc_rect, int(start_deg * 16), int(span_deg * 16))

        # Redline arc (last 15% of sweep)
        red_pen = QPen(pal["warn"], 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(red_pen)
        painter.drawArc(arc_rect, int(-4.5 * 16), int(-40.5 * 16))

        # Active colored arc
        if self._value is not None:
            ratio = self._clamped_ratio(self._value)
            active = pal["warn"] if ratio >= 0.85 else pal["accent"]
            painter.setPen(QPen(active, 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(arc_rect, int(start_deg * 16), int(round(span_deg * ratio * 16)))

        # Major & minor tick marks + labels
        major_count = 6
        minor_per_major = 4
        total_ticks = major_count * minor_per_major
        tick_font = QFont(self.font())
        tick_font.setPointSize(7)
        painter.setFont(tick_font)

        for i in range(total_ticks + 1):
            frac = i / total_ticks
            angle_deg = start_deg + span_deg * frac
            rad = math.radians(angle_deg)
            is_major = (i % minor_per_major) == 0
            r_outer = radius - 11.0
            r_inner = radius - (19.0 if is_major else 15.0)
            p1 = QPointF(cx + math.cos(rad) * r_outer, cy - math.sin(rad) * r_outer)
            p2 = QPointF(cx + math.cos(rad) * r_inner, cy - math.sin(rad) * r_inner)

            tick_col = pal["warn"] if frac >= 0.85 else (pal["text"] if is_major else pal["tick"])
            painter.setPen(QPen(tick_col, 1.8 if is_major else 1.0))
            painter.drawLine(p1, p2)

            if is_major and radius >= 58.0:
                r_lbl = radius - 30.0
                lx = cx + math.cos(rad) * r_lbl
                ly = cy - math.sin(rad) * r_lbl
                val_lbl = self._min + (self._max - self._min) * frac
                painter.setPen(pal["muted"])
                painter.drawText(
                    QRectF(lx - 18, ly - 8, 36, 16),
                    Qt.AlignmentFlag.AlignCenter,
                    self._format_tick(val_lbl),
                )

        # Peak max marker dot on outer ring
        if self._max_seen is not None:
            m_frac = self._clamped_ratio(self._max_seen)
            m_rad = math.radians(start_deg + span_deg * m_frac)
            mx = cx + math.cos(m_rad) * (radius - 6.0)
            my = cy - math.sin(m_rad) * (radius - 6.0)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(pal["warn"])
            painter.drawEllipse(QPointF(mx, my), 3.0, 3.0)

        # Needle
        needle_ratio = self._clamped_ratio(self._value) if self._value is not None else 0.0
        n_rad = math.radians(start_deg + span_deg * needle_ratio)
        tip_len = radius - 16.0
        tail_len = 12.0
        side = 3.2
        tip = QPointF(cx + math.cos(n_rad) * tip_len, cy - math.sin(n_rad) * tip_len)
        tail = QPointF(cx - math.cos(n_rad) * tail_len, cy + math.sin(n_rad) * tail_len)
        perp_x = -math.sin(n_rad) * side
        perp_y = -math.cos(n_rad) * side
        left_pt = QPointF(cx + perp_x, cy + perp_y)
        right_pt = QPointF(cx - perp_x, cy - perp_y)

        painter.setPen(Qt.PenStyle.NoPen)
        needle_col = QColor(pal["needle"])
        if self._value is None:
            needle_col.setAlpha(90)
        painter.setBrush(needle_col)
        painter.drawPolygon(QPolygonF([tip, left_pt, tail, right_pt]))

        # Hub cap
        painter.setBrush(pal["hub"])
        painter.setPen(QPen(pal["border"], 1.5))
        painter.drawEllipse(QPointF(cx, cy), 6.0, 6.0)

        # Crisp digital readout at bottom inside dial gap
        val_font = QFont(self.font())
        val_font.setPointSize(13)
        val_font.setBold(True)
        painter.setFont(val_font)
        painter.setPen(pal["text"])
        painter.drawText(
            QRectF(cx - 46, cy + radius * 0.34, 92, 22),
            Qt.AlignmentFlag.AlignCenter,
            self._format_num(self._value),
        )
        unit_font = QFont(self.font())
        unit_font.setPointSize(8)
        painter.setFont(unit_font)
        painter.setPen(pal["muted"])
        painter.drawText(
            QRectF(cx - 40, cy + radius * 0.62, 80, 14),
            Qt.AlignmentFlag.AlignCenter,
            self._unit,
        )

        # Footer min / max pills
        self._draw_minmax_footer(painter, w, h, pal)

    def _paint_digital(
        self,
        painter: QPainter,
        w: float,
        h: float,
        pal: dict[str, QColor],
    ) -> None:
        title_font = QFont(self.font())
        title_font.setPointSize(8 if len(self._title) > 22 else 9)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(pal["muted"])
        elided_title = painter.fontMetrics().elidedText(
            self._title, Qt.TextElideMode.ElideRight, int(w - 24)
        )
        painter.drawText(QRectF(12, 10, w - 24, 18), Qt.AlignmentFlag.AlignLeft, elided_title)

        # Large value + inline unit
        val_font = QFont(self.font())
        val_font.setPointSize(24)
        val_font.setBold(True)
        painter.setFont(val_font)
        painter.setPen(pal["text"])
        val_str = self._format_num(self._value)
        painter.drawText(
            QRectF(12, 28, w - 68, 40),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            val_str,
        )

        unit_font = QFont(self.font())
        unit_font.setPointSize(10)
        unit_font.setBold(True)
        painter.setFont(unit_font)
        painter.setPen(pal["accent"])
        painter.drawText(
            QRectF(w - 64, 38, 52, 24),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            self._unit,
        )

        # Horizontal progress bar
        bar_rect = QRectF(12, h - 36, w - 24, 8)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(pal["track"])
        painter.drawRoundedRect(bar_rect, 4, 4)

        if self._value is not None:
            ratio = self._clamped_ratio(self._value)
            active = pal["warn"] if ratio >= 0.85 else pal["accent"]
            fill_w = max(6.0, (w - 24) * ratio)
            painter.setBrush(active)
            painter.drawRoundedRect(QRectF(12, h - 36, fill_w, 8), 4, 4)

        self._draw_minmax_footer(painter, w, h, pal)

    def _draw_minmax_footer(
        self,
        painter: QPainter,
        w: float,
        h: float,
        pal: dict[str, QColor],
    ) -> None:
        foot_font = QFont(self.font())
        foot_font.setPointSize(8)
        painter.setFont(foot_font)
        painter.setPen(pal["muted"])
        min_txt = f"Min: {self._format_num(self._min_seen)}"
        max_txt = f"Max: {self._format_num(self._max_seen)}"
        painter.drawText(QRectF(12, h - 22, w / 2 - 14, 16), Qt.AlignmentFlag.AlignLeft, min_txt)
        painter.drawText(
            QRectF(w / 2 + 2, h - 22, w / 2 - 14, 16),
            Qt.AlignmentFlag.AlignRight,
            max_txt,
        )
