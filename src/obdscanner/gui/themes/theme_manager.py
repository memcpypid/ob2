"""Light and Dark QSS theme definitions."""

from __future__ import annotations

DARK_QSS = """
QWidget {
    background-color: #11161d;
    color: #e6edf3;
    font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif;
    font-size: 13px;
}

QMainWindow {
    background-color: #0d1117;
}

#Sidebar {
    background-color: #0d1117;
    border-right: 1px solid #26303c;
}

#AppTitle {
    font-size: 15px;
    font-weight: 700;
    color: #58a6ff;
    padding: 4px 0;
}

#AppSubtitle {
    font-size: 11px;
    color: #8b949e;
}

QPushButton#NavButton {
    text-align: left;
    padding: 10px 14px;
    border: none;
    border-radius: 6px;
    background-color: transparent;
    color: #c9d1d9;
    font-weight: 500;
}

QPushButton#NavButton:hover {
    background-color: #1b222c;
    color: #ffffff;
}

QPushButton#NavButton:checked {
    background-color: #1f3552;
    color: #79c0ff;
    font-weight: 600;
}

#TopBar {
    background-color: #161b22;
    border-bottom: 1px solid #26303c;
}

#Card, QGroupBox {
    background-color: #161b22;
    border: 1px solid #26303c;
    border-radius: 8px;
}

QGroupBox {
    margin-top: 12px;
    padding: 14px 12px 12px 12px;
    font-weight: 600;
    color: #c9d1d9;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    color: #79c0ff;
}

#PageTitle {
    font-size: 20px;
    font-weight: 700;
    color: #f0f6fc;
}

#PageSubtitle {
    font-size: 12px;
    color: #8b949e;
}

#CardLabel {
    font-size: 11px;
    font-weight: 600;
    color: #8b949e;
    text-transform: uppercase;
}

#CardValue {
    font-size: 16px;
    font-weight: 700;
    color: #f0f6fc;
}

#CardDetail {
    font-size: 11px;
    color: #8b949e;
}

QPushButton {
    background-color: #21262d;
    color: #e6edf3;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 7px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #30363d;
    border-color: #58a6ff;
}

QPushButton:disabled {
    color: #555e68;
    background-color: #161b22;
    border-color: #21262d;
}

QPushButton#PrimaryButton {
    background-color: #1f6feb;
    border-color: #388bfd;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #388bfd;
}

QPushButton#PrimaryButton:disabled {
    background-color: #1a3357;
    border-color: #1f3d66;
    color: #6f86a6;
}

QPushButton#DangerButton {
    background-color: #da3633;
    border-color: #f85149;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#DangerButton:hover {
    background-color: #f85149;
}

QPushButton#ChipButton {
    padding: 4px 10px;
    border-radius: 12px;
    font-size: 11px;
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #0d1117;
    color: #e6edf3;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: #1f6feb;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #58a6ff;
}

QPlainTextEdit, QTextEdit {
    background-color: #0d1117;
    color: #e6edf3;
    border: 1px solid #30363d;
    border-radius: 6px;
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
    font-size: 12px;
    padding: 6px;
}

QTableWidget {
    background-color: #0d1117;
    alternate-background-color: #131922;
    color: #e6edf3;
    gridline-color: #21262d;
    border: 1px solid #30363d;
    border-radius: 6px;
}

QHeaderView::section {
    background-color: #161b22;
    color: #8b949e;
    border: none;
    border-bottom: 1px solid #30363d;
    border-right: 1px solid #21262d;
    padding: 6px 8px;
    font-weight: 600;
    font-size: 11px;
}

QCheckBox {
    spacing: 8px;
}

QProgressBar {
    background-color: #0d1117;
    border: 1px solid #30363d;
    border-radius: 4px;
    height: 8px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #1f6feb;
    border-radius: 3px;
}

QStatusBar {
    background-color: #161b22;
    border-top: 1px solid #26303c;
    color: #8b949e;
}

#WarningBanner {
    background-color: #332701;
    border: 1px solid #9e6a03;
    border-radius: 6px;
    color: #f2cc60;
    padding: 8px 12px;
}

#ErrorBanner {
    background-color: #3c1618;
    border: 1px solid #da3633;
    border-radius: 6px;
    color: #ffa198;
    padding: 8px 12px;
}
"""

LIGHT_QSS = """
QWidget {
    background-color: #f5f7fa;
    color: #1f2328;
    font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif;
    font-size: 13px;
}

QMainWindow {
    background-color: #eef1f5;
}

#Sidebar {
    background-color: #ffffff;
    border-right: 1px solid #d0d7de;
}

#AppTitle {
    font-size: 15px;
    font-weight: 700;
    color: #0969da;
    padding: 4px 0;
}

#AppSubtitle {
    font-size: 11px;
    color: #656d76;
}

QPushButton#NavButton {
    text-align: left;
    padding: 10px 14px;
    border: none;
    border-radius: 6px;
    background-color: transparent;
    color: #24292f;
    font-weight: 500;
}

QPushButton#NavButton:hover {
    background-color: #eaeef2;
    color: #1f2328;
}

QPushButton#NavButton:checked {
    background-color: #ddf4ff;
    color: #0969da;
    font-weight: 600;
}

#TopBar {
    background-color: #ffffff;
    border-bottom: 1px solid #d0d7de;
}

#Card, QGroupBox {
    background-color: #ffffff;
    border: 1px solid #d0d7de;
    border-radius: 8px;
}

QGroupBox {
    margin-top: 12px;
    padding: 14px 12px 12px 12px;
    font-weight: 600;
    color: #1f2328;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    color: #0969da;
}

#PageTitle {
    font-size: 20px;
    font-weight: 700;
    color: #1f2328;
}

#PageSubtitle {
    font-size: 12px;
    color: #656d76;
}

#CardLabel {
    font-size: 11px;
    font-weight: 600;
    color: #656d76;
    text-transform: uppercase;
}

#CardValue {
    font-size: 16px;
    font-weight: 700;
    color: #1f2328;
}

#CardDetail {
    font-size: 11px;
    color: #656d76;
}

QPushButton {
    background-color: #f6f8fa;
    color: #24292f;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    padding: 7px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #eaeef2;
    border-color: #0969da;
}

QPushButton:disabled {
    color: #8c959f;
    background-color: #f6f8fa;
    border-color: #e1e6ec;
}

QPushButton#PrimaryButton {
    background-color: #0969da;
    border-color: #0550ae;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #0860ca;
}

QPushButton#PrimaryButton:disabled {
    background-color: #9ecbff;
    border-color: #9ecbff;
    color: #ffffff;
}

QPushButton#DangerButton {
    background-color: #cf222e;
    border-color: #a40e26;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#DangerButton:hover {
    background-color: #a40e26;
}

QPushButton#ChipButton {
    padding: 4px 10px;
    border-radius: 12px;
    font-size: 11px;
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #ffffff;
    color: #1f2328;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    padding: 6px 10px;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #0969da;
}

QPlainTextEdit, QTextEdit {
    background-color: #f6f8fa;
    color: #1f2328;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    font-family: "JetBrains Mono", "Fira Code", "Consolas", monospace;
    font-size: 12px;
    padding: 6px;
}

QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f6f8fa;
    color: #1f2328;
    gridline-color: #e1e6ec;
    border: 1px solid #d0d7de;
    border-radius: 6px;
}

QHeaderView::section {
    background-color: #f6f8fa;
    color: #57606a;
    border: none;
    border-bottom: 1px solid #d0d7de;
    border-right: 1px solid #e1e6ec;
    padding: 6px 8px;
    font-weight: 600;
    font-size: 11px;
}

QProgressBar {
    background-color: #eaeef2;
    border: 1px solid #d0d7de;
    border-radius: 4px;
    height: 8px;
}

QProgressBar::chunk {
    background-color: #0969da;
    border-radius: 3px;
}

QStatusBar {
    background-color: #ffffff;
    border-top: 1px solid #d0d7de;
    color: #57606a;
}

#WarningBanner {
    background-color: #fff8c5;
    border: 1px solid #d4a72c;
    border-radius: 6px;
    color: #7d4e00;
    padding: 8px 12px;
}

#ErrorBanner {
    background-color: #ffebe9;
    border: 1px solid #cf222e;
    border-radius: 6px;
    color: #82071e;
    padding: 8px 12px;
}
"""


def get_stylesheet(theme: str) -> str:
    """Return the QSS stylesheet for 'dark' or 'light' theme."""
    return LIGHT_QSS if theme == "light" else DARK_QSS

