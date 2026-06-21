# ADR 0001: 使用 SetWindowCompositionAttribute 实现亚克力毛玻璃

## 状态

已采纳

## 日期

2026-06-21

## 背景

DeepSeek 余额监控助手需要高斯模糊磨砂毛玻璃窗口质感。PySide6 本身不提供模糊 API，需借助 Windows 平台能力实现。

## 决策

使用 `SetWindowCompositionAttribute` + `ACCENT_ENABLE_BLURBEHIND` 实现实时亚克力效果。

## 考虑的方案

| 方案 | 效果 | 理由 |
|------|------|------|
| ✅ **SetWindowCompositionAttribute** | 实时高斯模糊 + 磨砂纹理，与 Windows 11 原生应用一致 | 效果最好，API 虽未文档化但自 Win10 1803 以来已稳定使用多年 |
| ❌ DwmEnableBlurBehindWindow | 实时模糊但无磨砂感 | 效果偏「透明」而非「毛玻璃」，DWM API 已半废弃 |
| ❌ 纯 Qt 截图+模糊 | 非实时，窗口移动后背景错位 | 体验差，性能差 |
| ❌ QtWin.enableBlurBehindWindow | 一行代码但仅有模糊无纹理 | 效果不够精致 |

## 影响

- 仅支持 Windows 10 1803 及以上版本
- 需要 ctypes 调用 Win32 API
- 窗口必须使用 frameless + layered 属性
- Nuitka 打包时需确保 ctypes 调用正常
