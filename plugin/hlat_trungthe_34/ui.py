"""Kiểu hiển thị cục bộ của hộp thoại; dùng màu từ giao diện QGIS hiện tại."""
from qgis.PyQt.QtGui import QPalette


def apply_dialog_style(dialog):
    palette = dialog.palette()
    base = palette.color(QPalette.Base).name()
    window = palette.color(QPalette.Window).name()
    text = palette.color(QPalette.Text).name()
    muted = palette.color(QPalette.Disabled, QPalette.Text).name()
    border = palette.color(QPalette.Mid).name()
    accent = palette.color(QPalette.Highlight).name()
    accent_text = palette.color(QPalette.HighlightedText).name()
    dialog.setStyleSheet(f"""
        QDialog#hlatDialog {{ background: {window}; }}
        QLabel#dialogSubtitle, QLabel#fieldHint {{ color: {muted}; }}
        QTabWidget::pane {{ border: 1px solid {border}; background: {base}; }}
        QTabBar::tab {{ padding: 7px 14px; min-width: 120px; }}
        QTabBar::tab:selected {{ border-bottom: 2px solid {accent}; }}
        QWidget#inputBody {{ background: {base}; }}
        QGroupBox#inputGroup {{ border: 1px solid {border}; border-radius: 3px;
            margin-top: 9px; padding: 12px 10px 10px; }}
        QGroupBox#inputGroup::title {{ subcontrol-origin: margin; left: 10px;
            padding: 0 5px; color: {text}; }}
        QPushButton#primary {{ background: {accent}; color: {accent_text};
            border: 1px solid {accent}; border-radius: 3px; padding: 7px 14px;
            font-weight: 600; }}
        QPushButton#primary:disabled {{ background: {window}; color: {muted};
            border-color: {border}; }}
        QPushButton#primary:focus {{ border: 2px solid {text}; padding: 6px 13px; }}
        QLabel#resultSummary {{ padding: 9px 0; font-size: 12pt; font-weight: 600; }}
        QToolButton#logToggle {{ border: none; padding: 4px 0; text-align: left; }}
        QTextEdit#processingLog {{ border: 1px solid {border}; }}
    """)
