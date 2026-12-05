"""Lrom 安全卸载核心（桌面端与 CLI 共用）。

安全红线：
  1. 只允许清理白名单内的 Lrom 自身路径（配置、PATH 软链、本地 .venv、
     以及用户显式勾选的临时解包 work/ 或 root-work/）；
  2. **绝不删除 backups/（含本机不可再生的 OCDT / persist / 基带备份）**；
  3. 绝不卸载系统全局的 adb / fastboot / python3；
  4. 仅在明确检测到 .deb 安装且用户确认时，调用 pkexec/sudo 卸载 lrom 软件包本身。
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from ..device.tools import CONFIG_PATH, default_data_root

__all__ = [
    "PathEntry",
    "InstallInfo",
    "UninstallOptions",
    "UninstallResult",
    "detect_install_info",
    "execute_uninstall",
]


@dataclass
class PathEntry:
    key: str
    label: str
    path: str
    exists: bool
    size_bytes: int = 0
    protected: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "path": self.path,
            "exists": self.exists,
            "size_bytes": self.size_bytes,
            "protected": self.protected,
        }


@dataclass
class InstallInfo:
    """探测到的当前 Lrom 安装形态与可清理项。"""

    mode: str  # "deb" | "path_venv" | "portable"
    mode_label: str
    deb_installed: bool
    items: list[PathEntry] = field(default_factory=list)
    protected_backups: PathEntry | None = None
    repo_dir: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "mode_label": self.mode_label,
            "deb_installed": self.deb_installed,
            "items": [it.to_dict() for it in self.items],
            "protected_backups": self.protected_backups.to_dict() if self.protected_backups else None,
            "repo_dir": self.repo_dir,
        }


@dataclass
class UninstallOptions:
    remove_deb: bool = False
    remove_path_link: bool = True
    remove_config: bool = True
    remove_work: bool = False
    remove_root_work: bool = False
    dry_run: bool = False
    use_pkexec: bool = True


@dataclass
class UninstallResult:
    ok: bool = True
    removed: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "removed": self.removed,
            "skipped": self.skipped,
            "errors": self.errors,
            "notes": self.notes,
        }


def _dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_symlink() or path.is_file():
        try:
            return path.lstat().st_size
        except OSError:
            return 0
    total = 0
    try:
        for root, _dirs, files in os.walk(path, followlinks=False):
            for name in files:
                try:
                    total += (Path(root) / name).lstat().st_size
                except OSError:
                    pass
    except OSError:
        pass
    return total


def _is_deb_installed() -> bool:
    if Path(__file__).resolve().as_posix().startswith("/usr/lib/lrom/"):
        return True
    if not shutil.which("dpkg-query"):
        return False
    try:
        p = subprocess.run(
            ["dpkg-query", "-W", "-f=${Status}", "lrom"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return p.returncode == 0 and "install ok installed" in (p.stdout or "")
    except Exception:  # noqa: BLE001
        return False


def _default_work_base(repo_root: Path | None, *, desktop_mode: bool = False) -> Path | None:
    if repo_root is not None:
        return repo_root
    data_root = default_data_root(desktop_mode=desktop_mode)
    if data_root is not None:
        return data_root
    if desktop_mode or Path(__file__).resolve().as_posix().startswith("/usr/lib/lrom/"):
        return None
    pkg_dir = Path(__file__).resolve()
    # 免安装便携版 / 源码目录：<repo>/src/lrom/core/uninstall.py
    return pkg_dir.parents[3]


def detect_install_info(
    *,
    repo_root: Path | None = None,
    home_dir: Path | None = None,
    config_dir: Path | None = None,
    deb_installed_override: bool | None = None,
    desktop_mode: bool = False,
) -> InstallInfo:
    """探测当前 Lrom 的安装形态与可安全清理的路径清单。"""
    home = home_dir or Path.home()
    cfg_dir = config_dir or CONFIG_PATH.parent
    base = _default_work_base(repo_root, desktop_mode=desktop_mode)

    deb_installed = (
        deb_installed_override if deb_installed_override is not None else _is_deb_installed()
    )
    path_link = home / ".local" / "bin" / "lrom"
    venv_dir = (base / ".venv") if base is not None else None
    work_dir = (base / "work") if base is not None else None
    root_work_dir = (base / "root-work") if base is not None else None
    backups_dir = (base / "backups") if base is not None else None

    has_path_or_venv = (
        path_link.is_symlink()
        or path_link.exists()
        or (venv_dir is not None and venv_dir.is_dir())
    )

    if deb_installed:
        mode = "deb"
        mode_label = "Debian 软件包 (.deb 安装)"
    elif has_path_or_venv:
        mode = "path_venv"
        mode_label = "源码目录 + PATH 链接"
    else:
        mode = "portable"
        mode_label = "免安装便携版（直接运行）"

    items = [
        PathEntry(
            key="config",
            label="用户配置文件（上次 ROM 路径与工具偏好）",
            path=str(cfg_dir),
            exists=cfg_dir.exists(),
            size_bytes=_dir_size(cfg_dir),
        ),
        PathEntry(
            key="path_link",
            label="用户 PATH 启动软链（~/.local/bin/lrom）",
            path=str(path_link),
            exists=path_link.is_symlink() or path_link.exists(),
            size_bytes=_dir_size(path_link),
        ),
        PathEntry(
            key="venv",
            label="本地 Python 虚拟环境（.venv）",
            path=str(venv_dir) if venv_dir is not None else "",
            exists=bool(venv_dir and venv_dir.is_dir()),
            size_bytes=_dir_size(venv_dir) if venv_dir is not None else 0,
        ),
        PathEntry(
            key="work",
            label="临时解包镜像目录（work/）",
            path=str(work_dir) if work_dir is not None else "",
            exists=bool(work_dir and work_dir.is_dir()),
            size_bytes=_dir_size(work_dir) if work_dir is not None else 0,
        ),
        PathEntry(
            key="root_work",
            label="Root 临时目录（root-work/，含原厂 init_boot 留存）",
            path=str(root_work_dir) if root_work_dir is not None else "",
            exists=bool(root_work_dir and root_work_dir.is_dir()),
            size_bytes=_dir_size(root_work_dir) if root_work_dir is not None else 0,
        ),
    ]

    protected_backups = PathEntry(
        key="backups",
        label="设备分区备份目录（backups/，含不可再生 OCDT/字库，永久保护）",
        path=str(backups_dir) if backups_dir is not None else "",
        exists=bool(backups_dir and backups_dir.is_dir()),
        size_bytes=_dir_size(backups_dir) if backups_dir is not None else 0,
        protected=True,
    )

    return InstallInfo(
        mode=mode,
        mode_label=mode_label,
        deb_installed=deb_installed,
        items=items,
        protected_backups=protected_backups,
        repo_dir=str(base) if base is not None else "",
    )


def _safe_remove_path(path: Path, *, dry_run: bool) -> bool:
    if not (path.exists() or path.is_symlink()):
        return False
    if dry_run:
        return True
    if path.is_symlink() or path.is_file():
        path.unlink()
    else:
        shutil.rmtree(path)
    return True


def execute_uninstall(
    options: UninstallOptions,
    *,
    repo_root: Path | None = None,
    home_dir: Path | None = None,
    config_dir: Path | None = None,
    deb_installed_override: bool | None = None,
    desktop_mode: bool = False,
    on_log: Callable[[str, str], None] | None = None,
) -> UninstallResult:
    """按用户勾选安全卸载 Lrom 自身与所选缓存，绝不触碰 backups/。"""
    info = detect_install_info(
        repo_root=repo_root,
        home_dir=home_dir,
        config_dir=config_dir,
        deb_installed_override=deb_installed_override,
        desktop_mode=desktop_mode,
    )
    res = UninstallResult()

    def _emit(msg: str, level: str = "info") -> None:
        if on_log:
            on_log(msg, level)

    by_key = {it.key: Path(it.path) for it in info.items if it.path}
    plan_targets: list[tuple[str, bool]] = [
        ("path_link", options.remove_path_link),
        ("venv", options.remove_path_link),
        ("config", options.remove_config),
        ("work", options.remove_work),
        ("root_work", options.remove_root_work),
    ]

    for key, enabled in plan_targets:
        target = by_key.get(key)
        if target is None:
            continue
        if not enabled:
            res.skipped.append(f"{key}: {target}")
            continue
        if not (target.exists() or target.is_symlink()):
            continue
        try:
            prefix = "[预演] 将移除" if options.dry_run else "已移除"
            _safe_remove_path(target, dry_run=options.dry_run)
            res.removed.append(str(target))
            _emit(f"{prefix}: {target}", "ok")
        except OSError as exc:
            msg = f"移除 {target} 失败：{exc}"
            res.errors.append(msg)
            res.ok = False
            _emit(msg, "error")

    if info.protected_backups and info.protected_backups.exists:
        note = f"已保护备份目录（未删除）：{info.protected_backups.path}"
        res.notes.append(note)
        _emit(note, "info")

    if options.remove_deb:
        if not info.deb_installed:
            res.notes.append("当前未安装 lrom .deb 软件包，跳过 apt 卸载。")
        elif options.dry_run:
            cmd = ["pkexec" if options.use_pkexec else "sudo", "apt-get", "purge", "-y", "lrom"]
            note = f"[预演] 将执行：{' '.join(cmd)}"
            res.notes.append(note)
            _emit(note, "info")
        else:
            elevator = "pkexec" if options.use_pkexec else "sudo"
            if not shutil.which(elevator):
                msg = f"未找到提权工具 {elevator}，请在终端手动执行：sudo apt-get purge -y lrom"
                res.errors.append(msg)
                res.ok = False
                _emit(msg, "error")
            else:
                _emit(f"正在调用系统授权卸载 lrom 软件包（{elevator} apt-get purge -y lrom）...", "info")
                proc = subprocess.run(
                    [elevator, "apt-get", "purge", "-y", "lrom"],
                    capture_output=True,
                    text=True,
                    timeout=180,
                    check=False,
                )
                if proc.returncode == 0:
                    res.removed.append("deb:lrom")
                    _emit("已通过 apt 卸载 lrom 软件包。", "ok")
                else:
                    detail = (proc.stderr or proc.stdout or f"退出码 {proc.returncode}").strip()
                    msg = f"卸载 .deb 软件包未完成：{detail}"
                    res.errors.append(msg)
                    res.ok = False
                    _emit(msg, "error")

    if info.mode == "portable":
        note = f"免安装版无需系统卸载；如需彻底删除程序文件，请直接删除目录：{info.repo_dir}"
        res.notes.append(note)
        _emit(note, "info")

    return res
