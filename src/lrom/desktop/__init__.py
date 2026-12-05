"""Lrom 桌面端（Python 本地 API + GTK/WebKitGTK 原生桌面窗口）。"""

from __future__ import annotations

__all__ = ["launch_desktop"]


def launch_desktop() -> int:
    from .window import run_window

    return run_window()
