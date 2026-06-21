"""
Nuitka 构建脚本 — 将 APIBalance-Watcher 编译为独立 Windows 可执行文件。

用法:
    python build.py

如 Nuitka 遇到 PySide6 兼容性问题，回退方案：
    python build_pyinstaller.py
"""

import subprocess
import sys
import os


def build_nuitka() -> None:
    """使用 Nuitka 编译独立可执行文件。"""
    project_root = os.path.dirname(os.path.abspath(__file__))

    cmd = [
        sys.executable, "-m", "nuitka",
        "--standalone",
        "--windows-console-mode=disable",
        "--enable-plugin=pyside6",
        f"--include-data-dir={os.path.join(project_root, 'app', 'resources')}=app/resources",
        "--output-dir=dist",
        "--output-filename=APIBalanceWatcher.exe",
        "--windows-icon-from-ico=" + os.path.join(project_root, "app", "resources", "ds1.png"),
        os.path.join(project_root, "main.py"),
    ]

    print("[Nuitka] 开始编译...")
    print("[Nuitka] 命令:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    print("[Nuitka] 编译完成 → dist/APIBalanceWatcher.exe")


if __name__ == "__main__":
    build_nuitka()
