"""
系统托盘管理器 — QSystemTrayIcon + 动态图标染色。

从 FastAPIProject/app.py 移植：
  第 560–605 行：图标生成与染色
  第 929–1175 行：托盘交互逻辑

PySide6 QSystemTrayIcon 替代 pystray，Qt 信号替代跨线程回调。
"""

import os
from typing import Optional

from PIL import Image, ImageOps
from PySide6.QtCore import QObject, Signal, QRect
from PySide6.QtGui import QIcon, QPixmap, QImage, QAction
from PySide6.QtWidgets import QSystemTrayIcon, QMenu

# ── 图标颜色常量 ─────────────────────────────────────────────────

YELLOW = (255, 200, 0)
RED = (255, 50, 50)
GRAY = (158, 158, 158)
BLUE = None  # 不染色 → 保持原图


# ── 图标染色工具 ─────────────────────────────────────────────────


def _get_icon_path() -> str:
    """获取 ds1.png 的绝对路径（开发模式与打包模式兼容）。"""
    return os.path.join(os.path.dirname(__file__), "resources", "ds1.png")


def _tint_pixmap(color: Optional[tuple]) -> QPixmap:
    """加载 ds1.png，按需染色，返回 QPixmap。

    染色算法（与 FastAPIProject 完全一致）：
      1. 取 alpha 通道
      2. 灰度化
      3. colorize: black → 阴影, white → 目标色
      4. 还原 alpha

    Args:
        color: RGB 元组 (r, g, b)，或 None 表示不染色。

    Returns:
        64×64 QPixmap，适合托盘图标使用。
    """
    path = _get_icon_path()
    img = Image.open(path).convert("RGBA")

    if color is not None:
        alpha = img.split()[3]
        gray = img.convert("L")
        tinted = ImageOps.colorize(gray, black=(100, 100, 100), white=color)
        tinted.putalpha(alpha)
        out = tinted
    else:
        out = img.copy()

    # 缩放为托盘图标尺寸
    out.thumbnail((64, 64), Image.LANCZOS)

    # Pillow Image → QImage → QPixmap
    data = out.tobytes("raw", "RGBA")
    qimage = QImage(data, out.width, out.height, out.width * 4, QImage.Format_RGBA8888)
    return QPixmap.fromImage(qimage)


# ── TrayManager ──────────────────────────────────────────────────


class TrayManager(QObject):
    """管理系统托盘图标：显示、染色、悬停提示、右键菜单、点击事件。

    Signals:
        balance_clicked:   用户单击托盘图标（用于 toggle 弹窗）。
        settings_requested: 右键菜单 → 设置。
        refresh_requested:  右键菜单 → 立即刷新。
        quit_requested:     右键菜单 → 退出。
    """

    balance_clicked = Signal()
    settings_requested = Signal()
    refresh_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tray = QSystemTrayIcon()
        self._tray.setToolTip("APIBalance-Watcher\n请先配置 API Key")

        # ── 右键菜单 ──────────────────────────────────────
        menu = QMenu()

        self._act_balance = QAction("余额详情")
        self._act_balance.triggered.connect(self.balance_clicked.emit)
        menu.addAction(self._act_balance)

        menu.addSeparator()

        self._act_refresh = QAction("立即刷新")
        self._act_refresh.triggered.connect(self.refresh_requested.emit)
        menu.addAction(self._act_refresh)

        menu.addSeparator()

        self._act_settings = QAction("设置...")
        self._act_settings.triggered.connect(self.settings_requested.emit)
        menu.addAction(self._act_settings)

        menu.addSeparator()

        self._act_quit = QAction("退出")
        self._act_quit.triggered.connect(self.quit_requested.emit)
        menu.addAction(self._act_quit)

        self._tray.setContextMenu(menu)
        # 菜单样式
        menu.setStyleSheet("""
            QMenu {
                background: #F8FBFF;
                border: 1px solid #D0E0F0;
                border-radius: 8px;
                padding: 4px;
            }
            QMenu::item {
                padding: 8px 24px 8px 16px;
                font-size: 13px;
                color: #2D5A8A;
                text-align: left;
            }
            QMenu::item:selected {
                background: #E8F0F8;
                border-radius: 4px;
            }
            QMenu::separator {
                height: 1px;
                background: #D0E0F0;
                margin: 4px 12px;
            }
        """)

        # ── 点击事件 ──────────────────────────────────────
        self._tray.activated.connect(self._on_activated)

        # 初始状态：灰色
        self.set_icon_color(GRAY)
        self._tray.show()

    # ── 交互 ─────────────────────────────────────────────────

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        """托盘图标交互分发。

        - Trigger (左键单击): 发射 balance_clicked
        - 右键: 由系统 context menu 自动处理（不在此拦截）
        """
        if reason == QSystemTrayIcon.Trigger:
            self.balance_clicked.emit()

    # ── 图标更新 ─────────────────────────────────────────────

    def set_icon_color(self, color: Optional[tuple]) -> None:
        """动态染色托盘图标。

        Args:
            color: RGB 元组（如 YELLOW, RED, GRAY）或 None（原始蓝色）。
        """
        pixmap = _tint_pixmap(color)
        self._tray.setIcon(QIcon(pixmap))

    def update_tooltip(self, text: str) -> None:
        """更新托盘图标的悬停提示文字。"""
        self._tray.setToolTip(text)

    # ── 刷新结果驱动 UI 更新 ──────────────────────────────────

    def update_from_refresh(self, state: dict) -> None:
        """根据调度器的刷新结果更新图标颜色和悬停提示。

        由 RefreshScheduler.refresh_done 信号驱动。

        Args:
            state: 字典，包含 icon_color, balance_data, today_usage, last_error。
        """
        icon_color = state.get("icon_color", GRAY)
        self.set_icon_color(icon_color)

        balance_data = state.get("balance_data")
        last_error = state.get("last_error")
        today_usage = state.get("today_usage")

        lines = []
        lines.append("APIBalance-Watcher")
        if balance_data and not last_error:
            info_list = balance_data.get("balance_infos", [])
            if info_list:
                total = info_list[0].get("total_balance", "0")
                lines.append(f"余额: ¥{total}")
                if today_usage is not None:
                    lines.append(f"今日消耗: ¥{today_usage:.2f}")
                else:
                    lines.append("今日消耗: --")
        elif last_error:
            lines.append(f"⚠ {last_error}")
        else:
            lines.append("请先配置 API Key")

        self._tray.setToolTip("\n".join(lines))

    # ── 托盘图标位置 ─────────────────────────────────────────

    def icon_geometry(self) -> QRect:
        """返回托盘图标的屏幕几何矩形。

        用于弹窗动画的起始位置锚定。
        """
        geo = self._tray.geometry()
        if geo.isValid():
            return geo
        # 回退：屏幕右下角
        from PySide6.QtWidgets import QApplication
        screen = QApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            return QRect(avail.right() - 48, avail.bottom() - 48, 32, 32)
        return QRect(0, 0, 32, 32)
