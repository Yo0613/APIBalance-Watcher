"""
APIBalance-Watcher — PySide6 入口。

双独立窗口架构：BalancePopup + SettingsPopup，单击图标弹出余额。
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from app.storage import ConfigManager, set_autostart
from app.scheduler import RefreshScheduler
from app.tray import TrayManager
from app.window import BalancePopup, SettingsPopup
from winotify import Notification


def show_toast(title: str, body: str) -> None:
    try:
        toast = Notification(
            app_id="APIBalance-Watcher",
            title=title,
            msg=body,
            duration="short",
        )
        toast.show()
    except Exception:
        pass


def main() -> None:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("APIBalance-Watcher")

    # ── 模块 ────────────────────────────────────────────────
    config = ConfigManager()
    tray = TrayManager()
    balance_popup = BalancePopup(config)
    settings_popup = SettingsPopup(config)
    scheduler = RefreshScheduler(config)

    # ── 信号 ────────────────────────────────────────────────

    def _show_balance():
        balance_popup._popup(tray.icon_geometry().center())

    def _show_settings():
        balance_popup.hide_now()  # 立即关闭余额，不播动画
        settings_popup._popup(tray.icon_geometry().center())

    # 托盘单击 / 右键"余额详情" → 弹出余额窗口
    tray.balance_clicked.connect(_show_balance)

    # 右键菜单 → 立即刷新
    tray.refresh_requested.connect(scheduler.refresh_now)

    # 右键菜单 → 设置窗口
    tray.settings_requested.connect(_show_settings)

    # 右键菜单 → 退出
    tray.quit_requested.connect(app.quit)

    # 余额页"设置"按钮 → 切到设置窗口
    balance_popup.balance_page.settings_clicked.connect(_show_settings)

    # 设置页保存 → 重启定时器 + 立即刷新
    settings_popup.settings_page.settings_saved.connect(
        lambda: scheduler.restart(config.refresh_interval)
    )
    settings_popup.settings_page.settings_saved.connect(scheduler.refresh_now)

    # 刷新结果 → 托盘
    scheduler.refresh_done.connect(tray.update_from_refresh)

    # 刷新结果 → 余额页
    scheduler.refresh_done.connect(
        lambda state: balance_popup.balance_page.update_data(
            state.get("balance_data"),
            state.get("today_usage"),
            state.get("last_error"),
            state.get("last_refresh"),
        )
    )

    # 告警 → 系统通知
    scheduler.alert_triggered.connect(
        lambda title, body: show_toast(title, body)
    )

    # ── 启动 ────────────────────────────────────────────────
    if config.auto_start:
        set_autostart(True)

    scheduler.start()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
