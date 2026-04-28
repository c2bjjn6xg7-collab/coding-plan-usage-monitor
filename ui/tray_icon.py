"""
coding-plan-usage-monitor/ui/tray_icon.py
System tray icon with context menu and status indicators.
"""

from PySide6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PySide6.QtCore import Signal, QObject
from PySide6.QtGui import QIcon, QPixmap, QColor, QPainter, QFont, QAction


class TrayIconSignals(QObject):
    clicked = Signal()
    refresh_requested = Signal()
    settings_requested = Signal()
    quit_requested = Signal()


class TrayIcon(QSystemTrayIcon):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.signals = TrayIconSignals()
        self._current_alert = "green"  # 'green' | 'orange' | 'red' | 'gray'

        self.setIcon(self._build_icon("green"))
        self.setToolTip("CodingPlan Usage Monitor")

        # Context menu (right-click)
        self.menu = QMenu()
        self.action_refresh = QAction("刷新", self)
        self.action_settings = QAction("设置", self)
        self.action_quit = QAction("退出", self)

        self.action_refresh.triggered.connect(self.signals.refresh_requested.emit)
        self.action_settings.triggered.connect(self.signals.settings_requested.emit)
        self.action_quit.triggered.connect(self.signals.quit_requested.emit)

        self.menu.addAction(self.action_refresh)
        self.menu.addAction(self.action_settings)
        self.menu.addSeparator()
        self.menu.addAction(self.action_quit)
        self.setContextMenu(self.menu)

        # Left-click handling
        self.activated.connect(self._on_activated)

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.signals.clicked.emit()

    def update_status(self, alert_level: str):
        """Update tray icon color based on the most critical platform alert."""
        if alert_level == self._current_alert:
            return
        self._current_alert = alert_level
        self.setIcon(self._build_icon(alert_level))

    def _build_icon(self, level: str) -> QIcon:
        """Build a simple colored circle icon."""
        size = 64
        pixmap = QPixmap(size, size)
        pixmap.fill(QColor("transparent"))

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        color_map = {
            "green": QColor("#30D158"),
            "orange": QColor("#FF9F0A"),
            "red": QColor("#FF375F"),
            "gray": QColor("#8E8E93"),
        }
        color = color_map.get(level, color_map["gray"])

        painter.setBrush(color)
        painter.setPen(color)
        painter.drawEllipse(4, 4, size - 8, size - 8)

        # Draw a small dot pattern for visual interest
        painter.setBrush(QColor("white"))
        painter.setPen(QColor("white"))
        painter.drawEllipse(size // 2 - 4, size // 2 - 4, 8, 8)

        painter.end()
        return QIcon(pixmap)
