"""TUI 会话状态与线刷模式定义。"""

from __future__ import annotations

import re
from enum import Enum
from pathlib import Path

__all__ = ["FlashMode", "Session", "_sanitize_dirname"]


class FlashMode(Enum):
    """一加线刷模式（决定目标槽位、是否重建逻辑分区、是否仅在 FastbootD 内刷写）。

    · NORMAL：只刷当前槽，不重建逻辑分区（常规升级/降级）。
    · STRONG：只刷当前槽，强制重建逻辑分区（修复 super / COW / 逻辑分区扩容失败）。
    · RELOCK：刷到另一槽并重建逻辑分区（回锁前将双槽洗回原厂，防 A/B 槽不一致）。
    · FBD_ONLY：仅 FastbootD 救砖——无法进入 bootloader、仅剩 FastbootD 时，
      只重建并刷写 super 内逻辑分区，绝不触碰 bootloader 侧，也不 reboot bootloader。
    """

    NORMAL = "normal"
    STRONG = "strong"
    RELOCK = "relock"
    FBD_ONLY = "fbd_only"

    @property
    def label(self) -> str:
        return {
            FlashMode.NORMAL: "普通线刷",
            FlashMode.STRONG: "强力线刷",
            FlashMode.RELOCK: "回锁线刷",
            FlashMode.FBD_ONLY: "仅FBD救砖",
        }[self]

    @property
    def to_opposite_slot(self) -> bool:
        return self is FlashMode.RELOCK

    @property
    def is_fbd_only(self) -> bool:
        return self is FlashMode.FBD_ONLY

    @property
    def recreate_logical(self) -> bool:
        # 强力/回锁/仅FBD 均需重建逻辑分区，防止大镜像（如 my_stock）触发 super 空间不足；
        # 普通线刷直接覆盖，失败时会明确提示改用强力线刷。
        return self is not FlashMode.NORMAL


def _sanitize_dirname(name: str) -> str:
    """把版本号/文件名整理成安全的目录名。

    去掉路径分隔符和 shell 敏感字符，保留字母数字与 ``. _ -``。
    例如 ``PJZ110_16.0.5.1201(CN01)`` → ``PJZ110_16.0.5.1201_CN01``。
    """
    cleaned = re.sub(r"[^\w.\-]+", "_", name.strip())
    cleaned = cleaned.strip("._-")
    return cleaned or "unnamed"


class Session:
    """交互式菜单会话状态。"""

    def __init__(self, *, desktop_mode: bool = False) -> None:
        from ..device.tools import (
            default_data_root,
            default_dir,
            is_system_deb_install,
            load_config,
        )

        self._desktop_mode = desktop_mode
        self.package: Path | None = None
        self.work_dir: Path = default_dir("work", desktop_mode=desktop_mode)
        self._cached_version: str | None = None
        self._cached_version_for: str | None = None
        self._cached_info = None
        self._cached_info_for: str | None = None

        cfg = load_config()
        # 免安装终端 CLI 版保持原有逻辑：允许使用 config.json 中的 work_dir；
        # .deb 与桌面 GUI 版统一使用自定义 data_dir，忽略历史相对 work_dir
        if not (desktop_mode or is_system_deb_install()):
            if wd := cfg.get("work_dir"):
                p = Path(wd).expanduser()
                if p.is_absolute() or default_data_root() is None:
                    self.work_dir = p
        last = cfg.get("last_package")
        if last and Path(last).exists():
            self.package = Path(last)

    def sync_data_root(self) -> None:
        """在用户更新自定义数据目录后实时同步会话的 work_dir。"""
        from ..device.tools import default_dir

        self.work_dir = default_dir("work", desktop_mode=self._desktop_mode)

    @property
    def image_dir(self) -> Path | None:
        """解包产物目录（优先按包内版本号命名，避免不同版本包互相覆盖）。"""
        from ..device.tools import default_data_root

        if not self.package:
            return None
        names = self._image_dir_names()
        bases = (
            (self.work_dir,)
            if default_data_root(desktop_mode=self._desktop_mode) is not None
            else (self.work_dir, Path("unpacked"))
        )
        for name in names:
            for base in bases:
                c = base / name
                if c.exists() and any(c.glob("*.img")):
                    return c
        return self.work_dir / names[0]

    def _image_dir_names(self) -> list[str]:
        names: list[str] = []
        ver = self._package_version()
        if ver:
            names.append(_sanitize_dirname(ver))
        stem = self.package.stem if self.package else ""
        if stem:
            names.append(_sanitize_dirname(stem))
        return names or ["unnamed"]

    def _package_version(self) -> str | None:
        info = self.package_info()
        return info.version_name if info else None

    def package_info(self):
        """解析并缓存当前 ROM 包信息（路径未变时直接复用）。"""
        key = str(self.package) if self.package else None
        if key == self._cached_info_for:
            return self._cached_info
        self._cached_info_for = key
        self._cached_info = None
        if self.package and Path(self.package).exists():
            try:
                from ..core.package import inspect_package

                self._cached_info = inspect_package(Path(self.package))
            except Exception:  # noqa: BLE001
                self._cached_info = None
        return self._cached_info

    @property
    def unpacked(self) -> bool:
        d = self.image_dir
        return bool(d and d.exists() and any(d.glob("*.img")))

    def save_state(self) -> None:
        from ..device.tools import default_dir, is_system_deb_install, load_config, save_config

        try:
            cfg = load_config()
            if self.package:
                cfg["last_package"] = str(self.package)
            if self._desktop_mode or is_system_deb_install():
                # .deb 与桌面版统一由 data_dir 管理，不写单独的 work_dir
                cfg.pop("work_dir", None)
            elif self.work_dir != default_dir("work"):
                cfg["work_dir"] = str(self.work_dir)
            elif cfg.get("work_dir") == "work":
                cfg.pop("work_dir", None)
            save_config(cfg)
        except OSError:
            pass
