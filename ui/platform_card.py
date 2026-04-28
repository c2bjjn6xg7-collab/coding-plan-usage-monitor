"""
coding-plan-usage-monitor/ui/platform_card.py
Collapsible platform card showing per-model usage and quota progress.
Supports 5-hour, weekly, and monthly limits simultaneously.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QFrame, QTableWidget, QTableWidgetItem, QHeaderView
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor

from core.usage_tracker import PlatformUsage, ModelUsage, CycleUsage, UsageTracker


class PlatformCard(QFrame):
    def __init__(self, usage: PlatformUsage, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            """
            PlatformCard {
                background-color: #2C2C2E;
                border-radius: 10px;
                border: 1px solid #3A3A3C;
            }
            QLabel { color: #FFFFFF; }
            QPushButton { background: transparent; border: none; color: #FFFFFF; }
            QProgressBar {
                border: none;
                border-radius: 3px;
                background-color: #3A3A3C;
                height: 6px;
                text-align: center;
            }
            QProgressBar::chunk {
                border-radius: 3px;
            }
            QTableWidget {
                background-color: transparent;
                border: none;
                gridline-color: #3A3A3C;
            }
            QTableWidget::item {
                color: #FFFFFF;
                padding: 2px 4px;
                border-bottom: 1px solid #3A3A3C;
                font-size: 12px;
            }
            QHeaderView::section {
                background-color: transparent;
                color: #8E8E93;
                padding: 4px;
                border: none;
                font-size: 12px;
            }
            """
        )

        self._expanded = True
        self._usage = usage
        self._build_ui()
        self.update_usage(usage)

    def _build_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(10, 8, 10, 8)
        self.main_layout.setSpacing(6)

        # ── Header row ───────────────────────────────────────────
        header = QHBoxLayout()
        header.setSpacing(6)

        self.btn_toggle = QPushButton("▼")
        self.btn_toggle.setFixedSize(20, 20)
        self.btn_toggle.setFont(QFont("Segoe UI", 8))
        self.btn_toggle.clicked.connect(self._toggle)
        header.addWidget(self.btn_toggle)

        self.lbl_name = QLabel()
        self.lbl_name.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        header.addWidget(self.lbl_name)

        self.lbl_level = QLabel()
        self.lbl_level.setStyleSheet(
            "background-color: #48484A; color: #8E8E93; font-size: 9px; "
            "padding: 1px 6px; border-radius: 3px;"
        )
        header.addWidget(self.lbl_level)
        header.addStretch()

        self.lbl_summary = QLabel()
        self.lbl_summary.setStyleSheet("color: #8E8E93; font-size: 10px;")
        header.addWidget(self.lbl_summary)

        self.main_layout.addLayout(header)

        # ── Expanded content ─────────────────────────────────────
        self.content_widget = QWidget()
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(6)

        # Model usage table
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(["模型", "请求", "Input", "Output", "Total", "TTFB", "速度"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 45)
        self.table.setColumnWidth(2, 55)
        self.table.setColumnWidth(3, 55)
        self.table.setColumnWidth(4, 55)
        self.table.setColumnWidth(5, 65)
        self.table.setColumnWidth(6, 65)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setMaximumHeight(140)
        self.content_layout.addWidget(self.table)

        # ── Cycle usage sections ──────────────────────────────────
        self.cycle_widgets = {}
        
        for cycle_type, cycle_label in [("5hour", "5小时"), ("weekly", "周"), ("monthly", "月")]:
            widget = self._build_cycle_section(cycle_type, cycle_label)
            self.cycle_widgets[cycle_type] = widget
            self.content_layout.addWidget(widget)

        self.main_layout.addWidget(self.content_widget)

    def _build_cycle_section(self, cycle_type: str, label: str) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # Title with countdown
        title_row = QHBoxLayout()
        self.__dict__[f'lbl_{cycle_type}_title'] = QLabel(f"{label}限额")
        self.__dict__[f'lbl_{cycle_type}_title'].setStyleSheet("color: #8E8E93; font-size: 10px;")
        title_row.addWidget(self.__dict__[f'lbl_{cycle_type}_title'])
        title_row.addStretch()
        self.__dict__[f'lbl_{cycle_type}_countdown'] = QLabel()
        self.__dict__[f'lbl_{cycle_type}_countdown'].setStyleSheet("color: #8E8E93; font-size: 10px;")
        title_row.addWidget(self.__dict__[f'lbl_{cycle_type}_countdown'])
        layout.addLayout(title_row)

        # Token bar
        token_row = QHBoxLayout()
        self.__dict__[f'bar_{cycle_type}_token'] = QProgressBar()
        self.__dict__[f'bar_{cycle_type}_token'].setTextVisible(False)
        self.__dict__[f'bar_{cycle_type}_token'].setMaximumHeight(6)
        token_row.addWidget(self.__dict__[f'bar_{cycle_type}_token'], 1)
        self.__dict__[f'lbl_{cycle_type}_token_pct'] = QLabel()
        self.__dict__[f'lbl_{cycle_type}_token_pct'].setStyleSheet("color: #8E8E93; font-size: 10px; min-width: 50px;")
        token_row.addWidget(self.__dict__[f'lbl_{cycle_type}_token_pct'])
        layout.addLayout(token_row)

        # Request bar
        req_row = QHBoxLayout()
        self.__dict__[f'bar_{cycle_type}_request'] = QProgressBar()
        self.__dict__[f'bar_{cycle_type}_request'].setTextVisible(False)
        self.__dict__[f'bar_{cycle_type}_request'].setMaximumHeight(6)
        req_row.addWidget(self.__dict__[f'bar_{cycle_type}_request'], 1)
        self.__dict__[f'lbl_{cycle_type}_request_pct'] = QLabel()
        self.__dict__[f'lbl_{cycle_type}_request_pct'].setStyleSheet("color: #8E8E93; font-size: 10px; min-width: 50px;")
        req_row.addWidget(self.__dict__[f'lbl_{cycle_type}_request_pct'])
        layout.addLayout(req_row)

        return widget

    def update_usage(self, usage: PlatformUsage):
        self._usage = usage

        # Header
        self.lbl_name.setText(usage.platform_name)
        self.lbl_level.setText(usage.platform_type.upper())
        
        # Summary - show actual usage even without limits
        summary_cycle = usage.usage_monthly or usage.usage_weekly or usage.usage_5h
        if summary_cycle and (summary_cycle.total_requests > 0 or summary_cycle.total_tokens > 0):
            summary = (
                f"{UsageTracker.format_token_count(summary_cycle.total_requests)} 请求 | "
                f"{UsageTracker.format_token_count(summary_cycle.total_tokens)} tokens"
            )
        else:
            summary = "暂无用量数据"
        self.lbl_summary.setText(summary)

        # Alert color on card border
        colors = {"green": "#30D158", "orange": "#FF9F0A", "red": "#FF375F"}
        border_color = colors.get(usage.alert_level, "#3A3A3C")
        self.setStyleSheet(
            self.styleSheet().replace(
                "border: 1px solid #3A3A3C;",
                f"border: 1px solid {border_color};"
            )
        )

        # Table
        from PySide6.QtGui import QColor
        models = usage.models
        self.table.setRowCount(len(models))
        for i, m in enumerate(models):
            white = QColor("#FFFFFF")
            gray = QColor("#8E8E93")
            
            item_model = QTableWidgetItem(m.model_name)
            item_model.setForeground(white)
            self.table.setItem(i, 0, item_model)

            item_req = QTableWidgetItem(str(m.requests))
            item_req.setForeground(white)
            self.table.setItem(i, 1, item_req)

            item_in = QTableWidgetItem(UsageTracker.format_token_count(m.input_tokens))
            item_in.setForeground(white)
            self.table.setItem(i, 2, item_in)

            item_out = QTableWidgetItem(UsageTracker.format_token_count(m.output_tokens))
            item_out.setForeground(white)
            self.table.setItem(i, 3, item_out)

            item_total = QTableWidgetItem(UsageTracker.format_token_count(m.total_tokens))
            item_total.setForeground(white)
            self.table.setItem(i, 4, item_total)

            # TTFB (Time to First Byte)
            ttfb_text = f"{m.avg_ttfb_ms}ms" if m.avg_ttfb_ms else "-"
            item_ttfb = QTableWidgetItem(ttfb_text)
            item_ttfb.setForeground(gray if m.avg_ttfb_ms else gray)
            self.table.setItem(i, 5, item_ttfb)

            # Throughput (tokens per second)
            throughput_text = f"{m.avg_throughput}t/s" if m.avg_throughput else "-"
            item_throughput = QTableWidgetItem(throughput_text)
            item_throughput.setForeground(gray if m.avg_throughput else gray)
            self.table.setItem(i, 6, item_throughput)

            for col in range(7):
                item = self.table.item(i, col)
                if item:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight if col > 0 else Qt.AlignmentFlag.AlignLeft)

        # Update each cycle section
        # cycle_type -> PlatformUsage attribute name mapping
        attr_map = {"5hour": "usage_5h", "weekly": "usage_weekly", "monthly": "usage_monthly"}
        for cycle_type in ["5hour", "weekly", "monthly"]:
            widget = self.cycle_widgets[cycle_type]
            cycle_usage: Optional[CycleUsage] = getattr(usage, attr_map[cycle_type], None)
            
            # Always show if there's actual usage, or hide if no usage at all
            has_usage = cycle_usage and (cycle_usage.total_requests > 0 or cycle_usage.total_tokens > 0)
            has_limits = cycle_usage and (cycle_usage.token_limit or cycle_usage.request_limit)
            
            if has_usage or has_limits:
                widget.setVisible(True)
                
                # Countdown
                countdown = UsageTracker.format_countdown(cycle_usage.cycle_end)
                self.__dict__[f'lbl_{cycle_type}_countdown'].setText(f"剩余: {countdown}")
                
                # Token bar / usage display
                if cycle_usage.token_limit:
                    pct = min(cycle_usage.token_usage_pct or 0, 100)
                    self.__dict__[f'bar_{cycle_type}_token'].setValue(int(pct))
                    self.__dict__[f'bar_{cycle_type}_token'].setVisible(True)
                    self.__dict__[f'lbl_{cycle_type}_token_pct'].setText(
                        f"{UsageTracker.format_token_count(cycle_usage.total_tokens)}/{UsageTracker.format_token_count(cycle_usage.token_limit)} ({pct:.0f}%)"
                    )
                    color = self._get_progress_color(pct)
                    self.__dict__[f'bar_{cycle_type}_token'].setStyleSheet(
                        f"QProgressBar::chunk {{ background-color: {color}; }}"
                    )
                else:
                    # No limit set, just show actual usage
                    self.__dict__[f'bar_{cycle_type}_token'].setVisible(False)
                    self.__dict__[f'lbl_{cycle_type}_token_pct'].setText(
                        f"{UsageTracker.format_token_count(cycle_usage.total_tokens)} tokens"
                    )
                
                # Request bar / usage display
                if cycle_usage.request_limit:
                    pct = min(cycle_usage.request_usage_pct or 0, 100)
                    self.__dict__[f'bar_{cycle_type}_request'].setValue(int(pct))
                    self.__dict__[f'bar_{cycle_type}_request'].setVisible(True)
                    self.__dict__[f'lbl_{cycle_type}_request_pct'].setText(
                        f"{cycle_usage.total_requests}/{cycle_usage.request_limit} ({pct:.0f}%)"
                    )
                    color = self._get_progress_color(pct)
                    self.__dict__[f'bar_{cycle_type}_request'].setStyleSheet(
                        f"QProgressBar::chunk {{ background-color: {color}; }}"
                    )
                else:
                    # No limit set, just show actual usage
                    self.__dict__[f'bar_{cycle_type}_request'].setVisible(False)
                    self.__dict__[f'lbl_{cycle_type}_request_pct'].setText(
                        f"{cycle_usage.total_requests} 请求"
                    )
            else:
                widget.setVisible(False)

    def _get_progress_color(self, percentage: float) -> str:
        if percentage >= 90:
            return "#FF375F"
        if percentage >= 70:
            return "#FF9F0A"
        return "#30D158"

    def _toggle(self):
        self._expanded = not self._expanded
        self.btn_toggle.setText("▼" if self._expanded else "▶")
        self.content_widget.setVisible(self._expanded)
