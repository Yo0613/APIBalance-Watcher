"""
亚克力毛玻璃弹窗 — AcrylicPopup 基类 + BalancePopup + SettingsPopup。

共享：亚克力模糊、DWM 原生圆角、以图标为中心的抽屉动画、点击穿透防护。
"""

import ctypes
import ctypes.wintypes
import os

from PySide6.QtCore import (
    Qt, QRect, QPoint, QPropertyAnimation, QEasingCurve, QTimer, QEvent,
)
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QApplication, QGraphicsDropShadowEffect,
)
from PySide6.QtGui import QColor

from .storage import ConfigManager
from .pages.balance_page import BalancePage
from .pages.settings_page import SettingsPage

# ── Win32 API ─────────────────────────────────────────────────────

_user32 = ctypes.windll.user32
_dwmapi = ctypes.windll.dwmapi

class _ACCENTPOLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState",   ctypes.c_uint),
        ("AccentFlags",   ctypes.c_uint),
        ("GradientColor", ctypes.c_uint),
        ("AnimationId",   ctypes.c_uint),
    ]

class _WINCOMPATTRDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute",  ctypes.c_int),
        ("Data",       ctypes.POINTER(_ACCENTPOLICY)),
        ("SizeOfData", ctypes.c_size_t),
    ]

_ACCENT_ENABLE_ACRYLIC = 4
_WCA_ACCENT_POLICY = 19
_DWMWA_CORNER_PREFERENCE = 33
_DWM_WCP_ROUND = 2

ANIM_DURATION = 300
ACRYLIC_TINT = 0x00FFFFFF


def _hwnd(widget: QWidget) -> int:
    return int(widget.winId())


def add_text_shadow(widget, blur=2, offset=1):
    """给文字加暗色阴影，保证浅色背景上可读。"""
    s = QGraphicsDropShadowEffect()
    s.setBlurRadius(blur)
    s.setColor(QColor(0, 0, 0, 80))
    s.setOffset(offset, offset)
    widget.setGraphicsEffect(s)


def apply_acrylic(widget: QWidget) -> None:
    hwnd_val = _hwnd(widget)
    policy = _ACCENTPOLICY()
    policy.AccentState = _ACCENT_ENABLE_ACRYLIC
    policy.GradientColor = ACRYLIC_TINT
    attr = _WINCOMPATTRDATA()
    attr.Attribute = _WCA_ACCENT_POLICY
    attr.SizeOfData = ctypes.sizeof(policy)
    attr.Data = ctypes.cast(ctypes.pointer(policy), ctypes.POINTER(_ACCENTPOLICY))
    _user32.SetWindowCompositionAttribute(hwnd_val, ctypes.byref(attr))


def apply_dwm_rounded(widget: QWidget) -> None:
    hwnd_val = _hwnd(widget)
    val = ctypes.c_int(_DWM_WCP_ROUND)
    _dwmapi.DwmSetWindowAttribute(
        hwnd_val, _DWMWA_CORNER_PREFERENCE,
        ctypes.byref(val), ctypes.sizeof(val),
    )


# ── AcrylicPopup 基类 ─────────────────────────────────────────────


class AcrylicPopup(QWidget):
    """亚克力毛玻璃弹窗基类。

    子类设置 self._popup_width, self._popup_height 即可。
    """

    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self._config = config
        self._shown = False
        self._just_shown = False
        self._anim: QPropertyAnimation | None = None

        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        # 1/255 不透明底色，DWM 认为窗口有内容 → 不转发鼠标穿透
        self.setStyleSheet("background: rgba(0,0,0,1);")

        # 子类必须在 __init__ 中设置这两个
        self._popup_width = 300
        self._popup_height = 230

    def _finish_init(self) -> None:
        """子类在 _setup_ui 之后调用：设置固定大小。"""
        self.setFixedSize(self._popup_width, self._popup_height)

    # ── 穿透防护 ─────────────────────────────────────────────

    def paintEvent(self, event) -> None:
        """在每个像素上绘制 1/255 alpha 黑色。

        WA_TranslucentBackground 时 stylesheet background 不会被渲染，
        必须用 QPainter.fillRect 强制像素级绘制，DWM 才会判定窗口有内容
        从而停止转发鼠标事件到后方窗口。
        """
        from PySide6.QtGui import QPainter, QColor
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        p.end()

    def mousePressEvent(self, event) -> None:
        """吃掉所有鼠标事件，防止穿透透明区域点击到后方窗口。"""
        event.accept()

    # ── 窗口生命周期 ─────────────────────────────────────────

    def showEvent(self, event) -> None:
        super().showEvent(event)
        try:
            apply_acrylic(self)
            apply_dwm_rounded(self)
        except Exception:
            pass

    def changeEvent(self, event) -> None:
        """WindowDeactivate: 窗口失去激活 → 用户点击了外部 → 关闭。"""
        if event.type() == QEvent.WindowDeactivate:
            if self._shown and not self._just_shown:
                self.hide()
        super().changeEvent(event)

    def hide(self) -> None:
        """带动画的关闭。"""
        if not self._shown:
            super().hide()
            return
        if self._anim and self._anim.state() == QPropertyAnimation.Running:
            self._anim.stop()
        self._animate_close()

    def hide_now(self) -> None:
        """立即隐藏，不播动画（用于窗口切换）。"""
        if self._anim and self._anim.state() == QPropertyAnimation.Running:
            self._anim.stop()
        super().hide()
        self._shown = False

    def _animate_close(self) -> None:
        """关闭动画：窗口缩回屏幕底部之下（逆打开动画）。"""
        screen = QApplication.primaryScreen()
        full_bottom = screen.geometry().bottom() if screen else self.geometry().bottom()
        current = self.geometry()
        start_geo = QRect(current.x(), current.y(), current.width(), current.height())
        end_geo = QRect(current.x(), full_bottom, current.width(), 0)

        self._anim = QPropertyAnimation(self, b"geometry")
        self._anim.setDuration(ANIM_DURATION)
        self._anim.setStartValue(start_geo)
        self._anim.setEndValue(end_geo)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.finished.connect(self._on_close_finished)
        self._anim.start()

    def _on_close_finished(self) -> None:
        """关闭动画结束后真正隐藏窗口。"""
        super().hide()
        self._shown = False

    # ── 抽屉动画 ─────────────────────────────────────────────

    def _popup(self, icon_center: QPoint) -> None:
        """从图标位置以图标为中心对称展开。"""
        if self._shown:
            self.hide()
            return

        self._icon_center = icon_center
        self._animate_popup()
        self._shown = True
        self._just_shown = True
        QTimer.singleShot(400, self._clear_just_shown)

    def _clear_just_shown(self) -> None:
        self._just_shown = False

    def _animate_popup(self) -> None:
        """抽屉式垂直向上滑出 —— 底部贴任务栏上沿。"""
        if self._anim and self._anim.state() == QPropertyAnimation.Running:
            self._anim.stop()

        screen = QApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        full = screen.geometry()  # 含任务栏的完整屏幕

        cx = self._icon_center.x()

        pw = self._popup_width
        ph = self._popup_height

        # 目标：底部贴任务栏上沿 (avail.bottom)，水平居中于图标
        target_x = cx - pw // 2
        target_y = avail.bottom() - ph - 4
        target_x = max(avail.left() + 4, min(target_x, avail.right() - pw - 4))
        target_y = max(avail.top(), target_y)
        target_geo = QRect(target_x, target_y, pw, ph)

        # 起始：屏幕底部之下（用户看不到的地方）
        start_geo = QRect(target_x, full.bottom(), pw, 0)

        self.setGeometry(start_geo)
        self.show()

        self._anim = QPropertyAnimation(self, b"geometry")
        self._anim.setDuration(ANIM_DURATION)
        self._anim.setStartValue(start_geo)
        self._anim.setEndValue(target_geo)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.start()


# ── BalancePopup ──────────────────────────────────────────────────


class BalancePopup(AcrylicPopup):
    """余额详情弹窗 — 240×180。"""

    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(config, parent)
        self._popup_width = 240
        self._popup_height = 180
        self._setup_ui()
        self._finish_init()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── 标题栏 ──────────────────────────────────────
        title_bar = QWidget()
        title_bar.setFixedHeight(34)
        title_bar.setStyleSheet("background: transparent;")
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(12, 0, 6, 0)
        title_layout.setSpacing(6)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(20, 20)
        icon_path = os.path.join(os.path.dirname(__file__), "resources", "ds1.png")
        if os.path.exists(icon_path):
            icon = QIcon(icon_path)
            icon_lbl.setPixmap(icon.pixmap(20, 20))
        title_layout.addWidget(icon_lbl)

        title_text = QLabel("API 余额")
        title_text.setStyleSheet(
            "color: rgba(255,255,255,0.85); font-size: 12px; font-weight: 700;"
            "background: transparent;"
        )
        add_text_shadow(title_text)
        title_layout.addWidget(title_text, 1)

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(26, 26)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("""
            QPushButton {
                color: rgba(255,255,255,0.55);
                font-size: 15px; font-weight: 400;
                border: none; border-radius: 5px;
                background: transparent;
            }
            QPushButton:hover {
                color: #E53935;
                background: rgba(229,57,53,0.2);
            }
        """)
        close_btn.clicked.connect(self.hide)
        title_layout.addWidget(close_btn)

        root.addWidget(title_bar)

        # 标题分隔线
        sep = QWidget()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background: rgba(255,255,255,0.08);")
        root.addWidget(sep)

        # ── 余额内容 ──────────────────────────────────────
        self._balance_page = BalancePage()
        root.addWidget(self._balance_page, 1)

        # ── 底部设置按钮 ──────────────────────────────────
        footer = QWidget()
        footer.setFixedHeight(40)
        footer.setStyleSheet("background: transparent;")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(12, 0, 12, 8)

        settings_btn = QPushButton("设置")
        settings_btn.setFixedHeight(28)
        settings_btn.setCursor(Qt.PointingHandCursor)
        settings_btn.setStyleSheet("""
            QPushButton {
                color: rgba(255,255,255,0.5);
                font-size: 11px; font-weight: 500;
                border: 1px solid rgba(255,255,255,0.15);
                border-radius: 5px;
                background: rgba(255,255,255,0.06);
                padding: 0 14px;
            }
            QPushButton:hover {
                color: rgba(255,255,255,0.8);
                border-color: rgba(255,255,255,0.3);
                background: rgba(255,255,255,0.12);
            }
        """)
        settings_btn.clicked.connect(self._balance_page.settings_clicked.emit)
        footer_layout.addStretch()
        footer_layout.addWidget(settings_btn)

        root.addWidget(footer)

    @property
    def balance_page(self) -> BalancePage:
        return self._balance_page


# ── SettingsPopup ─────────────────────────────────────────────────


class SettingsPopup(AcrylicPopup):
    """设置弹窗 — 320×290。"""

    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(config, parent)
        self._popup_width = 320
        self._popup_height = 290
        self._setup_ui()
        self._finish_init()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── 标题栏 ──────────────────────────────────────
        title_bar = QWidget()
        title_bar.setFixedHeight(34)
        title_bar.setStyleSheet("background: transparent;")
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(12, 0, 6, 0)
        title_layout.setSpacing(6)

        title_text = QLabel("设置")
        title_text.setStyleSheet(
            "color: rgba(255,255,255,0.85); font-size: 12px; font-weight: 700;"
            "background: transparent;"
        )
        add_text_shadow(title_text)
        title_layout.addWidget(title_text, 1)

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(26, 26)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("""
            QPushButton {
                color: rgba(255,255,255,0.55);
                font-size: 15px; font-weight: 400;
                border: none; border-radius: 5px;
                background: transparent;
            }
            QPushButton:hover {
                color: #E53935;
                background: rgba(229,57,53,0.2);
            }
        """)
        close_btn.clicked.connect(self.hide)
        title_layout.addWidget(close_btn)

        root.addWidget(title_bar)

        # 标题分隔线
        sep = QWidget()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background: rgba(255,255,255,0.08);")
        root.addWidget(sep)

        # ── 设置表单 ──────────────────────────────────────
        self._settings_page = SettingsPage(self._config)
        self._settings_page.settings_cancelled.connect(self.hide)
        root.addWidget(self._settings_page, 1)

    @property
    def settings_page(self) -> SettingsPage:
        return self._settings_page
