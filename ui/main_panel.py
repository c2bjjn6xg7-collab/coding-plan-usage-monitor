"""
coding-plan-usage-monitor/ui/main_panel.py
Main popup panel showing platform usage overview.
Supports drag, resize, and auto-sizing based on content.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QPoint, QRect
from PySide6.QtGui import QFont, QCursor

from core.usage_tracker import PlatformUsage
from ui.platform_card import PlatformCard


class MainPanel(QWidget):
    refresh_requested = Signal()
    settings_requested = Signal()

    # Resize handle size
    RESIZE_HANDLE = 20

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # Size constraints - allow resize within range
        self.setMinimumSize(280, 180)
        self.setMaximumWidth(520)
        self.setMaximumHeight(800)
        
        # 用于拖动窗口
        self._drag_pos = QPoint()
        self._resizing = False
        self._resize_start_pos = QPoint()
        self._resize_start_geo = QRect()

        self._build_ui()
        self._cards: dict[str, PlatformCard] = {}

    # -- Mouse events for drag and resize --------------------------

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            # Check if clicking on resize handle (bottom-right corner)
            if self._in_resize_handle(pos):
                self._resizing = True
                self._resize_start_pos = event.globalPosition().toPoint()
                self._resize_start_geo = self.geometry()
            else:
                # Drag from anywhere except buttons
                self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        
        # Update cursor when hovering resize handle
        if self._in_resize_handle(pos) and not self._resizing:
            self.setCursor(QCursor(Qt.CursorShape.SizeFDiagCursor))
        elif not self._resizing:
            self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        
        if self._resizing:
            # Resize from bottom-right
            delta = event.globalPosition().toPoint() - self._resize_start_pos
            new_w = max(self.minimumWidth(), min(self.maximumWidth(), 
                        self._resize_start_geo.width() + delta.x()))
            new_h = max(self.minimumHeight(), min(self.maximumHeight(), 
                        self._resize_start_geo.height() + delta.y()))
            self.resize(new_w, new_h)
        elif not self._drag_pos.isNull():
            self.move(event.globalPosition().toPoint() - self._drag_pos)
        
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = QPoint()
        self._resizing = False
        self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        super().mouseReleaseEvent(event)

    def _in_resize_handle(self, pos: QPoint) -> bool:
        """Check if position is in the bottom-right resize handle."""
        return (pos.x() >= self.width() - self.RESIZE_HANDLE and
                pos.y() >= self.height() - self.RESIZE_HANDLE)

    def _build_ui(self):
        # Main container with rounded corners
        self.container = QFrame(self)
        self.container.setObjectName("mainContainer")
        self.container.setStyleSheet(
            """
            #mainContainer {
                background-color: #1C1C1E;
                border-radius: 12px;
                border: 1px solid #2C2C2E;
            }
            QLabel { color: #FFFFFF; }
            QPushButton {
                background-color: transparent;
                border: none;
                color: #FFFFFF;
                font-size: 13px;
                border-radius: 6px;
                padding: 2px;
            }
            QPushButton:hover {
                color: #0A84FF;
                background-color: rgba(10, 132, 255, 0.15);
            }
            QPushButton:pressed {
                color: #0051D5;
                background-color: rgba(10, 132, 255, 0.30);
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.container)

        container_layout = QVBoxLayout(self.container)
        container_layout.setContentsMargins(12, 10, 12, 10)
        container_layout.setSpacing(8)

        # -- Header ----------------------------------------------
        header = QHBoxLayout()
        header.setSpacing(8)

        self.title_label = QLabel("CodingPlan Monitor")
        self.title_label.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        header.addWidget(self.title_label)
        header.addStretch()

        self.btn_refresh = QPushButton("↻")
        self.btn_refresh.setToolTip("刷新")
        self.btn_refresh.setFixedSize(28, 28)
        self.btn_refresh.setFont(QFont("Segoe UI", 14))
        self.btn_refresh.clicked.connect(self.refresh_requested.emit)
        header.addWidget(self.btn_refresh)

        self.btn_minimize = QPushButton("─")
        self.btn_minimize.setToolTip("最小化")
        self.btn_minimize.setFixedSize(28, 28)
        self.btn_minimize.setFont(QFont("Segoe UI", 14))
        self.btn_minimize.clicked.connect(self.showMinimized)
        header.addWidget(self.btn_minimize)

        self.btn_settings = QPushButton("⚙")
        self.btn_settings.setToolTip("设置")
        self.btn_settings.setFixedSize(28, 28)
        self.btn_settings.setFont(QFont("Segoe UI", 14))
        self.btn_settings.clicked.connect(self.settings_requested.emit)
        header.addWidget(self.btn_settings)

        self.btn_close = QPushButton("✕")
        self.btn_close.setToolTip("关闭")
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setFont(QFont("Segoe UI", 14))
        self.btn_close.clicked.connect(self.hide)
        header.addWidget(self.btn_close)

        container_layout.addLayout(header)

        # -- Scroll area for platform cards ----------------------
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("background: transparent; border: none;")

        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setContentsMargins(0, 0, 0, 0)
        self.scroll_layout.setSpacing(8)
        self.scroll_layout.addStretch()

        self.scroll.setWidget(self.scroll_content)
        container_layout.addWidget(self.scroll)

        # -- Status bar ------------------------------------------
        self.status_label = QLabel("Proxy running")
        self.status_label.setStyleSheet("color: #8E8E93; font-size: 10px;")
        container_layout.addWidget(self.status_label)

    def update_data(self, usages: list[PlatformUsage]):
        """Refresh the panel with new usage data."""
        # Remove old cards that are no longer present
        current_ids = {u.platform_id for u in usages}
        for pid in list(self._cards.keys()):
            if pid not in current_ids:
                card = self._cards.pop(pid)
                self.scroll_layout.removeWidget(card)
                card.deleteLater()

        # Update or create cards
        for i, usage in enumerate(usages):
            if usage.platform_id in self._cards:
                self._cards[usage.platform_id].update_usage(usage)
            else:
                card = PlatformCard(usage)
                # Insert before the stretch
                self.scroll_layout.insertWidget(self.scroll_layout.count() - 1, card)
                self._cards[usage.platform_id] = card

        if not usages:
            self.status_label.setText("暂无数据，请在设置中添加平台")
        else:
            self.status_label.setText(f"已加载 {len(usages)} 个平台")

        # Auto-adjust height based on content
        self._adjust_height()

    def _adjust_height(self):
        """Adjust window height based on content, within min/max bounds."""
        # Calculate preferred height
        card_count = len(self._cards)
        if card_count == 0:
            preferred_h = 200
        else:
            # Estimate: header ~50 + each card ~250 + status ~30 + margins
            preferred_h = 50 + card_count * 250 + 30 + 40
        
        # Clamp to bounds
        new_h = max(self.minimumHeight(), min(self.maximumHeight(), preferred_h))
        
        # Only adjust if significant change
        if abs(self.height() - new_h) > 20:
            self.resize(self.width(), new_h)

    def set_proxy_status(self, running: bool, port: int):
        if running:
            self.status_label.setText(f"代理运行中 - 端口 {port}")
        else:
            self.status_label.setText("代理已停止")

    def show_near_tray(self, tray_geometry):
        """Position the panel near the system tray icon."""
        screen = self.screen()
        screen_geo = screen.availableGeometry()
        panel_geo = self.geometry()

        # Default: show above tray icon
        x = tray_geometry.center().x() - panel_geo.width() // 2
        y = tray_geometry.top() - panel_geo.height() - 8

        # Adjust if going off-screen
        if x < screen_geo.left():
            x = screen_geo.left() + 8
        if x + panel_geo.width() > screen_geo.right():
            x = screen_geo.right() - panel_geo.width() - 8
        if y < screen_geo.top():
            y = tray_geometry.bottom() + 8

        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
