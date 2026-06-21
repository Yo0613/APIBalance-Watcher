"""
DeepSeek API 客户端 — 查询账户余额。

从 FastAPIProject/app.py 移植（第 514–554 行）。
"""

import json
from typing import Optional

import requests

BALANCE_URL = "https://api.deepseek.com/user/balance"


class DeepSeekClient:
    """调用 DeepSeek /user/balance 端点获取账户余额。"""

    def __init__(self, api_key: str = ""):
        self.api_key = api_key

    def fetch_balance(self) -> tuple[Optional[dict], Optional[str]]:
        """查询账户余额。

        Returns:
            (balance_data, error_message) — 成功时 error 为 None，
            失败时 data 为 None。
        """
        if not self.api_key.strip():
            return None, "API Key 未配置"

        try:
            resp = requests.get(
                BALANCE_URL,
                headers={
                    "Accept": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                },
                timeout=15,
            )
        except requests.Timeout:
            return None, "连接超时"
        except requests.ConnectionError:
            return None, "网络连接失败"
        except requests.RequestException as exc:
            return None, f"请求异常: {exc}"

        if resp.status_code == 401:
            return None, "API Key 无效 (401)"
        if resp.status_code == 403:
            return None, "访问被拒绝 (403)"
        if not resp.ok:
            return None, f"HTTP {resp.status_code}"

        try:
            return resp.json(), None
        except json.JSONDecodeError:
            return None, "响应解析失败"
