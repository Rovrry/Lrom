"""Lrom 桌面端本地 HTTP / SSE 服务（纯标准库实现，仅监听 127.0.0.1）。

安全边界：
  · 仅绑定 127.0.0.1 随机空闲端口，绝不暴露到局域网；
  · 每次启动生成 256-bit 随机 ``X-Lrom-Token``，所有 ``/api/*`` 请求必须校验；
  · 静态页面 ``index.html`` 在响应时动态注入 ``<meta name="lrom-token">``；
  · 高危写入接口（线刷 / 解锁 / 回锁）强制校验显式确认字段并先过 ARB 熔断拦截。
"""

from __future__ import annotations

import json
import mimetypes
import os
import queue
import secrets
import shutil
import subprocess
import threading
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from .. import __version__
from ..core.arb import parse_xbl_config
from ..core.arb_db import ArbRisk, check_arb_risk
from ..core.backup import detect_root_prefix, device_label, new_session_dir
from ..core.edl_db import check_edl_risk
from ..core.flash import FlashExecutor, diagnose_fbd, dry_run_report, preflight, repair_fbd
from ..core.fulldump import DEFAULT_EXCLUDE, full_dump
from ..core.manager_fetch import MANAGER_SOURCES, download_asset, fetch_latest_release, pick_asset
from ..core.package import Severity, Verdict, check_device_match, inspect_package
from ..core.plan import _classify_partition, build_plan
from ..core.uninstall import UninstallOptions, detect_install_info, execute_uninstall
from ..core.unpack import prune_other_unpacked, unpack_package, write_index
from ..device.monitor import DeviceMonitor
from ..device.runner import AdbRunner, FastbootRunner
from ..device.selfcheck import Level, run_selfcheck
from ..device.tools import (
    CONFIG_PATH,
    default_data_root,
    ensure_data_dirs,
    is_system_deb_install,
    set_configured_data_dir,
)
from ..tui.session import FlashMode, Session
from .tasks import TaskContext, TaskManager

STATIC_DIR = Path(__file__).resolve().parent / "static"


class DesktopBackend:
    """桌面端应用状态与业务编排层（可独立用于单元测试，不依赖 GTK）。"""

    def __init__(
        self,
        *,
        start_monitor: bool = True,
        file_dialog_cb: Callable[[str], str | None] | None = None,
        folder_dialog_cb: Callable[[str, str | None], str | None] | None = None,
    ) -> None:
        self.token = secrets.token_urlsafe(32)
        ensure_data_dirs(desktop_mode=True)
        self.sess = Session(desktop_mode=True)
        self.tasks = TaskManager()
        self.file_dialog_cb = file_dialog_cb
        self.folder_dialog_cb = folder_dialog_cb
        self.mon: DeviceMonitor | None = None
        if start_monitor:
            self.mon = DeviceMonitor(interval=1.5, on_change=self._on_device_change)
            self.mon.start()

    def _data_root(self) -> Path | None:
        return default_data_root(desktop_mode=True)

    def _require_data_dir(self) -> Path:
        root = self._data_root()
        if root is None:
            raise ValueError(
                "请先设置自定义数据目录（将统一用于存放解包 work/、Root 文件 root-work/ 与分区备份 backups/）。"
            )
        ensure_data_dirs(desktop_mode=True)
        self.sess.sync_data_root()
        return root

    def _paths_dict(self) -> dict[str, Any]:
        root = self._data_root()
        return {
            "configured": root is not None,
            "data_dir": str(root) if root is not None else "",
            "work_dir": str(root / "work") if root is not None else "",
            "root_work_dir": str(root / "root-work") if root is not None else "",
            "backups_dir": str(root / "backups") if root is not None else "",
            "suggested_data_dir": str(Path.home() / "Lrom"),
            "config_path": str(CONFIG_PATH),
            "is_deb": is_system_deb_install(),
        }

    def set_data_dir(self, raw_path: str) -> dict[str, Any]:
        set_configured_data_dir(raw_path)
        self.sess.sync_data_root()
        self.tasks._broadcast({"type": "state", "state": self.get_state()})
        return self._paths_dict()

    def open_folder(self, raw_path: str | None = None) -> dict[str, Any]:
        root = self._require_data_dir().resolve()
        if raw_path:
            target = Path(os.path.expanduser(raw_path.strip())).resolve()
            if target != root and root not in target.parents:
                raise ValueError("仅允许打开当前自定义数据目录或其子目录。")
        else:
            target = root
        target.mkdir(parents=True, exist_ok=True)
        opener = shutil.which("xdg-open")
        if not opener:
            raise RuntimeError(f"系统未安装 xdg-open，请手动打开目录：{target}")
        subprocess.Popen(
            [opener, str(target)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return {"ok": True, "path": str(target)}

    def close(self) -> None:
        if self.mon is not None:
            self.mon.stop()

    def _on_device_change(self, snap) -> None:
        self.tasks._broadcast({"type": "device", "device": self._device_dict(snap)})

    def _device_dict(self, snap) -> dict[str, Any]:
        if not snap or not snap.present:
            return {
                "present": False,
                "mode": "",
                "serial": "",
                "model": "",
                "codename": "",
                "slot": "",
                "build_id": "",
                "android_version": "",
                "locked": "",
            }
        return {
            "present": True,
            "mode": snap.mode,
            "serial": snap.serial,
            "model": snap.model,
            "codename": snap.codename,
            "slot": snap.slot,
            "build_id": snap.build_id,
            "android_version": snap.android_version,
            "locked": snap.locked,
        }

    def _package_dict(self) -> dict[str, Any] | None:
        if not self.sess.package:
            return None
        info = self.sess.package_info()
        size_bytes = 0
        try:
            size_bytes = self.sess.package.stat().st_size
        except OSError:
            pass
        img_count = 0
        if self.sess.unpacked and self.sess.image_dir:
            img_count = len(list(self.sess.image_dir.glob("*.img")))
        out: dict[str, Any] = {
            "path": str(self.sess.package),
            "name": self.sess.package.name,
            "size_bytes": size_bytes,
            "unpacked": self.sess.unpacked,
            "image_dir": str(self.sess.image_dir) if self.sess.image_dir else "",
            "unpacked_count": img_count,
        }
        if info:
            out.update(
                {
                    "kind": info.kind.value,
                    "verdict": info.verdict.value,
                    "flashable": info.verdict is Verdict.FLASHABLE,
                    "product_name": info.product_name or "",
                    "pre_device": info.pre_device or "",
                    "version_name": info.version_name or "",
                    "display_os_version": info.display_os_version or "",
                    "android_version": info.android_version or "",
                    "security_patch": info.security_patch or "",
                    "ota_type": info.ota_type or "",
                    "partition_count": len(info.manifest.partitions) if info.manifest else 0,
                }
            )
        return out

    def get_state(self) -> dict[str, Any]:
        snap = self.mon.snapshot if self.mon is not None else None
        return {
            "version": __version__,
            "device": self._device_dict(snap),
            "package": self._package_dict(),
            "active_task": self.tasks.active_task(),
            "recent_tasks": self.tasks.list_tasks()[:8],
            "manager_sources": [
                {"key": s.key, "label": s.label, "repo": s.repo}
                for s in MANAGER_SOURCES.values()
            ],
            "paths": self._paths_dict(),
        }

    def refresh_device(self) -> dict[str, Any]:
        if self.mon is not None:
            snap = self.mon.refresh_now()
            return self._device_dict(snap)
        return self._device_dict(None)

    def get_selfcheck(self) -> dict[str, Any]:
        items = run_selfcheck()
        rows = [
            {
                "key": it.key,
                "level": it.level.value,
                "title": it.title,
                "detail": it.detail,
                "fix": it.fix,
            }
            for it in items
        ]
        errors = sum(1 for it in items if it.level is Level.ERROR)
        warns = sum(1 for it in items if it.level is Level.WARN)
        return {"ok": errors == 0, "errors": errors, "warns": warns, "items": rows}

    def _device_match_findings(self, info) -> tuple[list[dict[str, str]], bool]:
        """核对 ROM 包与当前连接设备是否匹配，返回 (条目列表, 是否存在硬阻止)。"""
        items: list[dict[str, str]] = []
        blocked = False
        snap = self.mon.snapshot if self.mon is not None else None
        if snap and snap.present and (snap.codename or snap.model):
            for f in check_device_match(info, snap.codename or "", snap.model or None):
                items.append({"severity": f.severity.value, "message": f.message})
                if f.severity is Severity.BLOCKER:
                    blocked = True
        return items, blocked

    def inspect_rom(self, raw_path: str) -> dict[str, Any]:
        path = Path(os.path.expanduser(raw_path.strip().strip("'\"")))
        info = inspect_package(path)
        if path.exists():
            self.sess.package = path
            self.sess.save_state()

        partitions: list[dict[str, Any]] = []
        if info.manifest:
            bs = info.manifest.block_size
            parts = sorted(
                info.manifest.partitions,
                key=lambda p: p.size_bytes(bs),
                reverse=True,
            )
            for p in parts:
                phase, risk, reason = _classify_partition(p.name)
                partitions.append(
                    {
                        "name": p.name,
                        "size_bytes": p.size_bytes(bs),
                        "ops": len(p.operations),
                        "op_types": sorted(t.label for t in p.op_types),
                        "needs_source": p.needs_source_data,
                        "phase": phase.value,
                        "risk": risk.value,
                        "reason": reason,
                    }
                )

        findings = [
            {"severity": f.severity.value, "message": f.message}
            for f in info.findings
        ]

        device_match, device_blocked = self._device_match_findings(info)
        package_flashable = info.verdict is Verdict.FLASHABLE
        if device_blocked:
            verdict_text = Verdict.MODEL_MISMATCH.value
            flashable = False
        else:
            verdict_text = info.verdict.value
            flashable = package_flashable

        return {
            "package": self._package_dict(),
            "verdict": verdict_text,
            "flashable": flashable,
            "package_flashable": package_flashable,
            "device_blocked": device_blocked,
            "findings": findings,
            "device_match": device_match,
            "partitions": partitions,
        }

    def check_arb(self, payload: dict[str, Any]) -> dict[str, Any]:
        snap = self.mon.snapshot if self.mon is not None else None
        info = self.sess.package_info() if self.sess.package else None

        model_code = (
            payload.get("model_code")
            or (snap.model if snap and snap.present and snap.model else None)
            or (info.product_name if info else None)
        )
        codename = (
            payload.get("codename")
            or (snap.codename if snap and snap.present and snap.codename else None)
            or (info.pre_device if info else None)
        )
        pkg_ver = payload.get("package_version") or (info.version_name if info else None)
        dev_ver = payload.get("device_version") or (
            snap.build_id if snap and snap.present and snap.build_id else None
        )

        arb_res = check_arb_risk(
            package_version=pkg_ver,
            device_version=dev_ver,
            model_code=model_code,
            codename=codename,
        )
        edl_res = check_edl_risk(
            package_version=pkg_ver,
            device_version=dev_ver,
            model_code=model_code,
            codename=codename,
        )

        xbl_info = None
        if self.sess.image_dir:
            xbl_path = self.sess.image_dir / "xbl_config.img"
            if xbl_path.exists():
                try:
                    parsed = parse_xbl_config(xbl_path.read_bytes())
                    xbl_info = {
                        "arb": parsed.arb,
                        "major": parsed.major,
                        "minor": parsed.minor,
                        "path": str(xbl_path),
                    }
                except Exception:  # noqa: BLE001
                    pass

        return {
            "model_code": model_code or "",
            "codename": codename or "",
            "package_version": pkg_ver or "",
            "device_version": dev_ver or "",
            "arb": {
                "risk": arb_res.risk.value,
                "blocks": arb_res.blocks,
                "message": arb_res.message,
                "details": arb_res.details,
            },
            "edl": {
                "risk": edl_res.risk.value,
                "dangerous": edl_res.is_dangerous,
                "message": edl_res.message,
                "details": edl_res.details,
            },
            "xbl_config": xbl_info,
        }

    def dry_run_flash(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.sess.package:
            raise ValueError("尚未选择一加全量 ROM 包。")
        info = self.sess.package_info()
        if not info or not info.manifest or info.verdict is not Verdict.FLASHABLE:
            raise ValueError("当前包不是可线刷的完整全量 OTA 包。")

        mode_val = payload.get("mode", "normal")
        mode = FlashMode(mode_val)
        include = payload.get("partitions") or None
        snap = self.mon.snapshot if self.mon is not None else None
        plan = build_plan(
            info.manifest,
            package_path=str(self.sess.package),
            device_model=snap.model if snap and snap.present and snap.model else info.product_name,
            device_codename=snap.codename if snap and snap.present and snap.codename else info.pre_device,
            slot=snap.slot if snap and snap.present and snap.slot else None,
            include=include,
        )
        root = self._data_root()
        img_dir = self.sess.image_dir or ((root / "work") if root is not None else self.sess.work_dir)
        issues = preflight(plan, img_dir)
        report = dry_run_report(plan, img_dir)
        arb = self.check_arb({})
        device_match, device_blocked = self._device_match_findings(info)

        return {
            "mode": mode.value,
            "mode_label": mode.label,
            "recreate_logical": mode.recreate_logical,
            "to_opposite_slot": mode.to_opposite_slot,
            "fbd_only": mode.is_fbd_only,
            "plan": plan.to_json(),
            "issues": [{"severity": i.severity, "message": i.message} for i in issues],
            "report": report,
            "arb": arb["arb"],
            "edl": arb["edl"],
            "device_blocked": device_blocked,
            "device_match": device_match,
        }

    def start_unpack(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._require_data_dir()
        raw_path = payload.get("path") or (str(self.sess.package) if self.sess.package else "")
        if not raw_path:
            raise ValueError("请先选择一加全量 ROM 包。")
        pkg_path = Path(os.path.expanduser(raw_path.strip().strip("'\"")))
        info = inspect_package(pkg_path)
        if info.verdict is not Verdict.FLASHABLE or not info.manifest:
            raise ValueError(f"拒绝解包：{info.verdict.value}")
        self.sess.package = pkg_path
        self.sess.save_state()
        out_dir = self.sess.image_dir or (self.sess.work_dir / pkg_path.stem)
        wanted = payload.get("partitions") or None
        prune_old = bool(payload.get("prune_old", True))
        total_parts = len(wanted) if wanted else len(info.manifest.partitions)

        def _job(ctx: TaskContext) -> dict[str, Any]:
            ctx.log(f"开始解包：{pkg_path.name} -> {out_dir}")
            done_count = 0

            def _on_res(res) -> None:
                nonlocal done_count
                done_count += 1
                ratio = done_count / max(1, total_parts)
                ctx.set_progress(ratio, f"已解包 {res.partition}.img ({done_count}/{total_parts})")
                if res.ok:
                    ctx.log(f"[OK] {res.partition}.img ({res.size_mb:.1f} MB)", "ok")
                else:
                    ctx.log(f"[ERR] {res.partition}: {res.error}", "error")

            results = unpack_package(
                pkg_path,
                out_dir,
                partitions=wanted,
                result_cb=_on_res,
            )
            write_index(results, out_dir)
            if prune_old:
                removed = prune_other_unpacked(out_dir, [self.sess.work_dir])
                for d in removed:
                    ctx.log(f"已清理旧解包目录：{d}", "info")
            ok_n = sum(1 for r in results if r.ok)
            ctx.log(f"解包完成：{ok_n}/{len(results)} 个分区镜像已写入 {out_dir}", "ok")
            return {"out_dir": str(out_dir), "ok": ok_n, "total": len(results)}

        rec = self.tasks.start("unpack", f"解包 {pkg_path.name}", _job)
        return rec.to_dict()

    def start_flash(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not payload.get("confirmed"):
            raise ValueError("高危操作必须完成二次确认后才允许执行。")
        if not self.sess.package or not self.sess.unpacked or not self.sess.image_dir:
            raise ValueError("请先选择并解包一加全量 ROM 包。")
        info = self.sess.package_info()
        if not info or not info.manifest or info.verdict is not Verdict.FLASHABLE:
            raise ValueError("当前包不可用于线刷。")

        device_match, device_blocked = self._device_match_findings(info)
        if device_blocked:
            reasons = "；".join(
                m["message"] for m in device_match if m["severity"] == Severity.BLOCKER.value
            )
            raise ValueError(f"型号不匹配，已硬阻止刷写：{reasons}")

        arb_info = self.check_arb({})
        if arb_info["arb"]["blocks"] and not payload.get("force_arb"):
            raise ValueError(f"ARB 熔断保护已拦截：{arb_info['arb']['message']}")

        mode = FlashMode(payload.get("mode", "normal"))
        wipe_data = bool(payload.get("wipe", False))
        include = payload.get("partitions") or None
        snap = self.mon.snapshot if self.mon is not None else None
        target_slot = None
        if mode.to_opposite_slot and snap and snap.slot in ("a", "b"):
            target_slot = "b" if snap.slot == "a" else "a"

        plan = build_plan(
            info.manifest,
            package_path=str(self.sess.package),
            device_model=snap.model if snap and snap.present and snap.model else info.product_name,
            device_codename=snap.codename if snap and snap.present and snap.codename else info.pre_device,
            slot=target_slot or (snap.slot if snap and snap.present and snap.slot else None),
            include=include,
        )
        img_dir = self.sess.image_dir

        def _job(ctx: TaskContext) -> dict[str, Any]:
            total_ops = max(1, len(plan.active_ops))
            done = 0

            def _on_step(sr) -> None:
                nonlocal done
                done += 1
                ctx.set_progress(min(0.99, done / total_ops), f"{sr.partition}: {sr.status.value}")
                lvl = "ok" if sr.status.value == "ok" else ("warn" if sr.status.value in ("skipped", "locked") else "error")
                ctx.log(f"[{sr.status.value.upper()}] {sr.partition} {sr.message}".strip(), lvl)
                if sr.recovery_hint:
                    ctx.log(f"建议：{sr.recovery_hint}", "warn")

            ex = FlashExecutor(
                plan,
                img_dir,
                fb=FastbootRunner(),
                adb=AdbRunner(),
                dry_run=False,
                wipe_data=wipe_data,
                recreate_logical=mode.recreate_logical,
                fbd_only=mode.is_fbd_only,
                target_slot=target_slot,
                on_step=_on_step,
                on_notice=lambda msg: ctx.log(msg, "info"),
            )
            ctx.log(f"开始执行 {mode.label}（共 {total_ops} 个分区，刷写完成后绝不自动重启）", "info")
            res = ex.run()
            if not res.ok:
                raise RuntimeError(res.error or "刷写过程中出现失败，已安全中止。")
            ctx.log(
                "刷写全部完成！Lrom 不会自动重启设备：若本次为降级请先清空 userdata，确认无误后再手动重启。",
                "ok",
            )
            return {"ok": res.ok, "elapsed": round(res.elapsed, 1), "steps": len(res.steps)}

        rec = self.tasks.start("flash", f"{mode.label} · {self.sess.package.name}", _job)
        return rec.to_dict()

    def start_backup(self, payload: dict[str, Any]) -> dict[str, Any]:
        if payload.get("out_dir"):
            out_root = Path(os.path.expanduser(str(payload["out_dir"])))
        else:
            out_root = self._require_data_dir() / "backups"
        include_super = bool(payload.get("include_super", False))
        snap = self.mon.snapshot if self.mon is not None else None
        label = device_label(
            snap.model if snap and snap.present else None,
            snap.codename if snap and snap.present else None,
        )

        def _job(ctx: TaskContext) -> dict[str, Any]:
            adb = AdbRunner()
            root_prefix = detect_root_prefix(adb)
            if not root_prefix:
                raise RuntimeError("未检测到设备 root 权限（需要 adb + su），无法执行字库全量备份。")
            out_dir = new_session_dir(out_root, label)
            exclude = DEFAULT_EXCLUDE if include_super else (DEFAULT_EXCLUDE | frozenset({"super"}))
            ctx.log(f"开始全量备份（含 GPT + RawProgram XML）-> {out_dir}", "info")
            done_n = 0

            def _on_res(name: str, ok: bool, detail: str, elapsed: float) -> None:
                nonlocal done_n
                done_n += 1
                ctx.set_progress(min(0.95, done_n / 60.0), f"{name} ({detail})")
                ctx.log(
                    f"[{'OK' if ok else 'ERR'}] {name} · {detail} ({elapsed:.1f}s)",
                    "ok" if ok else "error",
                )

            res = full_dump(
                adb,
                out_dir,
                root_prefix=root_prefix,
                exclude=exclude,
                on_result=_on_res,
                on_notice=lambda m: ctx.log(m, "info"),
            )
            if not res.ok:
                raise RuntimeError(
                    "; ".join(res.warnings) or f"部分分区备份失败：{', '.join(res.failed[:5])}"
                )
            ctx.log(f"备份完成：共导出 {len(res.dumped)} 个分区至 {out_dir}", "ok")
            return {
                "backup_dir": str(out_dir),
                "ok": len(res.dumped),
                "skipped": len(res.skipped),
                "failed": len(res.failed),
            }

        rec = self.tasks.start("backup", "设备分区全量备份 (root)", _job)
        return rec.to_dict()

    def start_fetch_manager(self, payload: dict[str, Any]) -> dict[str, Any]:
        source = payload.get("source", "ksu")
        channel = payload.get("channel", "stable")
        if source not in MANAGER_SOURCES:
            raise ValueError(f"未知的 Root 管理器来源：{source}")
        out_dir = self._require_data_dir() / "root-work"

        def _job(ctx: TaskContext) -> dict[str, Any]:
            src = MANAGER_SOURCES[source]
            ctx.log(f"查询 GitHub Releases：{src.repo}（渠道：{channel}，强制 HTTPS + SHA-256）")
            rel = fetch_latest_release(src, include_prerelease=(channel == "beta"))
            asset = pick_asset(src, rel)
            ctx.log(f"匹配到资产：{asset.name} ({asset.size / 1e6:.2f} MB)")
            saved = download_asset(
                asset,
                out_dir,
                on_progress=lambda dl, tot: ctx.set_progress(
                    dl / max(1, tot), f"下载 {asset.name}"
                ),
            )
            ctx.log(f"[OK] 下载并校验 SHA-256 通过：{saved}", "ok")
            return {"path": str(saved), "tag": rel.tag, "name": asset.name}

        rec = self.tasks.start("fetch-manager", f"下载 {MANAGER_SOURCES[source].label}", _job)
        return rec.to_dict()

    def reboot_device(self, target: str) -> dict[str, Any]:
        if target not in ("system", "bootloader", "fastboot", "recovery"):
            raise ValueError(f"不支持的重启目标：{target}")
        snap = self.mon.snapshot if self.mon is not None else None
        if not snap or not snap.present:
            raise ValueError("当前未检测到已连接的设备。")

        if snap.mode == "adb":
            adb = AdbRunner()
            args = ["reboot"] if target == "system" else ["reboot", target]
            res = adb.run(*args, timeout=20)
            if res.exit_code != 0:
                raise RuntimeError(res.stderr.strip() or res.stdout.strip() or "ADB 重启失败")
        elif snap.mode in ("fastboot", "fastbootd"):
            fb = FastbootRunner()
            args = ["reboot"] if target == "system" else ["reboot", target]
            res = fb.run(*args, timeout=20)
            if not fb.ok(res):
                raise RuntimeError(res.stderr.strip() or res.stdout.strip() or "Fastboot 重启失败")
        else:
            raise ValueError(f"设备处于 {snap.mode} 状态，无法直接发送重启指令。")

        return {"ok": True, "target": target}

    def run_fbd_diagnose(self) -> dict[str, Any]:
        diag = diagnose_fbd(fb=FastbootRunner(), adb=AdbRunner())
        return {
            "state": diag.state.value,
            "recommendation": diag.recommendation.value,
            "lines": diag.to_lines(),
            "notes": diag.notes,
        }

    def start_repair_fbd(self) -> dict[str, Any]:
        if not self.sess.unpacked or not self.sess.image_dir:
            raise ValueError("请先解包一加全量 ROM 包，确保包含 recovery.img。")
        img_dir = self.sess.image_dir

        def _job(ctx: TaskContext) -> dict[str, Any]:
            res = repair_fbd(
                img_dir,
                fb=FastbootRunner(),
                on_notice=lambda m: ctx.log(m, "info"),
            )
            if not res.ok:
                raise RuntimeError(res.error or "修复 FastbootD 失败")
            ctx.log("修复 FastbootD 完成，已尝试刷回 recovery。", "ok")
            return {"ok": True}

        rec = self.tasks.start("repair-fbd", "修复 FastbootD（刷回 recovery）", _job)
        return rec.to_dict()

    def get_uninstall_info(self) -> dict[str, Any]:
        return detect_install_info(desktop_mode=True).to_dict()

    def start_uninstall(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not payload.get("confirmed"):
            raise ValueError("卸载操作必须经过二次确认后才能执行。")

        opts = UninstallOptions(
            remove_deb=bool(payload.get("remove_deb", False)),
            remove_path_link=bool(payload.get("remove_path_link", True)),
            remove_config=bool(payload.get("remove_config", True)),
            remove_work=bool(payload.get("remove_work", False)),
            remove_root_work=bool(payload.get("remove_root_work", False)),
            dry_run=bool(payload.get("dry_run", False)),
            use_pkexec=True,
        )

        def _job(ctx: TaskContext) -> dict[str, Any]:
            ctx.log("开始安全卸载 Lrom（backups/ 备份目录永久受保护）...", "info")
            res = execute_uninstall(
                opts,
                desktop_mode=True,
                on_log=lambda m, lvl: ctx.log(m, lvl),
            )
            if not res.ok:
                raise RuntimeError("；".join(res.errors) or "卸载过程中出现错误")
            ctx.log("卸载流程已完成。", "ok")
            return res.to_dict()

        rec = self.tasks.start("uninstall", "安全卸载 Lrom", _job)
        return rec.to_dict()


def start_desktop_server(
    backend: DesktopBackend,
    *,
    static_dir: Path | None = None,
    port: int = 0,
) -> tuple[ThreadingHTTPServer, int]:
    """启动绑定 127.0.0.1 的本地 HTTP/SSE 服务。"""
    assets_dir = static_dir or STATIC_DIR

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # 静默标准访问日志

        def _send_json(self, code: int, data: dict[str, Any]) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(min(length, 2 << 20))
            return json.loads(raw.decode("utf-8")) if raw else {}

        def _check_token(self) -> bool:
            header_tok = self.headers.get("X-Lrom-Token", "")
            parsed = urllib.parse.urlsplit(self.path)
            qs_tok = urllib.parse.parse_qs(parsed.query).get("token", [""])[0]
            tok = header_tok or qs_tok
            return bool(tok) and secrets.compare_digest(tok, backend.token)

        def _serve_static(self, req_path: str) -> None:
            clean = req_path.lstrip("/") or "index.html"
            target = (assets_dir / clean).resolve()
            root = assets_dir.resolve()
            if not str(target).startswith(str(root)) or not target.is_file():
                target = root / "index.html"
            if not target.is_file():
                body = (
                    "Lrom 前端尚未构建。请先运行：cd frontend && pnpm install && pnpm build"
                ).encode("utf-8")
                self.send_response(HTTPStatus.SERVICE_UNAVAILABLE)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            raw = target.read_bytes()
            if target.name == "index.html":
                html = raw.decode("utf-8")
                meta = f'<meta name="lrom-token" content="{backend.token}">'
                html = html.replace("</head>", f"  {meta}\n</head>", 1)
                raw = html.encode("utf-8")
                ctype = "text/html; charset=utf-8"

            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _serve_sse(self) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()

            q = backend.tasks.subscribe()
            try:
                init_ev = json.dumps({"type": "state", "state": backend.get_state()}, ensure_ascii=False)
                self.wfile.write(f"data: {init_ev}\n\n".encode("utf-8"))
                self.wfile.flush()
                while True:
                    try:
                        ev = q.get(timeout=15.0)
                        line = json.dumps(ev, ensure_ascii=False)
                        self.wfile.write(f"data: {line}\n\n".encode("utf-8"))
                    except queue.Empty:
                        self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                backend.tasks.unsubscribe(q)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            if path.startswith("/api/"):
                if not self._check_token():
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "无效的会话令牌"})
                    return
                if path == "/api/events":
                    self._serve_sse()
                    return
                try:
                    if path == "/api/state":
                        self._send_json(HTTPStatus.OK, backend.get_state())
                    elif path == "/api/selfcheck":
                        self._send_json(HTTPStatus.OK, backend.get_selfcheck())
                    elif path == "/api/uninstall/info":
                        self._send_json(HTTPStatus.OK, backend.get_uninstall_info())
                    elif path.startswith("/api/tasks/"):
                        tid = path.split("/")[-1]
                        task = backend.tasks.get_task(tid)
                        if task is None:
                            self._send_json(HTTPStatus.NOT_FOUND, {"error": "任务不存在"})
                        else:
                            self._send_json(HTTPStatus.OK, task)
                    else:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "接口不存在"})
                except Exception as exc:  # noqa: BLE001
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            self._serve_static(path)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            if not path.startswith("/api/"):
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not Found"})
                return
            if not self._check_token():
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "无效的会话令牌"})
                return

            try:
                body = self._read_json()
                if path == "/api/device/refresh":
                    self._send_json(HTTPStatus.OK, {"device": backend.refresh_device()})
                elif path == "/api/dialog/open-rom":
                    if backend.file_dialog_cb is None:
                        self._send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": "当前未运行在原生桌面窗口中，请直接输入文件路径"},
                        )
                    else:
                        picked = backend.file_dialog_cb("选择一加全量 ROM 包 (.zip)")
                        self._send_json(HTTPStatus.OK, {"path": picked or ""})
                elif path == "/api/dialog/select-folder":
                    if backend.folder_dialog_cb is None:
                        self._send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"error": "当前未运行在原生桌面窗口中，请直接输入目录绝对路径"},
                        )
                    else:
                        initial = str(body.get("initial_dir") or "").strip() or None
                        picked = backend.folder_dialog_cb("选择 Lrom 统一数据目录", initial)
                        self._send_json(HTTPStatus.OK, {"path": picked or ""})
                elif path == "/api/dialog/open-folder":
                    raw_target = str(body.get("path") or "").strip() or None
                    self._send_json(HTTPStatus.OK, backend.open_folder(raw_target))
                elif path == "/api/settings/data-dir":
                    paths = backend.set_data_dir(str(body.get("path", "")))
                    self._send_json(HTTPStatus.OK, {"paths": paths})
                elif path == "/api/package/inspect":
                    self._send_json(HTTPStatus.OK, backend.inspect_rom(str(body.get("path", ""))))
                elif path == "/api/package/unpack":
                    self._send_json(HTTPStatus.OK, backend.start_unpack(body))
                elif path == "/api/arb/check":
                    self._send_json(HTTPStatus.OK, backend.check_arb(body))
                elif path == "/api/flash/dry-run":
                    self._send_json(HTTPStatus.OK, backend.dry_run_flash(body))
                elif path == "/api/flash/execute":
                    self._send_json(HTTPStatus.OK, backend.start_flash(body))
                elif path == "/api/backup/run":
                    self._send_json(HTTPStatus.OK, backend.start_backup(body))
                elif path == "/api/root/fetch-manager":
                    self._send_json(HTTPStatus.OK, backend.start_fetch_manager(body))
                elif path == "/api/device/reboot":
                    self._send_json(
                        HTTPStatus.OK, backend.reboot_device(str(body.get("target", "system")))
                    )
                elif path == "/api/fbd/diagnose":
                    self._send_json(HTTPStatus.OK, backend.run_fbd_diagnose())
                elif path == "/api/fbd/repair":
                    self._send_json(HTTPStatus.OK, backend.start_repair_fbd())
                elif path == "/api/uninstall/execute":
                    self._send_json(HTTPStatus.OK, backend.start_uninstall(body))
                elif path == "/api/tasks/cancel":
                    self._send_json(HTTPStatus.OK, {"cancelled": backend.tasks.cancel_active()})
                else:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "接口不存在"})
            except Exception as exc:  # noqa: BLE001
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.daemon_threads = True
    actual_port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, name="lrom-desktop-http", daemon=True)
    t.start()
    return httpd, actual_port
