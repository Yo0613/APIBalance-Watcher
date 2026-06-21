"""
设置页 — API Key、刷新间隔、告警阈值、开机自启。

紧凑表单，无上下箭头，透明背景适配 320×350 窗口。
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLineEdit,
    QCheckBox, QPushButton, QHBoxLayout, QLabel, QGraphicsDropShadowEffect,
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QColor

from ..storage import ConfigManager, set_autostart

_INPUT_STYLE = """
    QLineEdit {
        border: 1px solid rgba(255,255,255,0.15);
        border-radius: 4px;
        padding: 4px 8px;
        font-size: 12px;
        color: rgba(255,255,255,0.9);
        background: rgba(255,255,255,0.06);
        min-height: 16px;
    }
    QLineEdit:focus {
        border-color: rgba(255,255,255,0.35);
        background: rgba(255,255,255,0.1);
    }
    QLineEdit::placeholder {
        color: rgba(255,255,255,0.25);
    }
"""


class SettingsPage(QWidget):
    """设置页面 — 紧凑表单 + 透明背景。"""

    settings_saved = Signal()
    settings_cancelled = Signal()

    def __init__(self, config: ConfigManager, parent=None):
        super().__init__(parent)
        self._config = config
        self.setStyleSheet("background: transparent;")
        self._setup_ui()
        self._populate()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 8, 20, 12)
        root.setSpacing(0)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setVerticalSpacing(8)
        form.setHorizontalSpacing(10)

        def _shadow(w, blur=2, offset=1):
            s = QGraphicsDropShadowEffect()
            s.setBlurRadius(blur)
            s.setColor(QColor(0, 0, 0, 80))
            s.setOffset(offset, offset)
            w.setGraphicsEffect(s)

        def _lbl(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setFixedWidth(72)
            lbl.setStyleSheet(
                "color: rgba(255,255,255,0.55); font-size: 12px; font-weight: 600;"
                "background: transparent;"
            )
            _shadow(lbl)
            return lbl

        # API Key
        self._api_input = QLineEdit()
        self._api_input.setEchoMode(QLineEdit.Password)
        self._api_input.setPlaceholderText("请输入 API Key")
        self._api_input.setStyleSheet(_INPUT_STYLE)
        form.addRow(_lbl("API Key"), self._api_input)

        api_hint = QLabel("保存后不可查看，仅可覆盖")
        api_hint.setStyleSheet(
            "color: rgba(255,255,255,0.25); font-size: 10px; background: transparent;"
        )
        _shadow(api_hint)
        form.addRow(None, api_hint)

        # 刷新间隔 (QLineEdit + 单位后缀取代 QSpinBox)
        row_w = QWidget()
        row_w.setStyleSheet("background: transparent;")
        row_layout = QHBoxLayout(row_w)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(6)

        self._interval_input = QLineEdit()
        self._interval_input.setStyleSheet(_INPUT_STYLE)
        self._interval_input.setFixedWidth(56)
        row_layout.addWidget(self._interval_input)

        unit = QLabel("分钟 (1-1440)")
        unit.setStyleSheet("color: rgba(255,255,255,0.35); font-size: 10px; background: transparent;")
        _shadow(unit)
        row_layout.addWidget(unit)
        row_layout.addStretch()
        form.addRow(_lbl("刷新间隔"), row_w)

        # 黄灯阈值
        self._yellow_input = QLineEdit()
        self._yellow_input.setStyleSheet(_INPUT_STYLE)
        self._yellow_input.setFixedWidth(72)
        form.addRow(_lbl("黄灯告警 ¥"), self._yellow_input)

        # 红灯阈值
        self._red_input = QLineEdit()
        self._red_input.setStyleSheet(_INPUT_STYLE)
        self._red_input.setFixedWidth(72)
        form.addRow(_lbl("红灯告警 ¥"), self._red_input)

        # 开机自启
        self._autostart_cb = QCheckBox("开机自动启动")
        self._autostart_cb.setStyleSheet("""
            QCheckBox {
                color: rgba(255,255,255,0.6); font-size: 12px; font-weight: 600;
                background: transparent; spacing: 6px;
            }
            QCheckBox::indicator {
                width: 16px; height: 16px;
                border-radius: 3px;
                border: 1.5px solid rgba(255,255,255,0.25);
                background: rgba(255,255,255,0.05);
            }
            QCheckBox::indicator:checked {
                background: rgba(255,255,255,0.2);
                border-color: rgba(255,255,255,0.4);
            }
        """)
        form.addRow(None, self._autostart_cb)

        root.addLayout(form)

        # 错误提示
        self._error_label = QLabel()
        self._error_label.setStyleSheet(
            "color: #FF6B6B; font-size: 12px; font-weight: 600;"
            "background: transparent; padding: 4px 0;"
        )
        _shadow(self._error_label)
        self._error_label.hide()
        root.addWidget(self._error_label)

        root.addStretch()

        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.setMinimumHeight(28)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255,255,255,0.08);
                color: rgba(255,255,255,0.65);
                border: 1px solid rgba(255,255,255,0.1);
                border-radius: 4px; font-size: 12px; font-weight: 600;
                padding: 4px 16px;
            }
            QPushButton:hover { background: rgba(255,255,255,0.14); }
        """)
        cancel_btn.clicked.connect(self._on_cancel)
        btn_layout.addWidget(cancel_btn)

        save_btn = QPushButton("保存")
        save_btn.setMinimumHeight(28)
        save_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255,255,255,0.15);
                color: rgba(255,255,255,0.9);
                border: 1px solid rgba(255,255,255,0.2);
                border-radius: 4px; font-size: 12px; font-weight: 600;
                padding: 4px 16px;
            }
            QPushButton:hover { background: rgba(255,255,255,0.25); }
        """)
        save_btn.clicked.connect(self._on_save)
        btn_layout.addWidget(save_btn)

        root.addLayout(btn_layout)

    def _populate(self) -> None:
        has_key = bool(self._config.api_key)
        if has_key:
            self._api_input.setText("••••••••••••")
            self._api_input.setPlaceholderText("已保存 · 输入新密钥覆盖")
        self._interval_input.setText(str(self._config.refresh_interval))
        self._yellow_input.setText(str(self._config.threshold_yellow))
        self._red_input.setText(str(self._config.threshold_red))
        self._autostart_cb.setChecked(self._config.auto_start)

    def _on_save(self) -> None:
        self._error_label.hide()

        # 验证
        try:
            interval = int(self._interval_input.text())
            if not 1 <= interval <= 1440:
                raise ValueError
        except ValueError:
            self._show_error("刷新间隔须为 1-1440 的整数")
            return

        try:
            yellow = float(self._yellow_input.text())
            red = float(self._red_input.text())
        except ValueError:
            self._show_error("告警阈值必须为数字")
            return

        if red >= yellow:
            self._show_error("红色阈值必须小于黄色阈值")
            return

        raw = self._api_input.text().strip()
        if raw and raw != "••••••••••••":
            new_key = raw
        else:
            new_key = self._config.api_key

        self._config.update({
            "api_key": new_key,
            "refresh_interval_minutes": interval,
            "warning_threshold_yellow": yellow,
            "warning_threshold_red": red,
            "auto_start": self._autostart_cb.isChecked(),
        })
        set_autostart(self._autostart_cb.isChecked())

        if new_key:
            self._api_input.setText("••••••••••••")

        self.settings_saved.emit()

    def _on_cancel(self) -> None:
        self._populate()
        self._error_label.hide()
        self.settings_cancelled.emit()

    def _show_error(self, msg: str) -> None:
        self._error_label.setText(f"⚠ {msg}")
        self._error_label.show()
