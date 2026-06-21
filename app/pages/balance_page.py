"""
余额详情页 — 展示账户余额信息。

透明背景，白色文字，紧凑布局适配 300×230 窗口。
"""

from typing import Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QGridLayout, QLabel, QGraphicsDropShadowEffect,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor


class BalancePage(QWidget):
    """显示 DeepSeek 账户完整余额信息。"""

    settings_clicked = Signal()

    @staticmethod
    def _shadow(widget, blur=2, offset=1):
        """给文字加暗色阴影，保证浅色背景上的可读性。"""
        s = QGraphicsDropShadowEffect()
        s.setBlurRadius(blur)
        s.setColor(QColor(0, 0, 0, 80))
        s.setOffset(offset, offset)
        widget.setGraphicsEffect(s)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        self._setup_ui()
        self._show_empty()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 8, 20, 4)
        root.setSpacing(0)

        # 错误提示
        self._error_label = QLabel()
        self._error_label.setWordWrap(True)
        self._error_label.setStyleSheet(
            "color: #FF6B6B; font-size: 13px; font-weight: 600;"
            "background: transparent; padding-bottom: 8px;"
        )
        self._shadow(self._error_label)
        self._error_label.hide()
        root.addWidget(self._error_label)

        root.addStretch()

        # 余额字段网格
        grid = QGridLayout()
        grid.setVerticalSpacing(6)
        grid.setHorizontalSpacing(12)
        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 1)

        self._field_widgets: dict[str, tuple[QLabel, QLabel]] = {}
        fields = ["当前余额", "今日消耗", "账户状态"]

        for row, label in enumerate(fields):
            key_lbl = QLabel(label)
            key_lbl.setAlignment(Qt.AlignJustify | Qt.AlignVCenter)
            key_lbl.setFixedWidth(64)
            key_lbl.setStyleSheet(
                "color: rgba(255,255,255,0.5); font-size: 12px; font-weight: 600;"
                "background: transparent;"
            )
            val_lbl = QLabel("--")
            val_lbl.setStyleSheet(
                "color: rgba(255,255,255,0.9); font-size: 13px;"
                "background: transparent;"
            )
            grid.addWidget(key_lbl, row, 0)
            grid.addWidget(val_lbl, row, 1)
            self._shadow(key_lbl)
            self._shadow(val_lbl)
            self._field_widgets[label] = (key_lbl, val_lbl)

        root.addLayout(grid)
        root.addStretch()

        # 上次刷新时间
        self._refresh_label = QLabel()
        self._refresh_label.setStyleSheet(
            "color: rgba(255,255,255,0.3); font-size: 10px; background: transparent;"
        )
        self._shadow(self._refresh_label)
        root.addWidget(self._refresh_label)

    def update_data(
        self,
        balance_data: Optional[dict],
        today_usage: Optional[float],
        last_error: Optional[str],
        last_refresh: Optional[str],
    ) -> None:
        for _, (_, val_lbl) in self._field_widgets.items():
            val_lbl.setText("--")
            val_lbl.setStyleSheet(
                "color: rgba(255,255,255,0.9); font-size: 13px; background: transparent;"
            )
        self._error_label.hide()
        self._refresh_label.setText("")

        if last_error:
            self._error_label.setText(f"⚠ {last_error}")
            self._error_label.show()

        if balance_data:
            info_list = balance_data.get("balance_infos", [])
            if info_list:
                info = info_list[0]
                total = info.get("total_balance", "0")
                is_available = balance_data.get("is_available", True)

                self._set_field("当前余额", f"¥{total}",
                                "rgba(255,255,255,0.95)")

                if today_usage is not None:
                    color = "#FF8C42" if today_usage > 0 else "rgba(255,255,255,0.7)"
                    self._set_field("今日消耗", f"¥{today_usage:.2f}", color)

                if is_available:
                    self._set_field("账户状态", "可用", "rgba(100,220,150,0.9)")
                else:
                    self._set_field("账户状态", "不可用", "#FF6B6B")

        if last_refresh:
            self._refresh_label.setText(f"上次刷新  {last_refresh}")

    def _set_field(self, name: str, value: str,
                   color: str = "rgba(255,255,255,0.9)") -> None:
        if name in self._field_widgets:
            _, val_lbl = self._field_widgets[name]
            val_lbl.setText(value)
            val_lbl.setStyleSheet(
                f"color: {color}; font-size: 13px; background: transparent;"
            )

    def _show_empty(self) -> None:
        self.update_data(None, None, None, None)
