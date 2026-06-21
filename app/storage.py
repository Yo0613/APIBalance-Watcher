"""
ConfigManager — 配置读写、DPAPI 加密、余额快照、开机自启管理。

从 FastAPIProject/app.py 移植，适配 PySide6 架构（无 tkinter 依赖）。
"""

import base64
import json
import os
import sys

import win32crypt
import winreg

# ── 常量 ──────────────────────────────────────────────────────

APP_NAME = "APIBalanceWatcher"
APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
CONFIG_PATH = os.path.join(APP_DIR, "config.json")

AUTOSTART_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_VALUE_NAME = "APIBalanceWatcher"

DEFAULT_CONFIG = {
    "api_key": "",
    "refresh_interval_minutes": 10,
    "warning_threshold_yellow": 20.0,
    "warning_threshold_red": 5.0,
    "auto_start": False,
    "snapshots": {},
    "last_balance": None,
    "last_refresh_time": None,
    "last_error": None,
}

# ── 开机自启工具函数 ──────────────────────────────────────────


def _exe_path_for_autostart() -> str:
    """返回开机自启注册表值中使用的命令行字符串。"""
    frozen = getattr(sys, "frozen", False)
    if frozen:
        return f'"{sys.executable}"'
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if os.path.exists(pythonw):
        return f'"{pythonw}" "{os.path.abspath(sys.argv[0])}"'
    return f'"{sys.executable}" "{os.path.abspath(sys.argv[0])}"'


def set_autostart(enable: bool) -> None:
    """在 HKCU Run 注册表项中添加或移除开机自启。"""
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, AUTOSTART_REG_KEY,
            0, winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE,
        )
    except FileNotFoundError:
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, AUTOSTART_REG_KEY)

    if enable:
        winreg.SetValueEx(key, AUTOSTART_VALUE_NAME, 0, winreg.REG_SZ,
                          _exe_path_for_autostart())
    else:
        try:
            winreg.DeleteValue(key, AUTOSTART_VALUE_NAME)
        except FileNotFoundError:
            pass
    winreg.CloseKey(key)


# ── ConfigManager ─────────────────────────────────────────────


class ConfigManager:
    """读取 / 写入 %APPDATA% 中的 JSON 配置文件。

    API Key 使用 Windows DPAPI (CryptProtectData) 加密存储，
    密文与当前 Windows 用户账户绑定。只有本机此账户才能解密。
    明文 Key 永远不会写入 JSON 文件。
    """

    _KEY_FIELD = "api_key"              # 内存中的明文 Key
    _ENC_FIELD = "api_key_encrypted"    # 磁盘上的 DPAPI blob (base64)

    def __init__(self, path: str = CONFIG_PATH):
        self.path = path
        self.data = self._load()

    # ── DPAPI 辅助方法 ─────────────────────────────────────

    @staticmethod
    def _encrypt(plaintext: str) -> str:
        """DPAPI 加密 *plaintext* → base64 字符串。"""
        if not plaintext:
            return ""
        blob = win32crypt.CryptProtectData(
            plaintext.encode("utf-8"),
            "APIBalanceWatcher",
            None, None, None, 0,
        )
        return base64.b64encode(blob).decode("ascii")

    @staticmethod
    def _decrypt(ciphertext_b64: str) -> str:
        """DPAPI 解密 base64 blob → 明文字符串。"""
        if not ciphertext_b64:
            return ""
        try:
            blob = base64.b64decode(ciphertext_b64)
            _desc, plain_bytes = win32crypt.CryptUnprotectData(
                blob, None, None, None, 0,
            )
            return plain_bytes.decode("utf-8")
        except Exception:
            return ""

    # ── 持久化 ─────────────────────────────────────────────

    def _load(self) -> dict:
        """从磁盘加载配置，合并默认值，解密 API Key。"""
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        loaded = {}
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as fh:
                    loaded = json.load(fh)
            except (json.JSONDecodeError, IOError):
                pass

        merged = {**DEFAULT_CONFIG, **loaded}

        if merged.get(self._ENC_FIELD):
            merged[self._KEY_FIELD] = self._decrypt(merged[self._ENC_FIELD])

        return merged

    def save(self) -> None:
        """将配置写入磁盘，写入前加密 API Key。"""
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        payload = dict(self.data)

        if payload.get(self._KEY_FIELD):
            payload[self._ENC_FIELD] = self._encrypt(payload[self._KEY_FIELD])
        else:
            payload[self._ENC_FIELD] = ""

        payload.pop(self._KEY_FIELD, None)

        if not payload[self._ENC_FIELD]:
            payload.pop(self._ENC_FIELD, None)

        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)

    # ── 通用读写 ───────────────────────────────────────────

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def set(self, key: str, value) -> None:
        self.data[key] = value
        self.save()

    def update(self, mapping: dict) -> None:
        self.data.update(mapping)
        self.save()

    # ── 便捷属性 ───────────────────────────────────────────

    @property
    def api_key(self) -> str:
        return self.data.get(self._KEY_FIELD, "")

    @api_key.setter
    def api_key(self, value: str) -> None:
        self.data[self._KEY_FIELD] = value

    @property
    def refresh_interval(self) -> int:
        return max(1, int(self.data.get("refresh_interval_minutes", 10)))

    @property
    def threshold_yellow(self) -> float:
        return float(self.data.get("warning_threshold_yellow", 20.0))

    @property
    def threshold_red(self) -> float:
        return float(self.data.get("warning_threshold_red", 5.0))

    @property
    def auto_start(self) -> bool:
        return bool(self.data.get("auto_start", False))

    @property
    def configured(self) -> bool:
        return bool(self.api_key.strip())
