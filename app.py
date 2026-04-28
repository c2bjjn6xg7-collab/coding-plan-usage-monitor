"""
coding-plan-usage-monitor/app.py
Application lifecycle: tray icon, proxy server, UI coordination.
"""

import asyncio
import sys
import threading
from datetime import datetime

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer, Signal, QObject

from core.config_store import ConfigStore
from core.database import Database
from core.usage_tracker import UsageTracker
from proxy.server import ProxyServer
from ui.tray_icon import TrayIcon
from ui.main_panel import MainPanel
from ui.settings_dialog import SettingsDialog


class AppSignals(QObject):
    usage_updated = Signal()


class CodingPlanApp:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)
        self.signals = AppSignals()

        # Core components
        self.config = ConfigStore()
        self.db = Database()
        self.tracker = UsageTracker(self.db)
        self.proxy = ProxyServer()

        # UI components
        self.tray = TrayIcon()
        self.panel = MainPanel()
        self.settings: SettingsDialog | None = None

        # Timer for periodic refresh
        self.refresh_timer = QTimer()
        self.refresh_timer.setInterval(30000)  # 30 seconds
        self.refresh_timer.timeout.connect(self._refresh_data)

        self._connect_signals()
        self._start_proxy()
        self._refresh_data()
        self.refresh_timer.start()

    def _connect_signals(self):
        # Tray icon
        self.tray.signals.clicked.connect(self._toggle_panel)
        self.tray.signals.refresh_requested.connect(self._refresh_data)
        self.tray.signals.settings_requested.connect(self._open_settings)
        self.tray.signals.quit_requested.connect(self._quit)

        # Main panel
        self.panel.refresh_requested.connect(self._refresh_data)
        self.panel.settings_requested.connect(self._open_settings)

    def _start_proxy(self):
        """Start the proxy server in a background thread with its own asyncio loop."""
        import threading
        self._proxy_started = threading.Event()

        def run_proxy():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            port = loop.run_until_complete(self.proxy.start())
            self._proxy_started.set()
            # Keep the loop running forever
            loop.run_forever()

        self._proxy_thread = threading.Thread(target=run_proxy, daemon=True)
        self._proxy_thread.start()
        # Wait a bit for proxy to start
        self._proxy_started.wait(timeout=5)
        self.panel.set_proxy_status(True, self.proxy.actual_port)

    def _stop_proxy(self):
        if self.proxy.is_running():
            # Stop proxy via a new event loop in this thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(self.proxy.stop())
        self.panel.set_proxy_status(False, self.proxy.actual_port)

    def _toggle_panel(self):
        if self.panel.isVisible():
            self.panel.hide()
        else:
            self.panel.show_near_tray(self.tray.geometry())
            self._refresh_data()

    def _open_settings(self):
        if self.settings is None:
            self.settings = SettingsDialog(proxy_server=self.proxy)
            self.settings.platforms_changed.connect(self._on_platforms_changed)
        self.settings.show()
        self.settings.raise_()
        self.settings.activateWindow()

    def _on_platforms_changed(self):
        self._refresh_data()
        if self.settings:
            self.settings._refresh_proxy_tab()

    def _refresh_data(self):
        """Fetch latest usage data and update UI."""
        configs = self.config.get_enabled_platforms()
        if not configs:
            self.panel.update_data([])
            self.tray.update_status("gray")
            return

        usages = []
        max_alert = "green"
        for cfg in configs:
            usage = self.tracker.get_platform_usage(
                platform_id=cfg.id,
                platform_name=cfg.name,
                platform_type=cfg.platform_type,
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
            )
            usages.append(usage)
            if usage.alert_level == "red":
                max_alert = "red"
            elif usage.alert_level == "orange" and max_alert != "red":
                max_alert = "orange"

        self.panel.update_data(usages)
        self.tray.update_status(max_alert)

    def _quit(self):
        self._stop_proxy()
        self.app.quit()

    def run(self):
        self.tray.show()
        return self.app.exec()
