"""GTK3 + WebKit2GTK 4.1 原生桌面窗口壳（仅依赖系统内置 python3-gi / gir1.2-webkit2-4.1）。"""

from __future__ import annotations

import os
import signal
import sys
import threading
from pathlib import Path

from .. import __version__
from .server import STATIC_DIR, DesktopBackend, start_desktop_server


def run_window() -> int:
    try:
        import gi

        gi.require_version("Gdk", "3.0")
        gi.require_version("Gtk", "3.0")
        gi.require_version("WebKit2", "4.1")
        from gi.repository import Gdk, GLib, Gtk, WebKit2
    except Exception as exc:  # noqa: BLE001
        print(
            "错误：缺少系统 GTK / WebKitGTK 运行库。\n"
            "Debian / Ubuntu 安装命令：\n"
            "  sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1\n"
            f"详细原因：{exc}",
            file=sys.stderr,
        )
        return 1

    window_holder: list[Gtk.Window] = []

    def _open_rom_dialog(title: str) -> str | None:
        done = threading.Event()
        result: list[str | None] = [None]

        def _show() -> bool:
            parent = window_holder[0] if window_holder else None
            dlg = Gtk.FileChooserDialog(
                title=title,
                parent=parent,
                action=Gtk.FileChooserAction.OPEN,
            )
            dlg.add_buttons(
                Gtk.STOCK_CANCEL,
                Gtk.ResponseType.CANCEL,
                Gtk.STOCK_OPEN,
                Gtk.ResponseType.OK,
            )
            flt = Gtk.FileFilter()
            flt.set_name("一加全量 ROM 包 (*.zip)")
            flt.add_pattern("*.zip")
            flt.add_pattern("*.ZIP")
            dlg.add_filter(flt)

            flt_all = Gtk.FileFilter()
            flt_all.set_name("所有文件")
            flt_all.add_pattern("*")
            dlg.add_filter(flt_all)

            if dlg.run() == Gtk.ResponseType.OK:
                result[0] = dlg.get_filename()
            dlg.destroy()
            done.set()
            return False

        GLib.idle_add(_show)
        done.wait(timeout=300)
        return result[0]

    def _open_folder_dialog(title: str, initial_dir: str | None = None) -> str | None:
        done = threading.Event()
        result: list[str | None] = [None]

        def _show() -> bool:
            parent = window_holder[0] if window_holder else None
            dlg = Gtk.FileChooserDialog(
                title=title,
                parent=parent,
                action=Gtk.FileChooserAction.SELECT_FOLDER,
            )
            dlg.add_buttons(
                Gtk.STOCK_CANCEL,
                Gtk.ResponseType.CANCEL,
                Gtk.STOCK_OPEN,
                Gtk.ResponseType.OK,
            )
            if initial_dir:
                p = Path(initial_dir).expanduser()
                if p.is_dir():
                    dlg.set_current_folder(str(p))
                elif p.parent.is_dir():
                    dlg.set_current_folder(str(p.parent))
            if dlg.run() == Gtk.ResponseType.OK:
                result[0] = dlg.get_filename()
            dlg.destroy()
            done.set()
            return False

        GLib.idle_add(_show)
        done.wait(timeout=300)
        return result[0]

    backend = DesktopBackend(
        start_monitor=True,
        file_dialog_cb=_open_rom_dialog,
        folder_dialog_cb=_open_folder_dialog,
    )
    dev_url = os.environ.get("LROM_DEV_URL")
    httpd, port = start_desktop_server(backend, static_dir=STATIC_DIR)
    url = dev_url or f"http://127.0.0.1:{port}/"

    win = Gtk.Window(title=f"Lrom v{__version__} · 一加（OnePlus）线刷工具箱")
    win.set_default_size(1240, 800)
    win.set_size_request(960, 640)
    win.set_position(Gtk.WindowPosition.CENTER)
    window_holder.append(win)

    # 设置深色窗口背景，避免首帧白屏闪烁
    rgba = Gdk.RGBA()
    rgba.parse("#090c12")
    win.override_background_color(Gtk.StateFlags.NORMAL, rgba)

    icon_candidates = [
        Path("/usr/share/icons/hicolor/scalable/apps/lrom.svg"),
        Path(__file__).resolve().parents[3] / "packaging" / "deb" / "lrom.svg",
    ]
    for icon in icon_candidates:
        if icon.exists():
            try:
                win.set_icon_from_file(str(icon))
            except Exception:  # noqa: BLE001
                pass
            break

    webview = WebKit2.WebView()
    settings = webview.get_settings()
    settings.set_enable_developer_extras(bool(os.environ.get("LROM_DEVTOOLS")))
    settings.set_enable_smooth_scrolling(True)
    webview.set_background_color(rgba)
    webview.load_uri(url)

    win.add(webview)

    def _on_destroy(*_args) -> None:
        backend.close()
        httpd.shutdown()
        Gtk.main_quit()

    win.connect("destroy", _on_destroy)
    signal.signal(signal.SIGINT, lambda *_: GLib.idle_add(win.destroy))
    win.show_all()
    Gtk.main()
    return 0
