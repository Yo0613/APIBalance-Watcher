# APIBalance-Watcher

轻量级 Windows 桌面工具，实时监控 DeepSeek API 账户余额，常驻系统托盘，亚克力毛玻璃弹窗界面。

---

## 功能特性

- **余额实时监控** — 按可配间隔（默认 10 分钟）自动查询 DeepSeek 账户余额
- **亚克力毛玻璃界面** — Windows 11 高斯模糊磨砂玻璃弹窗，圆角设计
- **系统托盘集成** — 单击图标弹出余额面板，抽屉式动画从任务栏滑出
- **两级告警** — 黄色（余额偏低）和红色（严重不足），触发 Windows 系统通知
- **每日用量统计** — 午夜快照自动计算当日消耗
- **API Key 安全存储** — Windows DPAPI 加密，与当前用户账户绑定，他人无法解密
- **开机自启**

---

## 安装

### 环境要求

- Windows 10 1803+ 或 Windows 11
- Python 3.10+

### 从源码运行

```bash
git clone https://github.com/Yo0613/APIBalance-Watcher.git
cd APIBalance-Watcher
pip install -r requirements.txt
python main.py
```

### 编译为独立 exe

```bash
python build.py
# 输出路径: dist/APIBalanceWatcher.exe
```

---

## 使用

1. 运行 `python main.py`，右下角出现鲸鱼图标（灰色 = 未配置）
2. 右键图标 → **设置**
3. 填入 [DeepSeek API Key](https://platform.deepseek.com/api_keys)
4. 根据需要调整刷新间隔和告警阈值
5. 点击 **保存**

| 操作 | 方式 |
|------|------|
| 查看余额 | 鼠标悬停托盘图标 |
| 查看详情 | 单击图标弹出面板 |
| 设置 | 右键 → 设置 |
| 手动刷新 | 右键 → 立即刷新 |
| 退出 | 右键 → 退出 |

### 图标颜色说明

| 颜色 | 含义 |
|------|------|
| 🔵 蓝色 | 余额充足，高于黄灯告警线 |
| 🟡 黄色 | 余额低于黄灯阈值，建议关注 |
| 🔴 红色 | 余额低于红灯阈值，建议尽快充值 |
| ⚪ 灰色 | 网络异常 / API Key 无效 / 未配置 |

---

## 技术栈

- **UI**: PySide6 + Windows DWM 亚克力模糊
- **加密**: Windows DPAPI (CryptProtectData)
- **通知**: winotify
- **图标处理**: Pillow
- **打包**: Nuitka

---

## 数据安全

- API Key 通过 Windows DPAPI 加密存储，仅当前 Windows 账户可解密
- 配置文件位于 `%APPDATA%\APIBalanceWatcher\config.json`
- 仅与 `api.deepseek.com` 通信，使用 HTTPS 加密
- 无任何数据上传或遥测

---

## 许可证

MIT © 2026
