"""
coding-plan-usage-monitor/ui/settings_dialog.py
Settings dialog with platform management, proxy config, manual calibration, and data export.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QComboBox, QTabWidget, QWidget, QFormLayout, QSpinBox, QCheckBox,
    QMessageBox, QGroupBox, QListWidget, QListWidgetItem, QTextEdit,
    QFileDialog, QTableWidget, QTableWidgetItem, QHeaderView, QScrollArea,
    QFrame
)
from PySide6.QtCore import Qt, Signal

from core.config_store import ConfigStore, PlatformConfig
from core.database import Database
from core.usage_tracker import UsageTracker


class SettingsDialog(QDialog):
    platforms_changed = Signal()

    def __init__(self, proxy_server=None, parent=None):
        super().__init__(parent)
        self.proxy_server = proxy_server
        self.config = ConfigStore()
        self.db = Database()
        self.tracker = UsageTracker(self.db)

        self.setWindowTitle("CodingPlan Monitor — 设置")
        self.setMinimumSize(640, 700)
        self.resize(700, 850)
        self.setStyleSheet(
            """
            QDialog { background-color: #1C1C1E; }
            QLabel { color: #FFFFFF; }
            QLineEdit, QComboBox, QSpinBox, QTextEdit {
                background-color: #2C2C2E;
                color: #FFFFFF;
                border: 2px solid #6A6A6C;
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 14px;
            }
            QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus {
                border: 2px solid #0A84FF;
                background-color: #3A3A3E;
            }
            QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QTextEdit:disabled {
                background-color: #2C2C2E;
                color: #8E8E93;
                border: 2px solid #3A3A3C;
            }
            QSpinBox::up-button, QSpinBox::down-button {
                background-color: #3A3A3C;
                border: none;
                width: 20px;
            }
            QSpinBox::up-button:hover, QSpinBox::down-button:hover {
                background-color: #0A84FF;
            }
            QSpinBox::up-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-bottom: 6px solid #FFFFFF;
            }
            QSpinBox::down-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 6px solid #FFFFFF;
            }
            QPushButton {
                background-color: #0A84FF;
                color: #FFFFFF;
                border: none;
                border-radius: 4px;
                padding: 6px 12px;
            }
            QPushButton:hover { background-color: #007AFF; }
            QPushButton:pressed { background-color: #0051D5; }
            QPushButton#danger {
                background-color: #FF375F;
            }
            QPushButton#danger:hover { background-color: #D6304F; }
            QGroupBox {
                color: #FFFFFF;
                border: 1px solid #3A3A3C;
                border-radius: 6px;
                margin-top: 8px;
                padding-top: 8px;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 8px; }
            QListWidget {
                background-color: #2C2C2E;
                color: #FFFFFF;
                border: 2px solid #0A84FF;
                border-radius: 8px;
                padding: 4px;
                font-size: 13px;
            }
            QListWidget::item {
                padding: 8px 12px;
                border-radius: 6px;
                margin: 2px 0;
            }
            QListWidget::item:selected {
                background-color: #0A84FF;
                color: #FFFFFF;
            }
            QListWidget::item:hover {
                background-color: #3A3A3C;
            }
            QTabWidget::pane { border: 1px solid #3A3A3C; }
            QTabBar::tab {
                background-color: #2C2C2E;
                color: #8E8E93;
                padding: 6px 14px;
            }
            QTabBar::tab:selected {
                background-color: #1C1C1E;
                color: #FFFFFF;
            }
            QTableWidget {
                background-color: #2C2C2E;
                color: #FFFFFF;
                border: 1px solid #3A3A3C;
                gridline-color: #3A3A3C;
            }
            QTableWidget::item { padding: 4px; }
            QHeaderView::section {
                background-color: #3A3A3C;
                color: #FFFFFF;
                padding: 4px;
            }
            /* 开关样式复选框 */
            QCheckBox::indicator {
                width: 36px;
                height: 20px;
                border-radius: 10px;
                border: none;
                background-color: #3A3A3C;
            }
            QCheckBox::indicator:checked {
                background-color: #30D158;
            }
            QCheckBox::indicator:unchecked {
                background-color: #3A3A3C;
            }
            QCheckBox::indicator:checked:hover {
                background-color: #28a745;
            }
            QCheckBox::indicator:unchecked:hover {
                background-color: #48484A;
            }
            QCheckBox {
                spacing: 4px;
                color: #FFFFFF;
            }
            QCheckBox:checked {
                color: #30D158;
                font-weight: bold;
            }
            """
        )

        self._build_ui()
        self._load_platforms_list()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        self.tabs = QTabWidget()

        # ── Tab 1: Platform Management ───────────────────────────
        self.tab_platforms = QWidget()
        self._build_platforms_tab()
        self.tabs.addTab(self.tab_platforms, "平台管理")

        # ── Tab 2: Proxy Settings ────────────────────────────────
        self.tab_proxy = QWidget()
        self._build_proxy_tab()
        self.tabs.addTab(self.tab_proxy, "代理设置")

        # ── Tab 3: Manual Calibration ────────────────────────────
        self.tab_calibration = QWidget()
        self._build_calibration_tab()
        self.tabs.addTab(self.tab_calibration, "手动补录")

        # ── Tab 4: Data Management ───────────────────────────────
        self.tab_data = QWidget()
        self._build_data_tab()
        self.tabs.addTab(self.tab_data, "数据管理")

        layout.addWidget(self.tabs)

        # ── Bottom buttons ───────────────────────────────────────
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.btn_done = QPushButton("完成")
        self.btn_done.setDefault(True)
        self.btn_done.clicked.connect(self.accept)
        btn_layout.addWidget(self.btn_done)
        layout.addLayout(btn_layout)

    # ──────────────────────────────────────────────────────────────
    # Tab 1: Platforms
    # ──────────────────────────────────────────────────────────────

    def _build_platforms_tab(self):
        layout = QHBoxLayout(self.tab_platforms)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(12)

        # Left: list with title
        left = QVBoxLayout()
        left.setSpacing(8)
        
        # 平台列表标题
        list_title = QLabel("已添加平台")
        list_title.setStyleSheet("""
            QLabel {
                color: #0A84FF;
                font-size: 14px;
                font-weight: bold;
                padding: 4px 0;
            }
        """)
        left.addWidget(list_title)
        
        self.lst_platforms = QListWidget()
        self.lst_platforms.setMinimumWidth(180)
        self.lst_platforms.currentRowChanged.connect(self._on_platform_selected)
        left.addWidget(self.lst_platforms, 1)

        btn_row = QHBoxLayout()
        self.btn_add_platform = QPushButton("+ 添加")
        self.btn_add_platform.clicked.connect(self._add_platform)
        self.btn_del_platform = QPushButton("- 删除")
        self.btn_del_platform.setObjectName("danger")
        self.btn_del_platform.clicked.connect(self._delete_platform)
        btn_row.addWidget(self.btn_add_platform)
        btn_row.addWidget(self.btn_del_platform)
        left.addLayout(btn_row)
        layout.addLayout(left)

        # Right: editor form inside scroll area
        right = QVBoxLayout()
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent; border: none;")
        
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(10)
        
        self.grp_editor = QGroupBox("平台配置")
        form = QFormLayout(self.grp_editor)
        form.setSpacing(8)

        self.edt_plat_name = QLineEdit()
        form.addRow("名称:", self.edt_plat_name)

        self.cmb_plat_type = QComboBox()
        self.cmb_plat_type.addItems(["volcengine", "qianfan", "jdcloud", "codebuddy"])
        form.addRow("类型:", self.cmb_plat_type)

        self.edt_plat_url = QLineEdit()
        self.edt_plat_url.setPlaceholderText("https://...")
        form.addRow("Base URL:", self.edt_plat_url)

        self.edt_plat_key = QLineEdit()
        self.edt_plat_key.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("API Key:", self.edt_plat_key)

        self.chk_enabled = QCheckBox("启用")
        self.chk_enabled.setChecked(True)
        form.addRow("", self.chk_enabled)

        # Limits - 三种周期限额
        limits_box = QGroupBox("限额设置（可同时设置多种周期）")
        limits_layout = QVBoxLayout(limits_box)
        limits_layout.setSpacing(12)

        # 5小时限额
        group_5h = QGroupBox("5小时周期")
        group_5h.setStyleSheet("""
            QGroupBox {
                background-color: #2C2C2E;
                border: 1px solid #3A3A3C;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 12px;
                padding-left: 8px;
                padding-right: 8px;
                padding-bottom: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 4px;
                color: #FFFFFF;
            }
        """)
        layout_5h = QFormLayout(group_5h)
        layout_5h.setSpacing(8)
        
        # Token 限额行
        token_5h_row = QHBoxLayout()
        self.chk_5h_token = QCheckBox("启用")
        self.chk_5h_token.setMinimumWidth(80)
        self.spin_5h_token = QSpinBox()
        self.spin_5h_token.setRange(1, 999_999_999)
        self.spin_5h_token.setValue(1_000_000)
        self.spin_5h_token.setGroupSeparatorShown(True)
        self.spin_5h_token.setEnabled(False)
        self.chk_5h_token.toggled.connect(self.spin_5h_token.setEnabled)
        token_5h_row.addWidget(QLabel("Token:"))
        token_5h_row.addStretch()
        token_5h_row.addWidget(self.chk_5h_token)
        token_5h_row.addWidget(self.spin_5h_token)
        layout_5h.addRow(token_5h_row)
        
        # 请求数限额行
        req_5h_row = QHBoxLayout()
        self.chk_5h_request = QCheckBox("启用")
        self.chk_5h_request.setMinimumWidth(80)
        self.spin_5h_request = QSpinBox()
        self.spin_5h_request.setRange(1, 999_999_999)
        self.spin_5h_request.setValue(1_000)
        self.spin_5h_request.setGroupSeparatorShown(True)
        self.spin_5h_request.setEnabled(False)
        self.chk_5h_request.toggled.connect(self.spin_5h_request.setEnabled)
        req_5h_row.addWidget(QLabel("请求:"))
        req_5h_row.addStretch()
        req_5h_row.addWidget(self.chk_5h_request)
        req_5h_row.addWidget(self.spin_5h_request)
        layout_5h.addRow(req_5h_row)
        
        limits_layout.addWidget(group_5h)

        # 周限额
        group_weekly = QGroupBox("周周期")
        group_weekly.setStyleSheet("""
            QGroupBox {
                background-color: #2C2C2E;
                border: 1px solid #3A3A3C;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 12px;
                padding-left: 8px;
                padding-right: 8px;
                padding-bottom: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 4px;
                color: #FFFFFF;
            }
        """)
        layout_weekly = QFormLayout(group_weekly)
        layout_weekly.setSpacing(8)
        
        token_weekly_row = QHBoxLayout()
        self.chk_weekly_token = QCheckBox("启用")
        self.chk_weekly_token.setMinimumWidth(80)
        self.spin_weekly_token = QSpinBox()
        self.spin_weekly_token.setRange(1, 999_999_999)
        self.spin_weekly_token.setValue(5_000_000)
        self.spin_weekly_token.setGroupSeparatorShown(True)
        self.spin_weekly_token.setEnabled(False)
        self.chk_weekly_token.toggled.connect(self.spin_weekly_token.setEnabled)
        token_weekly_row.addWidget(QLabel("Token:"))
        token_weekly_row.addStretch()
        token_weekly_row.addWidget(self.chk_weekly_token)
        token_weekly_row.addWidget(self.spin_weekly_token)
        layout_weekly.addRow(token_weekly_row)
        
        req_weekly_row = QHBoxLayout()
        self.chk_weekly_request = QCheckBox("启用")
        self.chk_weekly_request.setMinimumWidth(80)
        self.spin_weekly_request = QSpinBox()
        self.spin_weekly_request.setRange(1, 999_999_999)
        self.spin_weekly_request.setValue(10_000)
        self.spin_weekly_request.setGroupSeparatorShown(True)
        self.spin_weekly_request.setEnabled(False)
        self.chk_weekly_request.toggled.connect(self.spin_weekly_request.setEnabled)
        req_weekly_row.addWidget(QLabel("请求:"))
        req_weekly_row.addStretch()
        req_weekly_row.addWidget(self.chk_weekly_request)
        req_weekly_row.addWidget(self.spin_weekly_request)
        layout_weekly.addRow(req_weekly_row)
        
        # 周起始日
        weekly_start_row = QHBoxLayout()
        self.cmb_weekly_start = QComboBox()
        self.cmb_weekly_start.addItems(["周一", "周二", "周三", "周四", "周五", "周六", "周日"])
        self.cmb_weekly_start.setCurrentIndex(0)
        weekly_start_row.addWidget(QLabel("起始日:"))
        weekly_start_row.addStretch()
        weekly_start_row.addWidget(self.cmb_weekly_start)
        layout_weekly.addRow(weekly_start_row)
        
        # 周初始用量百分比
        weekly_init_row = QHBoxLayout()
        self.spin_weekly_init = QSpinBox()
        self.spin_weekly_init.setRange(0, 100)
        self.spin_weekly_init.setValue(0)
        self.spin_weekly_init.setSuffix("%")
        weekly_init_row.addWidget(QLabel("初始用量:"))
        weekly_init_row.addStretch()
        weekly_init_row.addWidget(self.spin_weekly_init)
        layout_weekly.addRow(weekly_init_row)
        
        limits_layout.addWidget(group_weekly)

        # 月限额
        group_monthly = QGroupBox("月周期")
        group_monthly.setStyleSheet("""
            QGroupBox {
                background-color: #2C2C2E;
                border: 1px solid #3A3A3C;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 12px;
                padding-left: 8px;
                padding-right: 8px;
                padding-bottom: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 4px;
                color: #FFFFFF;
            }
        """)
        layout_monthly = QFormLayout(group_monthly)
        layout_monthly.setSpacing(8)
        
        token_monthly_row = QHBoxLayout()
        self.chk_monthly_token = QCheckBox("启用")
        self.chk_monthly_token.setMinimumWidth(80)
        self.spin_monthly_token = QSpinBox()
        self.spin_monthly_token.setRange(1, 999_999_999)
        self.spin_monthly_token.setValue(20_000_000)
        self.spin_monthly_token.setGroupSeparatorShown(True)
        self.spin_monthly_token.setEnabled(False)
        self.chk_monthly_token.toggled.connect(self.spin_monthly_token.setEnabled)
        token_monthly_row.addWidget(QLabel("Token:"))
        token_monthly_row.addStretch()
        token_monthly_row.addWidget(self.chk_monthly_token)
        token_monthly_row.addWidget(self.spin_monthly_token)
        layout_monthly.addRow(token_monthly_row)
        
        req_monthly_row = QHBoxLayout()
        self.chk_monthly_request = QCheckBox("启用")
        self.chk_monthly_request.setMinimumWidth(80)
        self.spin_monthly_request = QSpinBox()
        self.spin_monthly_request.setRange(1, 999_999_999)
        self.spin_monthly_request.setValue(50_000)
        self.spin_monthly_request.setGroupSeparatorShown(True)
        self.spin_monthly_request.setEnabled(False)
        self.chk_monthly_request.toggled.connect(self.spin_monthly_request.setEnabled)
        req_monthly_row.addWidget(QLabel("请求:"))
        req_monthly_row.addStretch()
        req_monthly_row.addWidget(self.chk_monthly_request)
        req_monthly_row.addWidget(self.spin_monthly_request)
        layout_monthly.addRow(req_monthly_row)
        
        # 月起始日
        monthly_start_row = QHBoxLayout()
        self.spin_monthly_start = QSpinBox()
        self.spin_monthly_start.setRange(1, 28)
        self.spin_monthly_start.setValue(1)
        monthly_start_row.addWidget(QLabel("起始日:"))
        monthly_start_row.addStretch()
        monthly_start_row.addWidget(QLabel("每月"))
        monthly_start_row.addWidget(self.spin_monthly_start)
        monthly_start_row.addWidget(QLabel("号"))
        layout_monthly.addRow(monthly_start_row)
        
        # 月初始用量百分比
        monthly_init_row = QHBoxLayout()
        self.spin_monthly_init = QSpinBox()
        self.spin_monthly_init.setRange(0, 100)
        self.spin_monthly_init.setValue(0)
        self.spin_monthly_init.setSuffix("%")
        monthly_init_row.addWidget(QLabel("初始用量:"))
        monthly_init_row.addStretch()
        monthly_init_row.addWidget(self.spin_monthly_init)
        layout_monthly.addRow(monthly_init_row)
        
        limits_layout.addWidget(group_monthly)

        form.addRow(limits_box)

        self.btn_save_plat = QPushButton("保存")
        self.btn_save_plat.clicked.connect(self._save_platform)
        form.addRow("", self.btn_save_plat)

        scroll_layout.addWidget(self.grp_editor)
        scroll.setWidget(scroll_content)
        right.addWidget(scroll)
        layout.addLayout(right, 1)

        self._current_platform_id: str = ""

    def _load_platforms_list(self):
        self.lst_platforms.clear()
        for p in self.config.get_all_platforms():
            item = QListWidgetItem(f"{p.name} ({p.platform_type})")
            item.setData(Qt.ItemDataRole.UserRole, p.id)
            self.lst_platforms.addItem(item)

    def _on_platform_selected(self, row: int):
        if row < 0:
            self._current_platform_id = ""
            return
        item = self.lst_platforms.item(row)
        pid = item.data(Qt.ItemDataRole.UserRole)
        cfg = self.config.get_platform(pid)
        if not cfg:
            return
        self._current_platform_id = pid
        self.edt_plat_name.setText(cfg.name)
        self.cmb_plat_type.setCurrentText(cfg.platform_type)
        self.edt_plat_url.setText(cfg.base_url)
        self.edt_plat_key.setText(cfg.api_key)
        self.chk_enabled.setChecked(cfg.is_enabled)
        
        # 5小时限额
        self.chk_5h_token.setChecked(cfg.limit_5h_token is not None)
        self.spin_5h_token.setValue(cfg.limit_5h_token or 1_000_000)
        self.chk_5h_request.setChecked(cfg.limit_5h_request is not None)
        self.spin_5h_request.setValue(cfg.limit_5h_request or 1_000)
        
        # 周限额
        self.chk_weekly_token.setChecked(cfg.limit_weekly_token is not None)
        self.spin_weekly_token.setValue(cfg.limit_weekly_token or 5_000_000)
        self.chk_weekly_request.setChecked(cfg.limit_weekly_request is not None)
        self.spin_weekly_request.setValue(cfg.limit_weekly_request or 10_000)
        self.cmb_weekly_start.setCurrentIndex(cfg.weekly_start_day or 0)
        self.spin_weekly_init.setValue(int(cfg.initial_weekly_percent or 0))
        
        # 月限额
        self.chk_monthly_token.setChecked(cfg.limit_monthly_token is not None)
        self.spin_monthly_token.setValue(cfg.limit_monthly_token or 20_000_000)
        self.chk_monthly_request.setChecked(cfg.limit_monthly_request is not None)
        self.spin_monthly_request.setValue(cfg.limit_monthly_request or 50_000)
        self.spin_monthly_start.setValue(cfg.monthly_start_day or 1)
        self.spin_monthly_init.setValue(int(cfg.initial_monthly_percent or 0))

    def _add_platform(self):
        self.lst_platforms.clearSelection()
        self._current_platform_id = ""
        self.edt_plat_name.clear()
        self.cmb_plat_type.setCurrentIndex(0)
        self.edt_plat_url.clear()
        self.edt_plat_key.clear()
        self.chk_enabled.setChecked(True)
        
        self.chk_5h_token.setChecked(False)
        self.chk_5h_request.setChecked(False)
        self.chk_weekly_token.setChecked(False)
        self.chk_weekly_request.setChecked(False)
        self.chk_monthly_token.setChecked(False)
        self.chk_monthly_request.setChecked(False)
        self.cmb_weekly_start.setCurrentIndex(0)
        self.spin_monthly_start.setValue(1)
        self.spin_weekly_init.setValue(0)
        self.spin_monthly_init.setValue(0)

    def _save_platform(self):
        name = self.edt_plat_name.text().strip()
        if not name:
            QMessageBox.warning(self, "警告", "请输入平台名称")
            return
        base_url = self.edt_plat_url.text().strip()
        if not base_url:
            QMessageBox.warning(self, "警告", "请输入 Base URL")
            return

        cfg = PlatformConfig(
            id=self._current_platform_id or "",
            name=name,
            platform_type=self.cmb_plat_type.currentText(),
            base_url=base_url,
            api_key=self.edt_plat_key.text(),
            is_enabled=self.chk_enabled.isChecked(),
            limit_5h_token=self.spin_5h_token.value() if self.chk_5h_token.isChecked() else None,
            limit_5h_request=self.spin_5h_request.value() if self.chk_5h_request.isChecked() else None,
            limit_weekly_token=self.spin_weekly_token.value() if self.chk_weekly_token.isChecked() else None,
            limit_weekly_request=self.spin_weekly_request.value() if self.chk_weekly_request.isChecked() else None,
            limit_monthly_token=self.spin_monthly_token.value() if self.chk_monthly_token.isChecked() else None,
            limit_monthly_request=self.spin_monthly_request.value() if self.chk_monthly_request.isChecked() else None,
            weekly_start_day=self.cmb_weekly_start.currentIndex(),
            monthly_start_day=self.spin_monthly_start.value(),
            initial_weekly_percent=self.spin_weekly_init.value() if self.chk_weekly_token.isChecked() or self.chk_weekly_request.isChecked() else None,
            initial_monthly_percent=self.spin_monthly_init.value() if self.chk_monthly_token.isChecked() or self.chk_monthly_request.isChecked() else None,
        )

        if self._current_platform_id:
            self.config.update_platform(cfg)
        else:
            self.config.add_platform(cfg)

        self._load_platforms_list()
        self.platforms_changed.emit()
        QMessageBox.information(self, "成功", "平台已保存")

    def _delete_platform(self):
        row = self.lst_platforms.currentRow()
        if row < 0:
            return
        item = self.lst_platforms.item(row)
        pid = item.data(Qt.ItemDataRole.UserRole)
        reply = QMessageBox.question(self, "确认", "确定删除这个平台？")
        if reply == QMessageBox.StandardButton.Yes:
            self.config.delete_platform(pid)
            self._load_platforms_list()
            self.platforms_changed.emit()

    # ──────────────────────────────────────────────────────────────
    # Tab 2: Proxy
    # ──────────────────────────────────────────────────────────────

    def _build_proxy_tab(self):
        layout = QVBoxLayout(self.tab_proxy)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        status_box = QGroupBox("代理状态")
        status_layout = QFormLayout(status_box)

        self.lbl_proxy_status = QLabel("未启动")
        status_layout.addRow("状态:", self.lbl_proxy_status)

        self.lbl_proxy_port = QLabel("18080")
        status_layout.addRow("端口:", self.lbl_proxy_port)

        self.btn_toggle_proxy = QPushButton("启动代理")
        self.btn_toggle_proxy.clicked.connect(self._toggle_proxy)
        status_layout.addRow("", self.btn_toggle_proxy)

        layout.addWidget(status_box)

        urls_box = QGroupBox("代理 URL 模板 (复制到 IDE 设置)")
        urls_layout = QVBoxLayout(urls_box)

        self.txt_urls = QTextEdit()
        self.txt_urls.setReadOnly(True)
        self.txt_urls.setMaximumHeight(120)
        urls_layout.addWidget(self.txt_urls)

        layout.addWidget(urls_box)
        layout.addStretch()

        self._refresh_proxy_tab()

    def _refresh_proxy_tab(self):
        if self.proxy_server and self.proxy_server.is_running():
            self.lbl_proxy_status.setText("运行中")
            self.lbl_proxy_status.setStyleSheet("color: #30D158;")
            self.lbl_proxy_port.setText(str(self.proxy_server.actual_port))
            self.btn_toggle_proxy.setText("停止代理")
        else:
            self.lbl_proxy_status.setText("已停止")
            self.lbl_proxy_status.setStyleSheet("color: #FF375F;")
            self.lbl_proxy_port.setText(str(self.proxy_server.actual_port if self.proxy_server else 18080))
            self.btn_toggle_proxy.setText("启动代理")

        # Build URL templates — include base_url path so user knows the full proxy URL
        port = self.proxy_server.actual_port if self.proxy_server else 18080
        lines = []
        for cfg in self.config.get_all_platforms():
            prefix = cfg.platform_type
            from urllib.parse import urlparse
            parsed = urlparse(cfg.base_url)
            path = parsed.path.rstrip("/")
            url = f"http://127.0.0.1:{port}/{prefix}{path}"
            lines.append(f"{cfg.name} ({cfg.platform_type}):\n  {url}")
        self.txt_urls.setPlainText("\n\n".join(lines) if lines else "请先添加平台")

    def _toggle_proxy(self):
        if not self.proxy_server:
            QMessageBox.warning(self, "警告", "代理服务器未初始化")
            return
        if self.proxy_server.is_running():
            # Need async stop — handled in app.py
            QMessageBox.information(self, "提示", "请在主界面停止代理")
        else:
            QMessageBox.information(self, "提示", "请在主界面启动代理")

    # ──────────────────────────────────────────────────────────────
    # Tab 3: Calibration
    # ──────────────────────────────────────────────────────────────

    def _build_calibration_tab(self):
        layout = QVBoxLayout(self.tab_calibration)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        # ── 平台选择 ──
        platform_row = QHBoxLayout()
        platform_row.addWidget(QLabel("平台:"))
        self.cmb_cal_platform = QComboBox()
        self.cmb_cal_platform.setMinimumWidth(200)
        self._refresh_cal_platforms()
        self.cmb_cal_platform.currentIndexChanged.connect(self._on_cal_platform_changed)
        platform_row.addWidget(self.cmb_cal_platform)
        platform_row.addStretch()
        layout.addLayout(platform_row)

        # ── 当前周期用量 ──
        usage_box = QGroupBox("当前周期用量")
        usage_box.setStyleSheet("""
            QGroupBox { color: #FFFFFF; border: 1px solid #3A3A3C; border-radius: 6px; margin-top: 8px; padding-top: 8px; }
            QGroupBox::title { subcontrol-origin: margin; left: 8px; }
            QLabel { color: #8E8E93; font-size: 12px; }
        """)
        usage_layout = QHBoxLayout(usage_box)
        self.lbl_cal_requests = QLabel("请求: -")
        self.lbl_cal_requests.setStyleSheet("color: #0A84FF; font-size: 16px; font-weight: bold;")
        self.lbl_cal_tokens = QLabel("Token: -")
        self.lbl_cal_tokens.setStyleSheet("color: #30D158; font-size: 16px; font-weight: bold;")
        usage_layout.addWidget(self.lbl_cal_requests)
        usage_layout.addStretch()
        usage_layout.addWidget(self.lbl_cal_tokens)
        layout.addWidget(usage_box)

        # ── 用量分析（计算每请求token数） ──
        analysis_box = QGroupBox("用量分析 - 计算每请求Token数")
        analysis_box.setStyleSheet("""
            QGroupBox { color: #FFFFFF; border: 1px solid #3A3A3C; border-radius: 6px; margin-top: 8px; padding-top: 8px; }
            QGroupBox::title { subcontrol-origin: margin; left: 8px; }
        """)
        analysis_layout = QFormLayout(analysis_box)
        analysis_layout.setSpacing(8)

        # 基准设定
        base_row = QHBoxLayout()
        self.spin_base_requests = QSpinBox()
        self.spin_base_requests.setRange(0, 999_999_999)
        self.spin_base_requests.setGroupSeparatorShown(True)
        self.spin_base_requests.setValue(0)
        base_row.addWidget(QLabel("基准请求数:"))
        base_row.addWidget(self.spin_base_requests)
        
        self.btn_set_base = QPushButton("设为基准")
        self.btn_set_base.setStyleSheet("background-color: #0A84FF;")
        self.btn_set_base.clicked.connect(self._set_analysis_base)
        base_row.addWidget(self.btn_set_base)
        analysis_layout.addRow(base_row)

        # 新增用量显示
        delta_row = QHBoxLayout()
        self.lbl_delta_requests = QLabel("新增请求: 0")
        self.lbl_delta_requests.setStyleSheet("color: #FFFFFF; font-size: 13px;")
        self.lbl_delta_tokens = QLabel("新增Token: 0")
        self.lbl_delta_tokens.setStyleSheet("color: #FFFFFF; font-size: 13px;")
        self.lbl_ratio = QLabel("每请求 ≈ -")
        self.lbl_ratio.setStyleSheet("color: #FF9F0A; font-size: 14px; font-weight: bold;")
        delta_row.addWidget(self.lbl_delta_requests)
        delta_row.addWidget(self.lbl_delta_tokens)
        delta_row.addStretch()
        delta_row.addWidget(self.lbl_ratio)
        analysis_layout.addRow(delta_row)

        # 刷新按钮
        refresh_row = QHBoxLayout()
        self.btn_refresh_analysis = QPushButton("刷新计算")
        self.btn_refresh_analysis.clicked.connect(self._refresh_analysis)
        refresh_row.addStretch()
        refresh_row.addWidget(self.btn_refresh_analysis)
        analysis_layout.addRow(refresh_row)

        layout.addWidget(analysis_box)

        # ── 重置用量 ──
        reset_box = QGroupBox("重置用量为指定值")
        reset_box.setStyleSheet("""
            QGroupBox { color: #FFFFFF; border: 1px solid #3A3A3C; border-radius: 6px; margin-top: 8px; padding-top: 8px; }
            QGroupBox::title { subcontrol-origin: margin; left: 8px; }
        """)
        reset_layout = QFormLayout(reset_box)
        
        reset_token_row = QHBoxLayout()
        self.spin_target_tokens = QSpinBox()
        self.spin_target_tokens.setRange(0, 999_999_999)
        self.spin_target_tokens.setGroupSeparatorShown(True)
        self.spin_target_tokens.setValue(0)
        reset_token_row.addWidget(QLabel("目标Token数:"))
        reset_token_row.addWidget(self.spin_target_tokens)
        
        self.btn_reset_tokens = QPushButton("重置Token")
        self.btn_reset_tokens.setStyleSheet("background-color: #FF375F;")
        self.btn_reset_tokens.clicked.connect(self._reset_tokens_to_target)
        reset_token_row.addWidget(self.btn_reset_tokens)
        reset_layout.addRow(reset_token_row)

        reset_req_row = QHBoxLayout()
        self.spin_target_requests = QSpinBox()
        self.spin_target_requests.setRange(0, 999_999_999)
        self.spin_target_requests.setGroupSeparatorShown(True)
        self.spin_target_requests.setValue(0)
        reset_req_row.addWidget(QLabel("目标请求数:"))
        reset_req_row.addWidget(self.spin_target_requests)
        
        self.btn_reset_requests = QPushButton("重置请求")
        self.btn_reset_requests.setStyleSheet("background-color: #FF375F;")
        self.btn_reset_requests.clicked.connect(self._reset_requests_to_target)
        reset_req_row.addWidget(self.btn_reset_requests)
        reset_layout.addRow(reset_req_row)
        
        layout.addWidget(reset_box)

        # ── 手动校准 ──
        cal_box = QGroupBox("手动校准")
        cal_box.setStyleSheet("""
            QGroupBox { color: #FFFFFF; border: 1px solid #3A3A3C; border-radius: 6px; margin-top: 8px; padding-top: 8px; }
            QGroupBox::title { subcontrol-origin: margin; left: 8px; }
        """)
        cal_layout = QFormLayout(cal_box)
        
        self.spin_cal_tokens = QSpinBox()
        self.spin_cal_tokens.setRange(-999_999_999, 999_999_999)
        self.spin_cal_tokens.setGroupSeparatorShown(True)
        cal_layout.addRow("Token 调整 (+增加/-减少):", self.spin_cal_tokens)

        self.spin_cal_requests = QSpinBox()
        self.spin_cal_requests.setRange(-999_999_999, 999_999_999)
        self.spin_cal_requests.setGroupSeparatorShown(True)
        cal_layout.addRow("请求数调整 (+增加/-减少):", self.spin_cal_requests)

        self.edt_cal_note = QLineEdit()
        self.edt_cal_note.setPlaceholderText("例如：手动校准")
        cal_layout.addRow("备注:", self.edt_cal_note)

        self.btn_apply_cal = QPushButton("应用校准")
        self.btn_apply_cal.clicked.connect(self._apply_calibration)
        cal_layout.addRow("", self.btn_apply_cal)
        
        layout.addWidget(cal_box)

        # Calibration history
        self.tbl_cal_history = QTableWidget()
        self.tbl_cal_history.setColumnCount(5)
        self.tbl_cal_history.setHorizontalHeaderLabels(["时间", "平台", "模型", "Token", "请求"])
        self.tbl_cal_history.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_cal_history.setMaximumHeight(120)
        layout.addWidget(QLabel("近期校准记录:"))
        layout.addWidget(self.tbl_cal_history)

        layout.addStretch()

    def _refresh_cal_platforms(self):
        self.cmb_cal_platform.clear()
        for p in self.config.get_all_platforms():
            self.cmb_cal_platform.addItem(f"{p.name} ({p.platform_type})", p.id)

    def _on_cal_platform_changed(self, idx: int):
        """Update usage display when platform selection changes."""
        if idx < 0:
            return
        platform_id = self.cmb_cal_platform.itemData(idx)
        self._refresh_analysis_display(platform_id)

    def _get_current_cycle_usage(self, platform_id: str) -> dict:
        """Get actual token/request usage in current monthly cycle."""
        from core.usage_tracker import UsageTracker
        tracker = UsageTracker(self.db)
        cfg = self.config.get_platform(platform_id)
        monthly_start = cfg.monthly_start_day if cfg else None
        start, end = tracker.get_cycle_boundaries("monthly", monthly_start_day=monthly_start)
        model_data = self.db.get_model_usage_in_range(platform_id, start, end)
        cal = self.db.get_calibration_sum(platform_id, start)

        total_tokens = 0
        total_requests = 0
        for stats in model_data.values():
            total_tokens += stats["total_tokens"]
            total_requests += stats["requests"]
        total_tokens += cal["tokens"]
        total_requests += cal["requests"]
        return {"tokens": max(0, total_tokens), "requests": max(0, total_requests)}

    def _refresh_analysis_display(self, platform_id: str):
        """Refresh the usage analysis display."""
        current = self._get_current_cycle_usage(platform_id)
        cfg = self.config.get_platform(platform_id)
        
        # Update current usage labels
        self.lbl_cal_requests.setText(f"请求: {current['requests']:,}")
        self.lbl_cal_tokens.setText(f"Token: {current['tokens']:,}")
        
        # Load base values
        base_req = cfg.analysis_base_requests if cfg else None
        base_tok = cfg.analysis_base_tokens if cfg else None
        
        if base_req is not None:
            self.spin_base_requests.setValue(base_req)
            delta_req = max(0, current['requests'] - base_req)
            delta_tok = max(0, current['tokens'] - (base_tok or 0))
            
            self.lbl_delta_requests.setText(f"新增请求: {delta_req:,}")
            self.lbl_delta_tokens.setText(f"新增Token: {delta_tok:,}")
            
            if delta_req > 0:
                ratio = delta_tok / delta_req
                self.lbl_ratio.setText(f"每请求 ≈ {ratio:,.0f} Token")
            else:
                self.lbl_ratio.setText("每请求 ≈ -")
        else:
            self.spin_base_requests.setValue(0)
            self.lbl_delta_requests.setText("新增请求: 0")
            self.lbl_delta_tokens.setText("新增Token: 0")
            self.lbl_ratio.setText("每请求 ≈ -")

    def _refresh_analysis(self):
        idx = self.cmb_cal_platform.currentIndex()
        if idx >= 0:
            self._refresh_analysis_display(self.cmb_cal_platform.itemData(idx))

    def _set_analysis_base(self):
        idx = self.cmb_cal_platform.currentIndex()
        if idx < 0:
            QMessageBox.warning(self, "警告", "请先选择一个平台")
            return
        platform_id = self.cmb_cal_platform.itemData(idx)
        base_req = self.spin_base_requests.value()
        
        current = self._get_current_cycle_usage(platform_id)
        
        # Update config
        cfg = self.config.get_platform(platform_id)
        if cfg:
            # Create updated config
            from core.config_store import PlatformConfig
            updated = PlatformConfig(
                id=cfg.id,
                name=cfg.name,
                platform_type=cfg.platform_type,
                base_url=cfg.base_url,
                api_key=cfg.api_key,
                is_enabled=cfg.is_enabled,
                limit_5h_token=cfg.limit_5h_token,
                limit_5h_request=cfg.limit_5h_request,
                limit_weekly_token=cfg.limit_weekly_token,
                limit_weekly_request=cfg.limit_weekly_request,
                limit_monthly_token=cfg.limit_monthly_token,
                limit_monthly_request=cfg.limit_monthly_request,
                weekly_start_day=cfg.weekly_start_day,
                monthly_start_day=cfg.monthly_start_day,
                initial_weekly_percent=cfg.initial_weekly_percent,
                initial_monthly_percent=cfg.initial_monthly_percent,
                analysis_base_requests=base_req,
                analysis_base_tokens=current["tokens"],
            )
            self.config.update_platform(updated)
            
            self._refresh_analysis_display(platform_id)
            QMessageBox.information(self, "成功", 
                f"基准已设定:\n"
                f"请求数: {base_req:,}\n"
                f"Token数: {current['tokens']:,}")

    def _reset_tokens_to_target(self):
        idx = self.cmb_cal_platform.currentIndex()
        if idx < 0:
            QMessageBox.warning(self, "警告", "请先选择一个平台")
            return
        platform_id = self.cmb_cal_platform.itemData(idx)
        target = self.spin_target_tokens.value()

        current = self._get_current_cycle_usage(platform_id)
        delta = target - current["tokens"]

        from core.database import CalibrationRecord
        from datetime import datetime
        record = CalibrationRecord(
            id=0,
            platform_id=platform_id,
            model_name=None,
            token_adjustment=delta,
            request_adjustment=0,
            note=f"重置Token为 {target}",
            timestamp=datetime.now().isoformat(),
        )
        self.db.add_calibration(record)
        
        # Refresh display
        self._refresh_analysis_display(platform_id)
        
        # Signal main app to refresh
        self.platforms_changed.emit()
        
        QMessageBox.information(self, "成功", 
            f"当前Token: {current['tokens']:,}\n"
            f"目标: {target:,}\n"
            f"校准: {'+' if delta >= 0 else ''}{delta:,}\n\n"
            f"主界面已同步更新")
        self._refresh_cal_history()

    def _reset_requests_to_target(self):
        idx = self.cmb_cal_platform.currentIndex()
        if idx < 0:
            QMessageBox.warning(self, "警告", "请先选择一个平台")
            return
        platform_id = self.cmb_cal_platform.itemData(idx)
        target = self.spin_target_requests.value()

        current = self._get_current_cycle_usage(platform_id)
        delta = target - current["requests"]

        from core.database import CalibrationRecord
        from datetime import datetime
        record = CalibrationRecord(
            id=0,
            platform_id=platform_id,
            model_name=None,
            token_adjustment=0,
            request_adjustment=delta,
            note=f"重置请求为 {target}",
            timestamp=datetime.now().isoformat(),
        )
        self.db.add_calibration(record)
        
        # Refresh display
        self._refresh_analysis_display(platform_id)
        
        # Signal main app to refresh
        self.platforms_changed.emit()
        
        QMessageBox.information(self, "成功", 
            f"当前请求: {current['requests']:,}\n"
            f"目标: {target:,}\n"
            f"校准: {'+' if delta >= 0 else ''}{delta:,}\n\n"
            f"主界面已同步更新")
        self._refresh_cal_history()

    def _apply_calibration(self):
        idx = self.cmb_cal_platform.currentIndex()
        if idx < 0:
            return
        platform_id = self.cmb_cal_platform.itemData(idx)
        token_adj = self.spin_cal_tokens.value()
        req_adj = self.spin_cal_requests.value()
        note = self.edt_cal_note.text().strip() or None

        from core.database import CalibrationRecord
        from datetime import datetime
        record = CalibrationRecord(
            id=0,
            platform_id=platform_id,
            model_name=None,
            token_adjustment=token_adj,
            request_adjustment=req_adj,
            note=note,
            timestamp=datetime.now().isoformat(),
        )
        self.db.add_calibration(record)
        
        # Refresh display and signal main app
        self._refresh_analysis_display(platform_id)
        self.platforms_changed.emit()
        
        QMessageBox.information(self, "成功", "校准记录已保存，主界面已同步更新")
        self._refresh_cal_history()

    def _refresh_cal_history(self):
        # Show last 20 records
        import sqlite3
        with self.db._connect() as conn:
            rows = conn.execute(
                """SELECT c.*, p.name as platform_name
                   FROM calibration_records c
                   JOIN platforms p ON c.platform_id = p.id
                   ORDER BY c.timestamp DESC LIMIT 20"""
            ).fetchall()
        self.tbl_cal_history.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.tbl_cal_history.setItem(i, 0, QTableWidgetItem(str(r["timestamp"])[:16]))
            self.tbl_cal_history.setItem(i, 1, QTableWidgetItem(r["platform_name"]))
            self.tbl_cal_history.setItem(i, 2, QTableWidgetItem(r["model_name"] or "-"))
            self.tbl_cal_history.setItem(i, 3, QTableWidgetItem(str(r["token_adjustment"])))
            self.tbl_cal_history.setItem(i, 4, QTableWidgetItem(str(r["request_adjustment"])))

    # ──────────────────────────────────────────────────────────────
    # Tab 4: Data Management
    # ──────────────────────────────────────────────────────────────

    def _build_data_tab(self):
        layout = QVBoxLayout(self.tab_data)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        self.btn_export_csv = QPushButton("导出用量历史为 CSV")
        self.btn_export_csv.clicked.connect(self._export_csv)
        layout.addWidget(self.btn_export_csv)

        self.btn_clear_data = QPushButton("清空所有用量数据")
        self.btn_clear_data.setObjectName("danger")
        self.btn_clear_data.clicked.connect(self._clear_data)
        layout.addWidget(self.btn_clear_data)

        self.btn_export_config = QPushButton("备份配置 (API Key 脱敏)")
        self.btn_export_config.clicked.connect(self._export_config)
        layout.addWidget(self.btn_export_config)

        layout.addStretch()

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出 CSV", "usage_history.csv", "CSV (*.csv)")
        if path:
            self.db.export_usage_to_csv(path)
            QMessageBox.information(self, "成功", f"已导出到:\n{path}")

    def _clear_data(self):
        reply = QMessageBox.warning(
            self, "确认",
            "确定清空所有用量数据？\n平台配置将保留。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.clear_usage_data()
            QMessageBox.information(self, "成功", "用量数据已清空")

    def _export_config(self):
        path, _ = QFileDialog.getSaveFileName(self, "备份配置", "config_backup.json", "JSON (*.json)")
        if path:
            self.config.export_config(path)
            QMessageBox.information(self, "成功", f"已备份到:\n{path}")

    # ── Override show to refresh dynamic data ────────────────────

    def showEvent(self, event):
        self._load_platforms_list()
        self._refresh_proxy_tab()
        self._refresh_cal_platforms()
        self._refresh_cal_history()
        # Refresh analysis display if a platform is selected
        idx = self.cmb_cal_platform.currentIndex()
        if idx >= 0:
            self._refresh_analysis_display(self.cmb_cal_platform.itemData(idx))
        super().showEvent(event)
