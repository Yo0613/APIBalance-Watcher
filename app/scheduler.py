"""
定时刷新调度器 — QTimer 驱动 + QThread 执行 HTTP 请求。

从 FastAPIProject/app.py 移植后台刷新逻辑（第 986–1121 行），
用 Qt 信号/槽替代 daemon 线程轮询。
"""

from datetime import date, datetime
from typing import Optional

from PySide6.QtCore import QObject, QTimer, Signal, QThread

from .api import DeepSeekClient
from .storage import ConfigManager

# ── 图标颜色常量 ─────────────────────────────────────────────────

YELLOW = (255, 200, 0)
RED = (255, 50, 50)
GRAY = (158, 158, 158)
BLUE = None  # 原始 DeepSeek 蓝，不需要染色


# ── RefreshWorker ────────────────────────────────────────────────


class RefreshWorker(QObject):
    """在子线程中执行一次 API 查询，完成后通过信号返回结果。"""

    finished = Signal(object, object)   # (balance_data, error)

    def __init__(self, api_key: str):
        super().__init__()
        self._api_key = api_key

    def run(self) -> None:
        """在 QThread 中执行 HTTP 请求。"""
        client = DeepSeekClient(self._api_key)
        data, error = client.fetch_balance()
        self.finished.emit(data, error)


# ── RefreshScheduler ─────────────────────────────────────────────


class RefreshScheduler(QObject):
    """管理定时刷新、午夜快照、告警状态机、今日消耗计算。

    Signals:
        refresh_done(dict): 每次刷新完成时发射，携带完整状态字典。
        alert_triggered(str, str): 告警触发时发射 (title, body)。
    """

    refresh_done = Signal(dict)
    alert_triggered = Signal(str, str)

    def __init__(self, config: ConfigManager):
        super().__init__()
        self._config = config

        # 可变状态
        self.balance_data: Optional[dict] = None
        self.today_usage: Optional[float] = None
        self.last_error: Optional[str] = None
        self.icon_color: tuple | None = GRAY

        # 告警去重标志
        self._alert_fired_yellow = False
        self._alert_fired_red = False

        # 日期变更检测
        self._current_date = date.today()

        # 定时器
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._do_refresh)

        # 工作线程（懒创建）
        self._worker: Optional[RefreshWorker] = None
        self._thread: Optional[QThread] = None

    # ── 公共 API ──────────────────────────────────────────────

    def start(self) -> None:
        """启动定时刷新（按配置的间隔）。"""
        self.refresh_now()

    def restart(self, interval_minutes: int) -> None:
        """用新的间隔重启定时器。"""
        self._timer.stop()
        self._schedule_next(interval_minutes)

    def refresh_now(self) -> None:
        """立即执行一次刷新。"""
        self._timer.stop()
        self._do_refresh()

    # ── 内部逻辑 ──────────────────────────────────────────────

    def _schedule_next(self, interval_minutes: int | None = None) -> None:
        """安排下一次刷新。"""
        if interval_minutes is None:
            interval_minutes = self._config.refresh_interval
        ms = interval_minutes * 60 * 1000
        self._timer.start(ms)

    def _do_refresh(self) -> None:
        """执行一次完整的刷新周期。"""
        # 1. 检测日期变更
        today = date.today()
        if today != self._current_date:
            self._current_date = today
            self._maybe_save_daily_snapshot()
            self._alert_fired_yellow = False
            self._alert_fired_red = False

        # 2. 在工作线程中查询 API
        self._worker = RefreshWorker(self._config.api_key)
        self._thread = QThread()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_result)
        self._worker.finished.connect(self._thread.quit)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.start()

    def _on_result(self, data: Optional[dict], error: Optional[str]) -> None:
        """处理 API 查询结果。"""
        if error:
            self.last_error = error
            self._config.set("last_error", error)
        else:
            self.last_error = None
            self.balance_data = data
            self._config.set("last_error", None)
            self._config.set("last_refresh_time",
                             datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

            self._maybe_save_daily_snapshot()

            info_list = data.get("balance_infos", []) if data else []
            if info_list:
                total = float(info_list[0].get("total_balance", "0"))
                self.today_usage = self._compute_today_usage(total)
                self._config.set("last_balance",
                                 info_list[0].get("total_balance"))
                self._check_alerts(total)

            is_available = (data or {}).get("is_available", False) if data else False
            self.icon_color = self._determine_icon_color(
                is_available, self.last_error is not None)

        # 发射刷新完成信号
        self.refresh_done.emit({
            "balance_data": self.balance_data,
            "today_usage": self.today_usage,
            "last_error": self.last_error,
            "icon_color": self.icon_color,
            "last_refresh": self._config.get("last_refresh_time"),
        })

        # 安排下一次刷新
        self._schedule_next()

    # ── 今日消耗 ──────────────────────────────────────────────

    def _compute_today_usage(self, current_total: float) -> Optional[float]:
        """从每日快照基线计算今日花费。"""
        today_str = date.today().isoformat()
        snapshots = self._config.get("snapshots", {})

        today_val = snapshots.get(today_str)
        if today_val is not None:
            return max(0.0, float(today_val) - current_total)

        past = sorted((d for d in snapshots if d < today_str), reverse=True)
        if past:
            return max(0.0, float(snapshots[past[0]]) - current_total)

        return None

    def _maybe_save_daily_snapshot(self) -> None:
        """如果是新的一天首次刷新，保存余额快照。"""
        today_str = date.today().isoformat()
        snapshots = dict(self._config.get("snapshots", {}))

        if today_str in snapshots:
            return

        if self.balance_data:
            info_list = self.balance_data.get("balance_infos", [])
            if info_list:
                snapshots[today_str] = info_list[0].get("total_balance", "0")
                keep = sorted(snapshots.keys(), reverse=True)[:32]
                self._config.set("snapshots",
                                 {k: snapshots[k] for k in keep})

    # ── 告警状态机 ────────────────────────────────────────────

    def _check_alerts(self, total_balance: float) -> None:
        """检查余额阈值，按状态机触发/解除告警。"""
        yellow = self._config.threshold_yellow
        red = self._config.threshold_red

        if total_balance <= red and not self._alert_fired_red:
            self._alert_fired_red = True
            self._alert_fired_yellow = True
            self.alert_triggered.emit(
                "⚠ 余额严重不足",
                f"当前余额 ¥{total_balance:.2f}，已低于 ¥{red:.2f} 告警线",
            )
        elif red < total_balance <= yellow and not self._alert_fired_yellow:
            self._alert_fired_yellow = True
            self.alert_triggered.emit(
                "⚡ 余额偏低",
                f"当前余额 ¥{total_balance:.2f}，已低于 ¥{yellow:.2f} 告警线",
            )

        # 恢复到阈值上方时重置标志
        if total_balance > yellow:
            self._alert_fired_yellow = False
            self._alert_fired_red = False
        elif total_balance > red:
            self._alert_fired_red = False

    # ── 图标颜色判定 ──────────────────────────────────────────

    def _determine_icon_color(self, is_available: bool,
                              has_error: bool) -> tuple | None:
        """根据当前状态返回托盘图标的 RGB 颜色。"""
        if has_error or not self._config.configured:
            return GRAY
        if not is_available:
            return GRAY
        if self.balance_data:
            info_list = self.balance_data.get("balance_infos", [])
            if info_list:
                total = float(info_list[0].get("total_balance", "0"))
                if total <= self._config.threshold_red:
                    return RED
                if total <= self._config.threshold_yellow:
                    return YELLOW
        return BLUE  # 原始 DeepSeek 蓝
