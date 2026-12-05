"""Lrom 命令行入口。"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

from . import __version__
from .device.tools import (
    default_data_root,
    default_dir,
    is_system_deb_install,
    set_configured_data_dir,
)
from .ui import (
    C,
    _style_to_bg,
    format_bytes,
    format_duration,
    format_table,
    kv_line,
    paint,
    panel,
    status,
    use_color as _use_color,
)
from .core.package import (
    PackageInfo,
    Severity,
    Verdict,
    check_device_match,
    inspect_package,
)


SEVERITY_STYLE = {
    Severity.INFO: ("··", C.BLUE),
    Severity.WARN: ("!!", C.YELLOW),
    Severity.DANGER: ("**", C.MAGENTA),
    Severity.BLOCKER: ("XX", C.RED),
}


def print_info(info: PackageInfo) -> None:
    print()
    size_mb = info.path.stat().st_size / 1e6 if info.path.exists() else 0
    card_lines = [
        kv_line("文件", str(info.path), label_width=10),
        kv_line("大小", f"{size_mb:,.0f} MB", label_width=10),
        kv_line("包类型", paint(info.kind.value, C.CYAN), label_width=10),
    ]
    if info.product_name:
        card_lines.append(kv_line("产品名", info.product_name, label_width=10))
    if info.pre_device:
        card_lines.append(kv_line("设备代号", info.pre_device, label_width=10))
    if info.display_os_version:
        card_lines.append(kv_line("显示版本", info.display_os_version, label_width=10))
    if info.version_name:
        card_lines.append(kv_line("版本名", info.version_name, label_width=10))
    if info.android_version:
        card_lines.append(kv_line("Android", info.android_version, label_width=10))
    if info.security_patch:
        card_lines.append(kv_line("安全补丁", info.security_patch, label_width=10))
    if info.ota_type:
        card_lines.append(kv_line("OTA 类型", info.ota_type, label_width=10))

    print(
        panel(
            card_lines,
            title=f"ROM 包分析 · {info.path.name}",
            border_color=C.CYAN,
            title_color=C.BOLD,
        )
    )

    if info.manifest:
        print()
        print(paint(f"  分区清单（{len(info.manifest.partitions)} 个）", C.BOLD))
        _print_partitions(info)

    print()
    print(paint("  检查结果", C.BOLD))
    for f in info.findings:
        mark, color = SEVERITY_STYLE[f.severity]
        print(f"  {paint(mark, color)} {f.message}")

    print()
    verdict_color = C.GREEN if info.verdict is Verdict.FLASHABLE else C.RED
    print(paint(f"  结论: {info.verdict.value}", verdict_color + C.BOLD))
    print()


def _print_partitions(info: PackageInfo) -> None:
    assert info.manifest
    bs = info.manifest.block_size
    parts = sorted(
        info.manifest.partitions,
        key=lambda p: p.size_bytes(bs),
        reverse=True,
    )
    rows: list[list[str]] = []
    for p in parts:
        mb = p.size_bytes(bs) / 1e6
        types = ",".join(sorted(t.label for t in p.op_types))
        flag = paint(" [需源数据]", C.RED) if p.needs_source_data else ""
        rows.append([p.name, f"{mb:,.0f}", str(len(p.operations)), f"{types}{flag}"])
    for ln in format_table(
        ["分区名", "大小(MB)", "操作数", "类型"],
        rows,
        aligns=["left", "right", "right", "left"],
    ):
        print(ln)


def cmd_inspect(args: argparse.Namespace) -> int:
    info = inspect_package(args.package)
    print_info(info)

    if not args.no_device:
        _check_against_device(info, getattr(args, 'adb_port', None))

    return 0 if info.verdict is Verdict.FLASHABLE else 1


def _check_against_device(info: PackageInfo, adb_port: int | None = None) -> None:
    from .device.discover import DeviceMode, detect

    print(paint("  设备核对", C.BOLD))
    dev = detect(adb_server_port=adb_port)
    if not dev:
        print(f"  {paint('··', C.BLUE)} 未检测到设备，跳过型号核对")
        print()
        return

    print(f"  ·· {dev.serial}  {dev.mode.value}")
    if dev.mode is not DeviceMode.ADB:
        print(f"  {paint('!!', C.YELLOW)} 设备不在 ADB 模式，无法读取型号核对")
        print()
        return

    if dev.codename:
        findings = check_device_match(info, dev.codename, dev.model)
        for f in findings:
            mark, color = SEVERITY_STYLE[f.severity]
            print(f"  {paint(mark, color)} {f.message}")
    print()


def cmd_devices(args: argparse.Namespace) -> int:
    from .device.discover import detect

    dev = detect()
    if not dev:
        print(paint("未检测到设备", C.YELLOW))
        print()
        print("排查建议:")
        print("  1. 确认数据线插在电脑上（不是充电器）")
        print("  2. 手机已开启「开发者选项 → USB 调试」")
        print("  3. 手机上确认「允许 USB 调试」弹窗")
        print("  4. 运行 lsusb 检查系统是否识别到设备")
        return 1

    print()
    print(dev.describe())
    print()
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lrom",
        description="Lrom — Linux 原生一加（OnePlus）线刷工具箱",
        epilog="不带参数运行可进入交互菜单",
    )
    p.add_argument("-V", "--version", action="version", version=f"Lrom {__version__}")

    sub = p.add_subparsers(dest="command")

    pi = sub.add_parser("inspect", help="分析 ROM 包，判断能否线刷")
    pi.add_argument("package", type=Path, help="ROM 包路径（.zip 或目录）")
    pi.add_argument("--no-device", action="store_true", help="跳过设备核对")
    pi.add_argument("--adb-port", type=int, default=None, help="adb server 端口")
    pi.set_defaults(func=cmd_inspect)

    pd = sub.add_parser("devices", help="检测连接的设备")
    pd.set_defaults(func=cmd_devices)

    psc = sub.add_parser("selfcheck", help="环境自检（adb/udev/权限）")
    psc.set_defaults(func=cmd_selfcheck)

    pb = sub.add_parser("backup", help="刷前备份关键分区（需要 root）")
    pb.add_argument(
        "--partitions",
        nargs="+",
        default=None,
        help="只备份指定分区（省略则默认全备份：设备上全部实际分区，排除 userdata/cache）",
    )
    pb.add_argument("-o", "--output", default=None, help="备份根目录（免安装版默认 backups/，.deb 版统一使用自定义数据目录）")
    pb.add_argument("--adb-port", type=int, default=None, help="adb server 端口")
    pb.set_defaults(func=cmd_backup)

    pf = sub.add_parser("fulldump", help="字库备份（全分区 + GPT + RawProgram XML，需 root）")
    pf.add_argument("-o", "--output", default=None, help="输出根目录（免安装版默认 backups/，.deb 版统一使用自定义数据目录）")
    pf.add_argument(
        "--include-super", action="store_true",
        help="包含 super（9GB+，默认排除；系统分区可由官方包重刷）",
    )
    pf.add_argument(
        "--exclude", nargs="+", default=None,
        help="额外排除的分区名（默认已排除 userdata/cache/super）",
    )
    pf.add_argument("--adb-port", type=int, default=None)
    pf.set_defaults(func=cmd_fulldump)

    pp = sub.add_parser("plan", help="生成刷写计划（不写设备）")
    pp.add_argument("package", type=Path, help="ROM 包路径")
    pp.add_argument("-o", "--output", type=Path, default=None, help="保存计划为 JSON")
    pp.add_argument("--partitions", nargs="+", default=None, help="只刷指定分区")
    pp.add_argument("--allow-dangerous", action="store_true", help="允许写入危险分区")
    pp.add_argument("--adb-port", type=int, default=None, help="adb server 端口")
    pp.set_defaults(func=cmd_plan)

    pu = sub.add_parser("unpack", help="解包 ROM 中的分区镜像")
    pu.add_argument("package", type=Path, help="ROM 包路径")
    pu.add_argument("-o", "--output", type=Path, default=None, help="输出目录")
    pu.add_argument("--partitions", nargs="+", default=None, help="只解指定分区")
    pu.add_argument("-q", "--quiet", action="store_true", help="安静模式")
    pu.set_defaults(func=cmd_unpack)

    pf = sub.add_parser("flash", help="执行刷写")
    pf.add_argument("package", type=Path, help="ROM 包路径")
    pf.add_argument(
        "-i", "--images", default="unpacked/rom", help="镜像目录（默认 unpacked/rom）"
    )
    pf.add_argument("--dry-run", action="store_true", help="预演，不写设备")
    pf.add_argument("--yes", action="store_true", help="跳过确认（危险）")
    pf.add_argument("--partitions", nargs="+", default=None, help="只刷指定分区")
    pf.add_argument("--allow-dangerous", action="store_true", help="允许写危险分区")
    pf.add_argument(
        "--no-reboot",
        action="store_true",
        help=argparse.SUPPRESS,  # 已废弃：Lrom 永不自动重启
    )
    pf.add_argument(
        "--both-slots",
        action="store_true",
        help="同时刷写 A/B 两个槽位（切换槽后不会回退到旧版本）",
    )
    pf.add_argument(
        "--no-recreate-logical",
        action="store_true",
        help="不重建逻辑分区（默认会先 delete/create，更可靠）",
    )
    pf.add_argument(
        "--force-arb",
        action="store_true",
        help="跳过 ARB 熔断拦截（降级时极度危险，可能硬砖）",
    )
    pf.add_argument(
        "--wipe",
        action="store_true",
        help="清空用户数据（恢复出厂设置，降级/救砖时使用）",
    )
    pf.add_argument("--adb-port", type=int, default=None, help="adb server 端口")
    pf.set_defaults(func=cmd_flash)

    pl = sub.add_parser(
        "relock", help="BL 回锁（高风险：自动平刷两次完整包后回锁）"
    )
    pl.add_argument("package", help="完整系统包（.zip）")
    pl.add_argument(
        "-i", "--images", default=None, help="已解包的镜像目录（省略则用包内镜像）"
    )
    pl.add_argument("--dry-run", action="store_true", help="只打印计划，不写设备")
    pl.add_argument(
        "--check-model",
        action="store_true",
        help="仅在 ADB 模式下核对包与机型是否匹配（不写设备）",
    )
    pl.add_argument(
        "--skip-flash",
        action="store_true",
        help="跳过平刷两槽，直接回锁（假定两槽已是原厂，危险）",
    )
    pl.add_argument("--yes", action="store_true", help="跳过交互确认（危险）")
    pl.add_argument("--adb-port", type=int, default=None, help="adb server 端口")
    pl.set_defaults(func=cmd_relock)

    pu = sub.add_parser(
        "unlock",
        help="BL 解锁（会清空全部数据；需先开 OEM 解锁 / 通过深度测试）",
    )
    pu.add_argument("--dry-run", action="store_true", help="只打印计划，不写设备")
    pu.add_argument("--yes", action="store_true", help="跳过交互确认（危险）")
    pu.add_argument(
        "--legacy",
        action="store_true",
        help="用旧命令 fastboot oem unlock（AOSP 8.0 之前设备）",
    )
    pu.add_argument("--adb-port", type=int, default=None, help="adb server 端口")
    pu.set_defaults(func=cmd_unlock)

    pa = sub.add_parser("arb", help="ARB 熔断检测（判断降级是否会变砖）")
    pa.add_argument(
        "-i", "--images", default="unpacked/rom", help="镜像目录（默认 unpacked/rom）"
    )
    pa.add_argument("--xbl-config", default=None, help="指定 xbl_config 镜像路径")
    pa.add_argument("--adb-port", type=int, default=None, help="adb server 端口")
    pa.set_defaults(func=cmd_arb)

    pr = sub.add_parser(
        "root",
        help="自动化 root（patch init_boot 建立 root）",
        description=(
            "自动化 root。默认用 ksud 在 PC 侧 patch init_boot，"
            "校验后刷入，最后停下等你手动重启。"
        ),
    )
    pr.add_argument(
        "-i",
        "--image",
        type=Path,
        default=None,
        help="原厂 init_boot.img 路径（默认自动在 unpacked/rom 里找）",
    )
    pr.add_argument(
        "--method",
        choices=["offline", "ksud", "app"],
        default="offline",
        help="patch 方式：offline（脱机一键，自动取 ksud 引擎，推荐）、"
        "ksud（需本地已装 ksud）、app（用手机上的 Manager 修补）",
    )
    pr.add_argument(
        "--ksud",
        default=None,
        help="自定义 ksud 引擎路径（offline 方式下可选）",
    )
    pr.add_argument(
        "--engine",
        choices=["ksu", "ksu-next"],
        default="ksu",
        help="脱机 patch 引擎（offline 方式）：ksu（KernelSU 官方）或 ksu-next（KernelSU-Next）",
    )
    pr.add_argument(
        "--partition",
        default=None,
        help="目标分区（默认 init_boot）",
    )
    pr.add_argument(
        "--flash-mode",
        choices=["fastboot", "fastbootd"],
        default=None,
        help="刷入模式：fastboot（bootloader，默认）或 fastbootd（用户空间，"
        "OCDT 损坏时用）；不指定则交互时询问",
    )
    pr.add_argument(
        "--kmi",
        default=None,
        help="手动指定 KMI（如 6.1-android14-11），默认按内核版本自动推导",
    )
    pr.add_argument(
        "--dry-run",
        action="store_true",
        help="只生成计划，不 patch、不写设备",
    )
    pr.add_argument(
        "--yes",
        action="store_true",
        help="跳过确认（危险，不推荐）",
    )
    pr.add_argument(
        "--workdir",
        default=None,
        help="工作目录，存放 patch 产物与原厂底图（免安装版默认 root-work/，.deb 版统一使用自定义数据目录）",
    )
    pr.add_argument("--adb-port", type=int, default=None, help="adb server 端口")
    pr.set_defaults(func=cmd_root)

    pm = sub.add_parser(
        "fetch-manager",
        help="下载 root 管理器 APK（**唯一的联网命令**）",
        description=(
            "从 GitHub Releases 下载最新版本的 root 管理器 APK。\n"
            "这是 Lrom 唯一会联网的功能：只访问 api.github.com / "
            "github.com，只下载文件、不执行任何远程代码，"
            "下载后强制校验 sha256。"
        ),
    )
    pm.add_argument(
        "--source",
        choices=["ksu", "ksu-next", "sukisu", "magisk"],
        default="ksu",
        help="管理器来源（默认 ksu）",
    )
    pm.add_argument(
        "--channel",
        choices=["stable", "beta"],
        default="stable",
        help="渠道：stable（正式版，默认）或 beta（测试版）",
    )
    pm.add_argument(
        "--dest",
        default=None,
        help="保存目录（免安装版默认 root-work/，.deb 版统一使用自定义数据目录）",
    )
    pm.add_argument(
        "--asset",
        default=None,
        help="手动指定 asset 文件名（自动选择有歧义时使用）",
    )
    pm.add_argument(
        "--yes",
        action="store_true",
        help="跳过下载前确认",
    )
    pm.set_defaults(func=cmd_fetch_manager)

    # data-dir（.deb 版统一自定义数据目录）
    pdd = sub.add_parser("data-dir", help="查看或设置 .deb 版的统一自定义数据目录")
    pdd.add_argument("path", nargs="?", default=None, help="自定义数据根目录绝对路径（省略则仅查看当前路径）")
    pdd.set_defaults(func=cmd_data_dir)

    # uninstall
    pu = sub.add_parser("uninstall", help="安全卸载 Lrom 本体与配置（永久保护 backups/）")
    pu.add_argument("--dry-run", action="store_true", help="只预演将清理的项目，不执行删除")
    pu.add_argument("--yes", action="store_true", help="跳过交互确认")
    pu.add_argument("--keep-config", action="store_true", help="保留 ~/.config/lrom 配置")
    pu.add_argument("--remove-work", action="store_true", help="同时清理临时解包目录 work/")
    pu.add_argument("--remove-root-work", action="store_true", help="同时清理 root-work/")
    pu.add_argument("--purge-deb", action="store_true", help="若为 .deb 安装，一并卸载软件包")
    pu.set_defaults(func=cmd_uninstall)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not getattr(args, "command", None):
        from .tui.menu import run_menu

        return run_menu()

    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\n已取消")
        return 130


if __name__ == "__main__":
    sys.exit(main())


def _resolve_cli_dir(explicit: str | Path | None, subdir: str) -> Path | None:
    """解析 CLI 输出目录：显式参数优先；.deb 未配置自定义目录时提示用户先设置；免安装版保持相对目录。"""
    if explicit is not None:
        return Path(explicit).expanduser()
    if is_system_deb_install() and default_data_root() is None:
        print()
        print(paint("  当前为 .deb 版，尚未设置统一自定义数据目录。", C.YELLOW + C.BOLD))
        print("  请先执行一次设置：")
        print(paint("    lrom data-dir /path/to/your/LromDir", C.CYAN))
        print("  或在桌面端（lrom-desktop）顶部直接选择文件夹，也可用参数显式指定目录。")
        print()
        return None
    return default_dir(subdir)


def cmd_backup(args: argparse.Namespace) -> int:
    """备份设备分区：**默认全量备份**（全部实际分区），也可用 --partitions 指定。"""
    from .core import backup as bk
    from .device.discover import DeviceMode, detect
    from .device.runner import AdbRunner

    dev = detect()
    if not dev:
        print(paint("未检测到设备", C.RED))
        return 1
    if dev.mode is not DeviceMode.ADB:
        print(paint(f"设备当前在 {dev.mode.value}，备份需要 ADB 模式", C.RED))
        return 1

    adb = AdbRunner(server_port=args.adb_port)
    adb.serial = dev.serial

    root_prefix = bk.detect_root_prefix(adb)
    if root_prefix is None:
        print(paint(" 未检测到 root，无法备份。", C.RED + C.BOLD))
        print()
        print("  备份需要读取 /dev/block/by-name/*（需 uid=0）。普通 adb shell 是")
        print("  普通用户，读不到。请在 root 管理器里【给 shell 授予 root 权限】：")
        print("    · Magisk / KernelSU / SukiSU / APatch → 超级用户 → 授权「Shell」")
        print("    · 授权后重试本命令；可用 `adb shell su -c id` 自检是否 uid=0")
        print()
        print("  说明：fastboot fetch 一加机型基本不支持，不能作为替代方案。")
        return 1
    print(paint(f" root 权限可用（{root_prefix}）", C.GREEN))

    # ── 默认全备份：枚举设备实际存在的全部分区（排除 userdata/cache）──
    if args.partitions:
        parts = list(args.partitions)
        full_mode = False
        scope = "指定分区"
    else:
        parts = bk.list_device_partitions(adb, root_prefix)
        full_mode = True
        scope = "全部分区（默认全备份，排除 userdata/cache）"
        if not parts:
            # 读不到分区表时退回精选清单，至少保证能备份关键分区
            parts = list(bk.DEFAULT_BACKUP_PARTITIONS)
            scope = "关键分区（读不到分区表，已退回精选清单）"
            print(paint(f"  ! {scope}", C.YELLOW))

    out_base = _resolve_cli_dir(args.output, "backups")
    if out_base is None:
        return 1
    out_dir = bk.new_session_dir(out_base, dev)

    needed = bk.estimate_size(adb, parts, dev.slot)
    ok, msg = bk.check_space(out_dir, needed)
    print()
    print("  " + status("info", "开始备份"))
    print(f"  备份范围 : {scope}（{len(parts)} 个分区）")
    print(f"  输出目录 : {out_dir}")
    print(f"  预计大小 : {needed / 2**30:.2f} GB（{msg}）")
    if not ok:
        print("  " + status("error", msg))
        return 1
    print()

    session = bk.BackupSession(
        out_dir=out_dir,
        device=bk.snapshot_device(adb, dev),
        started_at=__import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).isoformat(),
    )

    if full_mode:
        # 全备份时只看「关键分区」是否失败：个别冷门分区读不到不算致命，
        # 只作为提示列出，避免一次完整的全备份因某个非关键节点被整体判失败。
        critical = [
            p for p in parts
            if p in bk.DEFAULT_BACKUP_PARTITIONS and p not in bk.OPTIONAL_PARTITIONS
        ]
    else:
        critical = [p for p in parts if p not in bk.OPTIONAL_PARTITIONS]

    overall_start = time.monotonic()

    def _live(name: str, done: int, total: int, elapsed: float) -> None:
        total_txt = format_bytes(total) if total else "?"
        print(
            f"\r  {name:<18} 备份中… {format_bytes(done):>9} / {total_txt:<9}"
            f"  已用 {format_duration(elapsed)}   ",
            end="",
            flush=True,
        )

    for part in parts:
        result = bk.backup_partition_adb(
            adb, part, out_dir / f"{part}.img", slot=dev.slot,
            root_prefix=root_prefix, on_progress=_live,
        )
        session.results.append(result)
        print("\r" + " " * 80 + "\r", end="", flush=True)
        if result.ok:
            print(f"  {part:<18} {status('ok', '完成')} {result.size_mb:>8,.1f} MB")
        elif result.missing or part in bk.OPTIONAL_PARTITIONS:
            # 不同机型的分区集合不同（如某些机型无 fsg/fsc），跳过不算失败
            print(f"  {part:<18} {status('note', '跳过')} 本机无此分区")
        else:
            print(f"  {part:<18} {status('error', '失败')} {result.error}")

    total_elapsed = time.monotonic() - overall_start

    manifest = bk.write_manifest(session)
    print()
    print(f"  清单: {manifest}")

    # 只保留最新一份备份：删掉 backups/ 下其它备份会话
    try:
        removed = bk.prune_other_backups(out_dir, out_base)
        if removed:
            print(paint(f"  已清理 {len(removed)} 个旧备份（只保留本次）", C.DIM))
    except Exception:  # noqa: BLE001
        pass

    ok_parts = [r for r in session.results if r.ok]
    skipped = [r for r in session.results if r.missing]
    failed_critical = [
        r for r in session.results
        if not r.ok and not r.missing and r.partition in critical
    ]
    failed_other = [
        r for r in session.results
        if not r.ok and not r.missing and r.partition not in critical
    ]

    print()
    if not failed_critical:
        extra = f"，跳过 {len(skipped)} 个（本机无）" if skipped else ""
        print(
            "  "
            + status(
                "ok",
                f"备份完成（{len(ok_parts)} 个分区{extra}，用时 {format_duration(total_elapsed)}）",
            )
        )
        if failed_other:
            print(
                "  "
                + status(
                    "warn",
                    f"{len(failed_other)} 个非关键分区未能备份（不影响刷机退路）：",
                )
            )
            for r in failed_other[:8]:
                print(f"    · {r.partition}: {r.error}")
            if len(failed_other) > 8:
                print(f"    … 其余 {len(failed_other) - 8} 个见 backup.json")
        # OCDT 单独强调 —— 它是唯一「丢了就救不回来」的分区
        if any(r.partition == "engineering_cdt" and r.ok for r in session.results):
            print()
            print(
                "  "
                + status(
                    "important",
                    "engineering_cdt（OCDT）已备份 —— 这份文件本机独有，务必另存 U 盘/云盘",
                )
            )
            print("    恢复时**必须**用本机的 OCDT；用别机的 OCDT 会导致进不了 Fastboot。")
        return 0

    print(
        "  "
        + status(
            "error",
            f"关键分区备份失败: {', '.join(r.partition for r in failed_critical)}",
        )
    )
    print()
    print("  这些分区缺失时刷机**没有安全退路**，建议先解决再继续：")
    for r in failed_critical:
        print(f"    · {r.partition}: {r.error}")
    return 1


def cmd_fulldump(args: argparse.Namespace) -> int:
    """字库备份：全分区回读 + 主/备 GPT + RawProgram XML（需 ADB + shell root）。"""
    from .core import fulldump as fd
    from .device.discover import DeviceMode, detect
    from .device.runner import AdbRunner

    dev = detect()
    if not dev:
        print(paint("未检测到设备", C.RED))
        return 1
    if dev.mode is not DeviceMode.ADB:
        print(paint(f"设备当前在 {dev.mode.value}，字库备份需要 ADB（开机）模式", C.RED))
        print("  说明：紫罗兰官方也明确「回读分区/字库备份不能在 Fastboot 模式使用」。")
        return 1

    adb = AdbRunner(server_port=args.adb_port)
    adb.serial = dev.serial
    from .core import backup as bk

    root_prefix = bk.detect_root_prefix(adb)
    if root_prefix is None:
        print(paint(" 未检测到 root，无法做字库备份。", C.RED + C.BOLD))
        print()
        print("  读取 /dev/block 需要 uid=0。请在 root 管理器里【给 shell 授予 root 权限】：")
        print("    · Magisk / KernelSU / SukiSU / APatch → 超级用户 → 授权「Shell」")
        print("    · 自检：adb shell su -c id 应返回 uid=0")
        return 1
    print("  " + status("ok", f"root 权限可用（{root_prefix}）"))

    exclude = set(fd.DEFAULT_EXCLUDE)
    if args.include_super:
        exclude.discard("super")
    if args.exclude:
        exclude |= set(args.exclude)
    exclude = frozenset(exclude)

    out_root = _resolve_cli_dir(args.output, "backups")
    if out_root is None:
        return 1
    # 目录名 = 机型_日期（如 OPD2404_20261029-013451），便于事后按机型/时间辨认
    out_dir = out_root / f"{bk.device_label(dev)}_{_stamp()}"
    out_dir.mkdir(parents=True, exist_ok=True)

    print()
    print("  " + status("info", "开始全量备份"))
    print(f"  输出目录 : {out_dir}")
    print(f"  备份范围 : 设备全部分区（排除 {', '.join(sorted(exclude)) or '无'}）+ 主/备 GPT + RawProgram XML")
    print()

    overall_start = time.monotonic()

    def _live(name: str, done: int, total: int, elapsed: float) -> None:
        total_txt = format_bytes(total) if total else "?"
        print(
            f"\r  {name:<20} 备份中… {format_bytes(done):>9} / {total_txt:<9}"
            f"  已用 {format_duration(elapsed)}   ",
            end="",
            flush=True,
        )

    def on_result(name: str, ok: bool, detail: str, elapsed: float = 0.0) -> None:
        print("\r" + " " * 80 + "\r", end="", flush=True)
        tag = status("ok", "完成") if ok else status("error", "失败")
        print(f"  {name:<20} {tag} {detail:>12}   用时 {format_duration(elapsed)}")

    def on_notice(msg: str) -> None:
        print("  " + status("note", msg))

    try:
        res = fd.full_dump(
            adb, out_dir, root_prefix=root_prefix, exclude=exclude,
            on_result=on_result, on_notice=on_notice, on_progress=_live,
            meta={
                "device": bk.snapshot_device(adb, dev),
                "created_at": __import__("datetime").datetime.now().astimezone().isoformat(),
            },
        )
    except Exception as exc:  # noqa: BLE001
        print("  " + status("error", f"字库备份失败：{exc}"))
        return 1

    total_elapsed = time.monotonic() - overall_start
    print()
    for w in res.warnings:
        print("  " + status("warn", w))
    print()
    print(f"  已回读 : {len(res.dumped)} 个分区")
    if res.skipped:
        print(f"  已排除 : {len(res.skipped)} 个（{' '.join(res.skipped[:6])}…）")
    if res.failed:
        print("  " + status("error", f"失败 {len(res.failed)} 个"))
        for name, err in list(res.failed.items())[:5]:
            print(f"    · {name}: {err}")
    if res.gpt_files:
        print(f"  GPT    : {', '.join(p.name for p in res.gpt_files)}")
    if res.xml_files:
        print(f"  刷写脚本: {', '.join(p.name for p in res.xml_files)}")
    print(f"  清单   : {out_dir / 'disk_info.json'}")
    print(f"  总用时 : {format_duration(total_elapsed)}")
    print()

    if res.ok:
        print(
            "  "
            + status(
                "ok",
                f"全量备份完成（{len(res.dumped)} 个分区，用时 {format_duration(total_elapsed)}）",
            )
        )
        print(f"  输出   : {out_dir}")
        print("  说明   : RawProgram XML 为 EDL/编程器刷写脚本；LUN 编号按 sd 字母顺序推定，")
        print("           实际刷写前务必核对（不同机型 LUN 编号可能不同）。")
        return 0
    print("  " + status("error", "全量备份未完整完成，请查看上方失败项"))
    return 1


def _stamp() -> str:
    from datetime import datetime

    return datetime.now().strftime("%Y%m%d-%H%M%S")


def cmd_plan(args: argparse.Namespace) -> int:
    """生成刷写计划（不碰设备）。"""
    from .core.package import Severity, Verdict, check_device_match, inspect_package
    from .core.payload import payload_data_offset_in_zip, read_payload_header
    from .core.plan import build_plan, format_plan
    from .device.discover import DeviceMode, detect, list_partitions
    from .device.runner import AdbRunner

    info = inspect_package(args.package)
    if info.verdict is not Verdict.FLASHABLE or info.manifest is None:
        print(paint(f" 该包不能线刷: {info.verdict.value}", C.RED + C.BOLD))
        for f in info.findings:
            if f.severity in (Severity.BLOCKER, Severity.DANGER):
                print(f"  {f.message}")
        return 1

    # 设备信息
    dev = detect(adb_server_port=args.adb_port)

    # 预演阶段就检查 ARB 熔断机型 —— 免得到真刷时才发现刷不了
    from .core.arb_db import ArbRisk as _ArbRisk
    from .core.arb_db import check_arb_risk as _check_arb

    _arb = _check_arb(
        package_version=info.version_name,
        device_version=getattr(dev, "build_id", None) if dev else None,
        model_code=info.product_name,
        codename=(getattr(dev, "codename", None) if dev else None) or info.pre_device,
    )
    if _arb.risk is _ArbRisk.BLOCK:
        print(paint(" ARB 熔断保护：预演不通过", C.RED + C.BOLD))
        print()
        print(f"  {_arb.message}")
        print()
        print("  刷入这个包会直接把设备变砖，且无自救通道。")
        print()
        return 1
    if _arb.risk is _ArbRisk.WARN:
        print(paint("  !! ARB 熔断风险（预演）", C.YELLOW))
        print(f"  {_arb.message}")
        print()

    # 预演阶段就检查 Bootloader 锁 —— 免得到真刷时才发现刷不了
    if dev is not None:
        if dev.locked is None:
            print(
                paint("  !! 无法确认 Bootloader 是否已解锁", C.YELLOW)
            )
        elif str(dev.locked) != "0":
            print(paint(" Bootloader 未解锁，无法刷写", C.RED + C.BOLD))
            print("  预演不通过：即使现在生成计划，真正刷写时也会被拒绝。")
            return 1
        else:
            print(paint("   Bootloader 已解锁", C.GREEN))

    device_parts: set[str] = set()
    if dev and dev.mode is DeviceMode.ADB:
        findings = check_device_match(info, dev.codename or "", dev.model)
        blockers = [f for f in findings if f.severity is Severity.BLOCKER]
        if blockers:
            print(paint(" 型号不匹配，拒绝生成计划", C.RED + C.BOLD))
            for f in blockers:
                print(f"  {f.message}")
            return 1
        adb = AdbRunner(server_port=args.adb_port)
        device_parts = list_partitions(adb, dev.serial)

    plan = build_plan(
        info.manifest,
        package_path=str(info.path),
        device_model=dev.model if dev else None,
        device_codename=dev.codename if dev else None,
        slot=dev.slot if dev else None,
        device_partitions=device_parts or None,
        allow_dangerous=args.allow_dangerous,
        include=args.partitions,
    )

    print()
    print(format_plan(plan))
    print()

    if args.output:
        out = plan.save(Path(args.output))
        print(f"计划已保存: {out}")
        print()
    return 0


def cmd_unpack(args: argparse.Namespace) -> int:
    """解包 ROM 包中的分区镜像。"""
    import time as _time

    from .core.package import Severity, Verdict, inspect_package
    from .core.unpack import unpack_package, write_index

    info = inspect_package(args.package)
    if info.verdict is not Verdict.FLASHABLE or info.manifest is None:
        print(paint(f" 该包不能解包: {info.verdict.value}", C.RED + C.BOLD))
        for f in info.findings:
            if f.severity in (Severity.BLOCKER, Severity.DANGER):
                print(f"  {f.message}")
        return 1

    if args.output:
        out_dir = Path(args.output)
    elif is_system_deb_install():
        work_base = _resolve_cli_dir(None, "work")
        if work_base is None:
            return 1
        out_dir = work_base / Path(args.package).stem
    elif default_data_root() is not None:
        out_dir = default_dir("work") / Path(args.package).stem
    else:
        out_dir = Path("unpacked") / Path(args.package).stem

    # ---- 磁盘空间检查 ----
    # 全量包解出来的镜像往往比 zip 本身大得多（payload 是压缩的），
    # 不检查的话会解到一半磁盘满，留下半截文件更难处理。
    try:
        targets = set(args.partitions or [p.name for p in info.manifest.partitions])
        bs = info.manifest.block_size
        need = sum(
            p.size_bytes(bs)
            for p in info.manifest.partitions
            if p.name in targets
        )
        out_dir.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(out_dir).free
        # 留 5% 余量，避免刚好卡在边界
        need_with_margin = int(need * 1.05)
        if free < need_with_margin:
            print(
                paint(
                    " 磁盘空间不足，解包会中途失败",
                    C.RED + C.BOLD,
                )
            )
            print()
            print(f"  需要  : {need_with_margin / 2**30:.1f} GB")
            print(f"  可用  : {free / 2**30:.1f} GB")
            print(f"  目录  : {out_dir}")
            print()
            print("  建议：")
            print("    · 换一个空间更大的目录：-o /path/to/bigger/disk")
            print("    · 或只解需要的分区：--partitions boot init_boot")
            print()
            return 1
    except OSError:
        pass  # 拿不到磁盘信息就跳过检查，不阻塞

    print()
    print(paint(f"解包: {Path(args.package).name}", C.BOLD))
    print(f"  输出目录: {out_dir}")
    if args.partitions:
        print(f"  仅解: {', '.join(args.partitions)}")
    print()

    last_shown = {"name": "", "pct": -10}

    def on_progress(name: str, done: int, total: int) -> None:
        pct = done / total * 100 if total else 100.0
        # 每个分区只刷新约 10 次，避免刷屏
        if last_shown["name"] != name:
            last_shown["name"] = name
            last_shown["pct"] = -10
        if pct - last_shown["pct"] < 10 and pct < 100:
            return
        last_shown["pct"] = pct
        bar_len = 24
        filled = int(bar_len * pct / 100)
        bar = "█" * filled + "░" * (bar_len - filled)
        print(f"\r  {name:<18} {bar} {pct:5.1f}%", end="", flush=True)

    def on_result(res) -> None:
        print("\r" + " " * 70, end="\r")
        if res.ok:
            print(f"  {res.partition:<18} {status('ok', '完成')} {res.size_mb:>9,.1f} MB")
        else:
            print(f"  {res.partition:<18} {status('error', '失败')} {res.error}")

    started = _time.time()
    results = unpack_package(
        Path(args.package),
        out_dir,
        partitions=args.partitions,
        progress_cb=on_progress if not args.quiet else None,
        result_cb=on_result,
    )
    elapsed = _time.time() - started

    index = write_index(results, out_dir)

    ok = [r for r in results if r.ok]
    bad = [r for r in results if not r.ok]

    # 只保留最新一份解包产物：**仅在本次全部成功时**才清理旧解包目录，
    # 避免解包失败时把上一次可用的产物删掉（数据丢失）。
    if results and not bad:
        try:
            from .core.unpack import prune_other_unpacked

            bases = [default_dir("work"), Path("unpacked")]
            if out_dir.parent not in bases:
                bases.append(out_dir.parent)
            prune_other_unpacked(out_dir, bases)
        except Exception:  # noqa: BLE001
            pass

    print()
    print(f"  索引: {index}")
    print(f"  耗时: {elapsed:.1f} 秒")
    print()

    if bad:
        print(paint(f" {len(bad)} 个分区解包失败", C.RED + C.BOLD))
        for r in bad:
            print(f"  {r.partition}: {r.error}")
        return 1

    total_gb = sum(r.size for r in ok) / 2**30
    print(paint(f" 解包完成：{len(ok)} 个分区，{total_gb:.2f} GB", C.GREEN + C.BOLD))
    return 0


def cmd_flash(args: argparse.Namespace) -> int:
    """执行刷写。"""
    from .core.flash import (
        FlashExecutor,
        StepStatus,
        dry_run_report,
        preflight,
        summarize,
    )
    from .core.package import Severity, Verdict, check_device_match, inspect_package
    from .core.plan import Phase, build_plan
    from .device.discover import DeviceMode, detect, list_partitions
    from .device.runner import AdbRunner, FastbootRunner

    dry_run = args.dry_run

    # ---- 1) 包校验 ----
    info = inspect_package(args.package)
    if info.verdict is not Verdict.FLASHABLE or info.manifest is None:
        print(paint(f" 该包不能线刷: {info.verdict.value}", C.RED + C.BOLD))
        return 1

    image_dir = Path(args.images)
    if not image_dir.exists():
        print(paint(f" 镜像目录不存在: {image_dir}", C.RED))
        print(f"  请先运行: lrom unpack {args.package} -o {image_dir}")
        return 1

    # ---- 2) 设备探测 ----
    dev = detect(adb_server_port=args.adb_port)
    if not dev:
        print(paint(" 未检测到设备", C.RED))
        return 1

    # ---- 2.2) 型号一致性检查（必须在 ARB 之前）----
    # 为什么排最前：ARB 判定要拿「设备型号」去查熔断表。若设备与包
    # 根本不是同一机型（如拿一加 15 刷平板包），继续按包的型号判 ARB
    # 会得出「这台平板在降级」的荒唐结论，理由完全错误。
    # 先用设备侧真实标识核对，不一致就直接挡在这里。
    if dev.mode is DeviceMode.ADB:
        _match = check_device_match(info, dev.codename or "", dev.model)
        _blockers = [f for f in _match if f.severity is Severity.BLOCKER]
        if _blockers:
            print(paint(" 机型与 ROM 包不匹配，拒绝刷写", C.RED + C.BOLD))
            print()
            print(f"  设备    : {dev.model or '?'}（代号 {dev.codename or '?'}）")
            if info.product_name:
                print(f"  包要求  : {info.product_name}（代号 {info.pre_device or '?'}）")
            print()
            for f in _blockers:
                print(f"  · {f.message}")
            print()
            print("  请确认 ROM 包与当前连接的设备是同一机型后再刷。")
            print("  刷入其他机型的包会直接导致设备无法开机。")
            print()
            return 1

    # ---- 2.3) ARB 熔断机型检查 ----
    # 这是最后一道兜底：用户可能没跑 `lrom arb` 就直接 flash。
    # 硬编码的熔断表能在这种情况下拦住「降级到熔断前版本」这个
    # 最常见的黑砖场景。
    # 注意：到这里机型一致性已确认，用设备侧标识查才准确。
    from .core.arb_db import ArbRisk, check_arb_risk, format_arb_check

    arb_result = check_arb_risk(
        package_version=info.version_name,
        device_version=dev.build_id,
        model_code=dev.model or info.product_name,
        codename=dev.codename or info.pre_device,
    )
    if arb_result.risk is ArbRisk.BLOCK:
        print(paint(" ARB 熔断保护：拒绝刷写", C.RED + C.BOLD))
        print()
        print(format_arb_check(arb_result))
        print()
        print("  为什么必须停手：")
        print("    · 这些机型的 ARB 已从 0 升到 1，降级刷入会直接黑砖")
        print("    · 同时免授权 9008 已失效，没有自救通道")
        print("    · 只能拆字库或换主板")
        print()
        print("  想确认具体数值，可以先跑（只读，不写设备）：")
        print(paint("    ./lrom arb --images <镜像目录>", C.CYAN))
        print()
        return 1
    if arb_result.risk is ArbRisk.WARN:
        print(paint("  !! ARB 熔断风险警告", C.YELLOW + C.BOLD))
        print(f"  {format_arb_check(arb_result)}")
        print()
        if not args.yes:
            from .tui.menu import confirm

            if not confirm("仍然继续刷写？"):
                print("  已取消。")
                return 1

    # ---- 2.5) Bootloader 锁检查（必须在任何写操作之前）----
    # 为什么必须查：锁定的设备刷写会失败在中途，或者只写进去一半，
    # 比「提前拒绝」危险得多。另外用户在「临时 root」状态下
    # （比如从 fastboot 临时启动而非持久刷入）容易误判自己已解锁。
    if dev.locked is None:
        print(
            paint(
                "  !! 无法确认 Bootloader 是否已解锁，继续但请自行确认。",
                C.YELLOW,
            )
        )
    elif str(dev.locked) != "0":
        print(paint(" Bootloader 未解锁，拒绝刷写", C.RED + C.BOLD))
        print()
        print("  设备当前处于已锁定状态，无法写入任何分区。")
        print()
        print("  可能的原因：")
        print("    · 从未执行过 OEM 解锁（开发者选项 → OEM 解锁）")
        print("    · 执行过但未完成 fastboot oem unlock 流程")
        print("    · 使用了「临时 root」（fastboot boot）但未持久化，")
        print("      这种状态下重启后锁会恢复，并不是真正的解锁")
        print()
        print("  请先在设备上完成解锁，再重试本命令。")
        print("  注意：解锁会清空全部用户数据。")
        print()
        return 1
    else:
        print(paint("   Bootloader 已解锁", C.GREEN))

    device_parts: set[str] = set()
    if dev.mode is DeviceMode.ADB:
        # 型号一致性与 ARB 已在 2.2 / 2.3 检查过，这里只取分区列表
        adb = AdbRunner(server_port=args.adb_port)
        device_parts = list_partitions(adb, dev.serial)
    else:
        # fastboot 模式下无法读取 ro.product.*，型号校验以包内 pre-device
        # 与 getvar product 的宽松比对为准，不一致时警告但不阻止
        if info.pre_device and dev.codename and info.pre_device != dev.codename:
            print(
                paint(
                    f"  !! fastboot 下代号为 {dev.codename}，包要求 {info.pre_device}"
                    f"（部分平台此处返回平台名，属正常）",
                    C.YELLOW,
                )
            )

    # ---- 3) 计划 ----
    from .device.runner import FastbootRunner as _FB

    fb_early = _FB()
    # 槽位决定：
    #   1) 显式 args.slot 优先（relock 用）
    #   2) --to-opposite-slot：刷到与当前相反的那个槽（平刷两槽用）
    #   3) 否则用设备当前槽
    cur_slot = (dev.slot or "a").lstrip("_")
    if cur_slot not in ("a", "b"):
        cur_slot = "a"
    if getattr(args, "slot", None):
        _target_slot = args.slot
    elif getattr(args, "to_opposite_slot", False):
        _target_slot = "b" if cur_slot == "a" else "a"
    else:
        _target_slot = cur_slot

    # 若目标槽与当前激活槽不同，必须在刷写前切过去——物理分区是裸名，
    # 实际落到哪个槽由 fastboot 当前激活槽决定。
    if _target_slot != cur_slot and dev.mode is DeviceMode.FASTBOOT:
        print(paint(f"  切换活动槽 {cur_slot} → {_target_slot}…", C.CYAN))
        _sw = fb_early.run(f"--set-active={_target_slot}", timeout=120)
        if not fb_early.ok(_sw):
            print(paint(f"   切换槽位失败：{_sw.combined.strip()[:200]}", C.RED))
            return 1
        print("  " + status("ok", f"已切到 {_target_slot} 槽，将刷入该槽"))

    plan = build_plan(
        info.manifest,
        package_path=str(info.path),
        device_model=dev.model,
        device_codename=dev.codename,
        slot=_target_slot,
        device_partitions=device_parts or None,
        allow_dangerous=args.allow_dangerous,
        include=args.partitions,
    )

    # ---- 4) 前置检查 ----
    # 读取设备 super 分区大小，用于空间校验
    super_size: int | None = None
    try:
        from .device.runner import FastbootRunner as _FBR

        if dev.mode is DeviceMode.ADB:
            res = AdbRunner(server_port=args.adb_port).shell(
                "su -c 'blockdev --getsize64 /dev/block/by-name/super'", timeout=15
            )
            if res.exit_code == 0 and res.stdout.strip().isdigit():
                super_size = int(res.stdout.strip())
        if super_size is None:
            v = _FBR().getvar("partition-size:super")
            if v and v.startswith("0x"):
                super_size = int(v, 16)
    except Exception:
        pass

    issues = preflight(plan, image_dir, device_parts or None, super_size)
    errors = [i for i in issues if i.severity == "error"]
    if errors:
        print(paint(" 前置检查未通过", C.RED + C.BOLD))
        for i in errors:
            print(f"  {i.message}")
        return 1

    # ---- 4.5) ARB 熔断检测（防止降级硬砖）----
    from .core.arb import (
        ArbVerdict,
        compare_arb,
        parse_xbl_config,
        read_device_arb_adb,
        read_device_arb_fastboot,
    )

    pkg_arb = None
    for cand in (image_dir / "xbl_config.img", image_dir / "xbl_config_a.img"):
        if cand.exists():
            try:
                pkg_arb = parse_xbl_config(cand)
                break
            except Exception:
                pass

    dev_arb = None
    try:
        if dev.mode is DeviceMode.ADB:
            dev_arb = read_device_arb_adb(
                AdbRunner(server_port=args.adb_port), dev.serial
            )
        if dev_arb is None and dev.mode is not DeviceMode.ADB:
            # 仅在已在 fastboot 时才尝试 fetch，避免在系统模式下长时间等待
            dev_arb = read_device_arb_fastboot(fb_early)
    except Exception:
        pass

    arb_cmp = compare_arb(pkg_arb, dev_arb)
    if arb_cmp.verdict is ArbVerdict.BRICK and not getattr(args, "force_arb", False):
        print()
        print(paint(" ARB 熔断检测未通过：此包会导致硬砖", C.RED + C.BOLD))
        print(f"  包内 ARB      : {pkg_arb.arb_index if pkg_arb else '?'}")
        print(f"  设备已熔断 ARB: {dev_arb.arb_index if dev_arb else '?'}")
        print()
        print("  这是硬件级不可恢复操作，Lrom 已阻止。")
        print("  如果确认要继续，请使用 --force-arb（极度危险）")
        return 1

    # ---- 5) 展示计划 ----
    fb_ops = plan.by_phase(Phase.FASTBOOT)
    fbd_ops = plan.by_phase(Phase.FASTBOOTD)
    print()
    print(paint("╭─ 刷写计划 " + "─" * 46, C.BOLD))
    print(f"│ 包     : {info.path.name}")
    print(f"│ 设备   : {dev.model} ({dev.codename})  当前槽位: _{cur_slot}")
    print(f"│ 阶段一 : {paint(f'Fastboot  {len(fb_ops)} 个分区', C.CYAN)}")
    print(f"│ 阶段二 : {paint(f'FastbootD {len(fbd_ops)} 个分区', C.CYAN)}")
    print(f"│ 总量   : {plan.total_bytes / 2**30:.2f} GB")
    if getattr(args, "wipe", False):
        print(f"│ 数据   : {paint('将清空（恢复出厂设置）', C.RED)}")
    else:
        print(f"│ 数据   : 保留")
    arb_color = {
        ArbVerdict.SAFE: C.GREEN,
        ArbVerdict.UPGRADE: C.GREEN,
        ArbVerdict.UNKNOWN: C.YELLOW,
    }.get(arb_cmp.verdict, C.YELLOW)
    print(f"│ ARB    : {paint(arb_cmp.verdict.value, arb_color)}")
    if getattr(args, "both_slots", False):
        print(f"│ 槽位   : {paint('A + B 双槽刷写', C.CYAN)}")
    elif _target_slot != cur_slot:
        print(f"│ 槽位   : {paint(f'刷到 _{_target_slot}（当前 _{cur_slot}，将先切槽）', C.CYAN)}")
    else:
        print(f"│ 槽位   : 仅 _{_target_slot}")
    if not getattr(args, "no_recreate_logical", False):
        print(f"│ 逻辑分区: 写入前会 delete + create（清理 COW 层）")
    print(paint("╰" + "─" * 56, C.BOLD))

    for i in issues:
        if i.severity == "warn":
            print(f"  {paint('!!', C.YELLOW)} {i.message}")

    # ---- 6) 确认 ----
    if not dry_run and not args.yes:
        print()
        print(paint("  这将实际写入设备，可能变砖。", C.RED + C.BOLD))
        if getattr(args, "wipe", False):
            print(paint("    数据策略：将清空所有用户数据！", C.RED + C.BOLD))
        else:
            print("    数据策略：保留用户数据（升级模式）")
            print(
                paint(
                    "    注意：如果是降级或救砖，保留数据会因加密密钥不匹配而无法开机，"
                    "需清空用户数据（--wipe，即格式化数据分区）",
                    C.YELLOW,
                )
            )
        print("    请确认：电量 > 50%、数据线稳定、不要中途拔线。")
        print()
        try:
            answer = input(f"  输入 {paint('FLASH', C.BOLD)} 确认开始，其他任何输入取消: ")
        except (EOFError, KeyboardInterrupt):
            print("\n已取消")
            return 130
        if answer.strip() != "FLASH":
            print("已取消")
            return 130

    # ---- 7) 执行 ----
    fb = FastbootRunner()
    adb = AdbRunner(server_port=args.adb_port)
    mode_printed = {"v": None}

    def on_mode_change(phase) -> None:
        from .core.plan import Phase as _P

        if mode_printed["v"] == phase:
            return
        if mode_printed["v"] is not None:
            print()
        mode_printed["v"] = phase
        label = {
            _P.FASTBOOT: "阶段一：Fastboot（bootloader）",
            _P.FASTBOOTD: "阶段二：FastbootD（用户空间）",
        }.get(phase, str(phase))
        print(paint(f"── {label} ──", C.BOLD))

    executor = FlashExecutor(
        plan, image_dir, fb=fb, adb=adb, dry_run=dry_run,
        on_mode_change=on_mode_change,
        wipe_data=getattr(args, "wipe", False),
        both_slots=getattr(args, "both_slots", False),
        recreate_logical=not getattr(args, "no_recreate_logical", False),
        on_notice=lambda msg: print(paint(f"  {msg}", C.YELLOW)),
        # 若目标槽与当前不同，进入 fastboot 后先切槽再刷
        target_slot=(_target_slot if _target_slot != cur_slot else None),
        # 「仅 FastbootD」救砖：只在 FBD 刷逻辑分区，绝不 reboot bootloader
        fbd_only=getattr(args, "fbd_only", False),
    )

    # ---- 刷写进行中的实时提示（防止用户误以为卡死而拔线）----
    _spin = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    _state = {"i": 0}

    def _on_pending(partition: str, size: int, start: float) -> None:
        import time as _t

        elapsed = _t.time() - start
        spin = _spin[_state["i"] % len(_spin)]
        _state["i"] += 1
        pct = ""
        # 按经验速度估算剩余时间（约 40 MB/s）
        if elapsed > 1:
            speed = size / elapsed
            remain = max(0, (size - speed * elapsed) / speed) if speed > 0 else 0
            pct = f"  剩余约 {remain:.0f}s"
        line = f"\r  {spin} {partition:<16} 刷写中… {size/1e6:>8,.1f} MB  {elapsed:>5.1f}s{pct}   "
        print(line, end="", flush=True)

    def _on_done() -> None:
        print("\r" + " " * 90 + "\r", end="", flush=True)

    executor.on_progress_pending = _on_pending
    executor.on_progress_done = _on_done

    # ---- 预演：只出报告，不逐条模拟 ----
    if dry_run:
        print()
        print(paint("╭─ 预演报告 " + "─" * 44, C.BOLD))
        report = dry_run_report(plan, image_dir)
        for line in report.splitlines():
            print(f"│ {line}")
        print(paint("╰" + "─" * 56, C.BOLD))
        print()
        print(paint("预演不会写入任何数据。确认无误后去掉 --dry-run 再执行。", C.DIM))
        print()
        return 0

    print()
    print(paint("[刷写] 开始", C.GREEN))
    print()

    total_bytes = plan.total_bytes
    done_bytes = 0


    def on_step(sr) -> None:
        nonlocal done_bytes
        if sr.status is StepStatus.OK:
            done_bytes += sr.size
            pct = done_bytes / total_bytes * 100 if total_bytes else 0
            print(
                f"  {sr.partition:<18}{status('ok', '完成')} "
                f"{sr.size_mb:>9,.1f} MB  {sr.duration:>6.1f}s  [{pct:5.1f}%]"
            )
        elif sr.status is StepStatus.SKIPPED:
            print(f"  {sr.partition:<18}{paint('·', C.DIM)} {sr.message}")
        elif sr.status is StepStatus.LOCKED:
            print(f"  {sr.partition:<18}{status('warn', '跳过')} 关键分区未解锁")
            done_bytes += sr.size
        else:
            print(f"  {sr.partition:<18}{status('error', '失败')} {sr.message}")

    executor.on_step = on_step

    try:
        result = executor.run()
    except KeyboardInterrupt:
        print(paint("\n\n  用户中断", C.YELLOW))
        return 130

    # ---- 8) 汇总 ----
    print()
    print(paint("╭─ 结果 " + "─" * 48, C.BOLD))
    for line in summarize(result).splitlines():
        print(f"│ {line}")
    print(paint("╰" + "─" * 56, C.BOLD))
    print()

    if dry_run:
        print(paint(" 预演完成，未写入设备", C.GREEN + C.BOLD))
        return 0

    if result.ok:
        print(paint(" 刷写完成", C.GREEN + C.BOLD))
        print()
        _print_after_flash_notice(
            arb_cmp,
            wipe=getattr(args, "wipe", False),
            rescue=getattr(args, "fbd_only", False),
        )
        return 0

    print(paint(" 刷写失败", C.RED + C.BOLD))
    print()
    print("恢复建议:")
    print("  · 设备应仍在 fastboot/fastbootd，可重新运行本命令")
    print("  · 若无法进入系统，用备份恢复:")
    print("      lrom restore backups/<机型>_<时间>/")
    return 1


def _print_after_flash_notice(arb_cmp, *, wipe: bool, rescue: bool = False) -> None:
    """刷写完成后的提示（务必在首次开机前阅读）。

    关键纠正：降级 / 救砖后要清的是**数据分区（userdata / data）**，即
    「格式化数据分区 / 清除数据 / 恢复出厂」，**不是「格式化系统分区」**——
    system/vendor 是 super 内逻辑分区，已由本次刷包覆盖，单独格式化无效且危险。
    时机：刷写完成之后、首次开机进系统之前。
    """
    from .core.arb import ArbVerdict

    print(paint("╭─ 后续操作（请务必阅读）" + "─" * 24, C.BOLD))

    if wipe:
        print("│")
        print(paint("│ 本次刷写已执行「清空用户数据」（fastboot -w）。", C.BOLD))
        print("│ 若首次开机卡在开机动画 / 提示加密失败，请进入 Recovery：")
        print(
            paint(
                "│   格式化数据分区 / 清除数据（会连 metadata 一起重置，最彻底）",
                C.RED + C.BOLD,
            )
        )
    else:
        print("│")
        print(paint("│ 【重要】本次保留了用户数据。", C.BOLD))
        print("│ 如果这次是「降级」或「救砖」，请在首次开机前格式化数据分区，")
        print(
            paint(
                "│ 否则会因数据加密密钥不匹配而卡开机 / 反复重启"
                "（要格的是数据分区，不是系统分区）",
                C.RED + C.BOLD,
            )
        )
        print("│")
        print("│ 做法（二选一）：")
        print("│   1) 仍在 fastboot / fastbootd：执行  fastboot -w")
        print("│      （= 擦除并格式化 userdata + cache）")
        print("│   2) 或重启进入 Recovery →「清除数据 / 格式化数据分区」→ 再开机")
        print("│      （最彻底，会连 metadata 一起清）")

    if rescue:
        print("│")
        print(
            paint(
                "│ 救砖（仅FBD）后强烈建议格式化数据分区："
                "旧数据与新系统不匹配会无法开机。",
                C.RED + C.BOLD,
            )
        )

    if arb_cmp is not None and arb_cmp.verdict is ArbVerdict.UPGRADE:
        print("│")
        print(paint("│ 注意：本次刷写已提升 ARB 索引，此后再无法降级到更低版本。", C.YELLOW))

    print("│")
    print(paint("│ Lrom 不会自动重启设备。", C.BOLD))
    print("│ 完成上述「格式化数据分区」后，再手动重启：")
    print("│    fastboot reboot          # 当前在 fastboot")
    print("│    或长按电源键 10 秒")
    print("│")
    print(paint("╰" + "─" * 44, C.BOLD))
    print()


def _print_lock_device_prompt() -> None:
    """提示用户在设备端确认回锁（一加/高通 bootloader 的物理确认界面）。

    fastboot flashing lock 会触发设备 bootloader 的原生确认界面，
    需要用户用音量键选择、电源键确认。Lrom 在这里卡住等，不是死机。
    """
    print()
    print(paint("   请立即看设备屏幕：bootloader 会弹出确认界面", C.YELLOW + C.BOLD))
    print("     · 屏幕上会出现           do not lock the bootloader")
    print("                              lock the bootloader")
    print("     · 用【音量键】选到      lock the bootloader（第二个/下方）")
    print("     · 按【电源键】确认")
    print()
    print(paint("     选错（留在 do not lock）会取消回锁，设备保持解锁。", C.DIM))
    print("     此时 Lrom 正在等待你的确认，屏幕上不要选 do not lock。")
    print()


def _print_unlock_device_prompt() -> None:
    """提示用户在设备端确认解锁（bootloader 物理确认界面）。"""
    print()
    print(paint("   请立即看设备屏幕：bootloader 会弹出确认界面", C.YELLOW + C.BOLD))
    print("     · 屏幕上会出现           Do not unlock the bootloader")
    print("                              Unlock the bootloader")
    print("     · 用【音量键】选到      Unlock the bootloader（第二个/下方）")
    print("     · 按【电源键】确认")
    print()
    print(paint("     选错会取消解锁。此时 Lrom 正在等待你的确认。", C.DIM))
    print()


def cmd_unlock(args: argparse.Namespace) -> int:
    """BL 解锁。

    前提：
      1. 开发者选项 → 打开「OEM 解锁」与「USB 调试」
      2. 新机（ColorOS 16+）须先通过「深度测试」审核
      3. 设备处于 fastboot 模式

    解锁会清空全部用户数据。
    """
    from .core.unlock import (
        UnlockReadiness,
        build_unlock_plan,
        check_unlock_readiness,
    )
    from .device.discover import DeviceMode, detect
    from .device.runner import FastbootRunner

    print()
    print(paint("╭─ BL 解锁 " + "─" * 48, C.BOLD))
    print()
    print(paint("  解锁会清空全部用户数据（应用、照片、账号全部重置）。", C.RED + C.BOLD))
    print("  解锁后设备每次开机都会显示「bootloader 已解锁」警告。")
    print()
    print("  解锁前请确认：")
    print("    □ 设置 → 关于手机 → 连点版本号，已开启开发者选项")
    print("    □ 开发者选项 → 已打开「OEM 解锁」和「USB 调试」")
    print("    □ 新机（ColorOS 16+，如一加 15）已通过「深度测试」审核")
    print()

    dev = detect(adb_server_port=getattr(args, "adb_port", None))
    mode_str = ""
    if dev is not None:
        mode_str = {
            DeviceMode.ADB: "adb",
            DeviceMode.FASTBOOT: "fastboot",
            DeviceMode.FASTBOOTD: "fastbootd",
            DeviceMode.UNAUTHORIZED: "unauthorized",
        }.get(dev.mode, "")

    readiness, reasons = check_unlock_readiness(
        device_present=dev is not None,
        device_mode=mode_str,
        locked=getattr(dev, "locked", None) if dev else None,
    )

    if readiness is UnlockReadiness.NO_DEVICE:
        print(paint("   未检测到设备", C.RED + C.BOLD))
        print("     请连接设备并进入 fastboot 模式：adb reboot bootloader")
        print()
        return 1
    if readiness is UnlockReadiness.NOT_FASTBOOT:
        print(paint(f"   设备不在 fastboot 模式（{dev.mode.value}）", C.RED + C.BOLD))
        print("     请执行：adb reboot bootloader")
        print()
        return 1
    if readiness is UnlockReadiness.LOCK_STATE_UNKNOWN:
        print(paint("   无法确认 Bootloader 锁状态", C.RED + C.BOLD))
        print()
        return 1
    if readiness is UnlockReadiness.ALREADY_UNLOCKED:
        print(paint("   设备已是解锁状态，无需重复解锁", C.GREEN + C.BOLD))
        print()
        return 0

    plan = build_unlock_plan(
        device_model=dev.model or "",
        device_codename=dev.codename or "",
        current_slot=dev.slot or "",
        legacy_command=getattr(args, "legacy", False),
    )
    print(plan.describe())

    if getattr(args, "dry_run", False):
        print(paint("  这是预演（--dry-run），不会写入任何数据。", C.YELLOW))
        print()
        return 0

    if not getattr(args, "yes", False):
        from .tui.menu import confirm

        print(paint("  解锁会清空全部数据，且会跳过 AVB 校验（安全性下降）。", C.RED))
        print()
        if not confirm("确认解锁 Bootloader？（输入 UNLOCK 确认）", "UNLOCK"):
            print("  已取消。")
            print()
            return 1

    fb = FastbootRunner(serial=getattr(dev, "serial", None))
    _print_unlock_device_prompt()
    print(paint("  正在执行解锁…", C.CYAN))
    res = fb.run(*plan.unlock_command, timeout=300)
    if not fb.ok(res):
        out = res.combined.strip()
        print(paint(f"   解锁命令失败：{out[:300]}", C.RED + C.BOLD))
        print()
        print("     常见原因：")
        print("       · 设备端选了 Do not unlock（取消了）→ 可重跑本命令")
        print("       · 开发者选项里「OEM 解锁」没打开（开关是灰的说明需要深度测试）")
        print("       · 新机未通过深度测试审核")
        print("       · 该机型不支持 fastboot flashing unlock → 试 --legacy（oem unlock）")
        print()
        return 1

    print()
    print(paint("   解锁成功。设备会清空数据并重启。", C.GREEN + C.BOLD))
    print("     首次开机较慢（重新加密数据），属正常现象。")
    print()
    return 0


def cmd_relock(args: argparse.Namespace) -> int:
    """BL 回锁 —— 最高风险操作。

    安全前提：必须先平刷两次完整系统包（A 槽一遍、B 槽一遍），
    两次都成功且分区集合一致，才允许回锁。任何校验不通过都拒绝。

    流程：
      1. 校验设备处于 fastboot 且已解锁
      2. 第一次平刷 A 槽（完整包）
      3. 切到 B 槽
      4. 第二次平刷 B 槽（同一完整包）
      5. 校验两次刷写
      6. 切回原槽
      7. fastboot flashing lock
    """
    import argparse as _ap

    from .core.package import PackageKind, Verdict, inspect_package
    from .core.relock import (
        PackageSuitability,
        build_relock_plan,
        check_package_suitability,
        is_platform_name,
        verify_two_pass,
    )
    from .device.discover import DeviceMode, detect
    from .device.runner import FastbootRunner

    print()
    print(paint("╭─ BL 回锁 " + "─" * 48, C.RED + C.BOLD))
    print()

    # ---- 0) 绝对确认：回锁不可逆，输错就砖 ----
    print(paint("   这是最高风险操作。回锁的前提是：两个槽里的关键分区", C.RED + C.BOLD))
    print(paint("    都是本机的原厂签名镜像（不是 root / 三方 ROM / 跨区包）。", C.RED + C.BOLD))
    print(paint("    否则回锁后设备会变砖，且没有解锁通道可自救。", C.RED + C.BOLD))
    print()
    if getattr(args, "skip_flash", False):
        print(paint("  你已选择跳过平刷，直接回锁。", C.YELLOW))
        print("  Lrom 只做包适配性与设备状态校验，然后执行 fastboot flashing lock。")
    else:
        print("  Lrom 会先平刷完整系统包到**两个槽**（当前槽 ↔ 相反槽各刷一遍），")
        print("  把两槽都覆盖回这次刷的原厂镜像，再执行回锁。")
    print()
    print(paint("  注意：平刷目的是「洗回原厂签名」，不是「让版本号相同」——", C.YELLOW))
    print(paint("  回锁变砖的真正原因是镜像无原厂签名，与两槽版本是否相同无关。", C.YELLOW))
    print(paint("  跨区包 / 第三方包即使刷两遍，签名仍对不上，回锁必砖。", C.YELLOW))
    print()

    pkg = args.package
    info = inspect_package(pkg)
    if info.verdict is not Verdict.FLASHABLE or info.manifest is None:
        print(paint(f"   该包不能线刷：{info.verdict.value}", C.RED + C.BOLD))
        print("     回锁必须使用完整、可线刷的官方系统包。")
        print()
        return 1

    pkg_partitions = {p.name for p in info.manifest.partitions}
    pkg_version = info.version_name

    # ---- 1) 设备状态（先于包适配性检查，因为要用设备机型做比对）----
    dev = detect(adb_server_port=getattr(args, "adb_port", None))
    if dev is None:
        print(paint("   未检测到设备。", C.RED))
        print("     回锁需要设备处于 fastboot（bootloader）模式。")
        print()
        return 1

    # --check-model：只在 ADB 模式下核对包与机型是否匹配，不做任何写操作。
    # 用途：fastboot 下读不到真实机型（只有平台名），需先开机核对一次。
    if getattr(args, "check_model", False):
        if dev.mode is not DeviceMode.ADB:
            print(paint("   --check-model 需在开机（ADB）模式下运行", C.YELLOW))
            print("     请先开机连上设备再试。")
            print()
            return 1
        print(f"  设备    : {dev.model or '?'}（代号 {dev.codename or '?'}）")
        print(f"  包机型  : {info.product_name or '?'}（代号 {info.pre_device or '?'}）")
        suit_c, reasons_c = check_package_suitability(
            pkg_product_name=info.product_name,
            pkg_pre_device=info.pre_device,
            pkg_is_full_ota=(info.kind is PackageKind.OTA_FULL),
            device_model=dev.model,
            device_codename=dev.codename,
        )
        if suit_c is PackageSuitability.OK:
            print(paint("   机型匹配，此包适合本机回锁", C.GREEN + C.BOLD))
            print()
            print("  下一步：")
            print(paint("    adb reboot bootloader", C.CYAN))
            print(paint(f"    ./lrom relock {pkg}", C.CYAN))
            print()
            return 0
        print(paint("   机型不匹配，此包不能用于本机回锁：", C.RED + C.BOLD))
        for r in reasons_c:
            print(f"     · {r}")
        print()
        return 1

    if dev.mode is not DeviceMode.FASTBOOT:
        print(paint(f"   设备当前不在 fastboot 模式（{dev.mode.value}）。", C.RED + C.BOLD))
        print("     请执行：adb reboot bootloader")
        print(paint("     提示：可先开机运行 ./lrom relock <包> --check-model 核对机型", C.DIM))
        print()
        return 1
    if dev.locked is None:
        print(paint("   无法确认 Bootloader 状态，已停止。", C.RED + C.BOLD))
        print()
        return 1
    if str(dev.locked) != "0":
        print(paint("   设备当前已是锁定状态，无需回锁。", C.YELLOW + C.BOLD))
        print()
        return 1

    # ---- 1.5) 包适配性：必须是同机型完整官方包 ----
    suit, suit_reasons = check_package_suitability(
        pkg_product_name=info.product_name,
        pkg_pre_device=info.pre_device,
        pkg_is_full_ota=(info.kind is PackageKind.OTA_FULL),
        device_model=dev.model,
        device_codename=dev.codename,
    )
    if suit is not PackageSuitability.OK:
        if suit is PackageSuitability.UNKNOWN and is_platform_name(dev.codename):
            # fastboot 下只有平台名（如 pineapple），无法比对机型。
            # 只警告，不阻断 —— 由用户自行确认包与机型一致后继续回锁。
            print(paint("   无法自动核对机型（fastboot 只返回平台名）", C.YELLOW + C.BOLD))
            print(f"     当前读到：{dev.codename or '?'}（SoC 平台名，不是机型）")
            print()
            print("     请自行确认：此包机型/区域与本机【完全一致】，")
            print("     且两个槽都是本机原厂签名镜像。")
            print()
        else:
            print(paint("   回锁包校验未通过，拒绝继续：", C.RED + C.BOLD))
            for r in suit_reasons:
                print(f"     · {r}")
            print()
            print("  回锁要求：同机型的完整官方全量包。")
            print()
            return 1
    if suit is PackageSuitability.OK:
        print(paint("   包校验：同机型完整官方全量包", C.GREEN))

    plan = build_relock_plan(
        device_model=dev.model or "",
        device_codename=dev.codename or "",
        current_slot=dev.slot or "",
        skip_flash=getattr(args, "skip_flash", False),
    )
    print(plan.describe())

    if getattr(args, "dry_run", False):
        print(paint("  这是预演（--dry-run），不会写入任何数据。", C.YELLOW))
        print()
        return 0

    if not getattr(args, "yes", False):
        from .tui.menu import confirm

        # 逐项确认清单（源自社区实测的必砖场景）
        print(paint("  回锁前逐项确认（缺一不可）：", C.BOLD))
        print("    □ 系统已彻底回归原厂：boot / init_boot 是未 patch 的原厂镜像")
        print("    □ root 已完全移除（Magisk / KernelSU / APatch 都不在了）")
        print("    □ recovery 是原厂的（不是 TWRP 等第三方）")
        print("    □ vbmeta 是原厂的，没有 disable-verification")
        print("    □ 刷入的是【与本机机型/区域一致】的官方全量包")
        print("    □ 已备份 ocdt / persist（回锁失败时这些是最后救命稻草）")
        print("    □ 电量 > 50%，使用原装数据线，直连 USB")
        print()
        print(paint("   特别注意（社区实测必砖场景）：", C.YELLOW + C.BOLD))
        print("    · 非官方手段解锁过的设备（ocdt 签名被抹）→ 回锁基本不可能")
        print("    · 跨区包 / 第三方 ROM 回锁 → 签名对不上，必砖")
        print("    · 已 ARB 熔断 / 9008 已失效的机型 → 回锁后出事无自救通道")
        print()
        print(paint("  回锁会清空全部用户数据，期间请勿断电、勿拔线。", C.RED))
        print()

        if not confirm("已确认以上全部事项，输入 FLASH 开始回锁：", "FLASH"):
            print("  已取消。")
            print()
            return 1

    fb = FastbootRunner(serial=dev.serial if hasattr(dev, "serial") else None)

    def _flash_slot(slot: str, label: str) -> tuple[bool, list[str]]:
        """把完整包平刷到指定槽。返回 (是否成功, 失败分区列表)。

        关键：物理分区名是裸名，实际刷到哪个槽由 fastboot 当前激活槽
        决定。所以必须先 --set-active 切到目标槽，再刷；
        否则两次平刷会刷到同一个槽，"平刷两次"就失去意义。
        """
        print()
        print(paint(f"  [{label}] 切换到 {slot} 槽…", C.CYAN))
        res_sw = fb.run(f"--set-active={slot}", timeout=120)
        if not fb.ok(res_sw):
            print(paint(f"   切换到 {slot} 槽失败：{res_sw.combined.strip()[:200]}", C.RED))
            return (False, [f"切换{slot}槽失败"])

        print()
        print(paint(f"  [{label}] 正在向 {slot} 槽平刷完整系统包…", C.CYAN + C.BOLD))
        print()
        ns = _ap.Namespace(
            package=pkg,
            images=args.images,
            dry_run=False,
            yes=True,
            partitions=None,
            allow_dangerous=False,
            force_arb=False,
            no_reboot=True,
            wipe=False,
            both_slots=False,
            no_recreate_logical=False,
            adb_port=getattr(args, "adb_port", None),
            slot=slot,
        )
        rc = cmd_flash(ns)
        return (rc == 0, [])

    cur = (dev.slot or "a").lstrip("_")
    if cur not in ("a", "b"):
        cur = "a"
    other = "b" if cur == "a" else "a"

    # ---- 若用户选择「跳过平刷，直接回锁」----
    if getattr(args, "skip_flash", False):
        print(paint("  已跳过平刷（按你的选择，假定两槽已是原厂系统）", C.YELLOW))
        print("  仍会做包适配性与设备状态校验，然后直接回锁。")
        print()
        _print_lock_device_prompt()
        res = fb.run("flashing", "lock", timeout=300)
        if not fb.ok(res):
            print(paint(f"   回锁命令失败：{res.combined.strip()[:200]}", C.RED + C.BOLD))
            print("     常见原因：设备端选了 do not lock（取消回锁），或镜像非原厂签名。")
            print("     设备仍解锁，可重新运行本命令再试。")
            print()
            return 1
        print()
        print(paint("   回锁成功。设备会格式化数据并重启。", C.GREEN + C.BOLD))
        print("     首次开机较慢（重新加密数据），属正常现象。")
        print()
        return 0

    # ---- 2) 平刷两轮：当前槽 → 相反槽 → 刷回当前槽 ----
    # 目的不是"让两槽版本一致"（版本不一致本身不是变砖原因），而是
    # 把**两个槽都覆盖回这次刷的原厂镜像**，洗掉用户之前装过的
    # root / 三方 ROM 残留，确保两槽都是原厂签名。
    #
    # 做法：读当前活动槽 cur，刷相反槽 other，再刷回 cur。
    # 两轮都是完整包，最后两个槽都被这次的原厂镜像覆盖。
    print(paint(f"  当前活动槽：{cur}  →  将刷 {other}，再刷回 {cur}", C.CYAN))
    print()

    first_ok, first_failed = _flash_slot(other, f"1/2（{other} 槽）")
    if not first_ok:
        print(paint("   第一轮平刷失败，已中止，不会回锁。", C.RED + C.BOLD))
        print(paint("     设备当前处于刷了一半的状态，请重新平刷完整包后再试。", C.RED))
        print()
        return 1

    second_ok, second_failed = _flash_slot(cur, f"2/2（{cur} 槽）")
    if not second_ok:
        print(paint("   第二轮平刷失败，已中止，不会回锁。", C.RED + C.BOLD))
        print()
        return 1

    # ---- 5) 校验两次刷写 ----
    check = verify_two_pass(
        pass_a_ok=first_ok,
        pass_b_ok=second_ok,
        pass_a_partitions=pkg_partitions,
        pass_b_partitions=pkg_partitions,
        pass_a_version=pkg_version,
        pass_b_version=pkg_version,
        pass_a_failed=first_failed,
        pass_b_failed=second_failed,
    )
    print()
    if not check.can_relock:
        print(paint("   两槽一致性校验未通过，拒绝回锁：", C.RED + C.BOLD))
        for r in check.reasons:
            print(f"     · {r}")
        print()
        print("  设备现在两槽都刷了同一包，但校验异常。")
        print("  为安全起见不回锁；重新平刷完整两遍后再试。")
        print()
        return 1

    print(paint(f"   两槽都刷入了同一原厂包（{other} + {cur}），均成功", C.GREEN + C.BOLD))
    print()

    # ---- 6) 确保激活槽回到原槽（第二轮已刷到 cur，这里再确认一次）----
    print(paint(f"  确认激活槽为 {cur}…", C.CYAN))
    res = fb.run(f"--set-active={cur}", timeout=120)
    if not fb.ok(res):
        print(paint("   切回原槽失败，已中止，不会回锁。", C.RED + C.BOLD))
        print()
        return 1

    # ---- 7) 回锁 ----
    print(paint("  回锁会清空数据并重启，请勿中断。", C.YELLOW))
    _print_lock_device_prompt()
    res = fb.run("flashing", "lock", timeout=300)
    if not fb.ok(res):
        print(paint(f"   回锁命令失败：{res.combined.strip()[:200]}", C.RED + C.BOLD))
        print("     常见原因：设备端选了 do not lock（取消回锁），或镜像非原厂签名。")
        print("     设备仍解锁，可重新运行本命令再试。")
        print()
        return 1

    print()
    print(paint("   回锁成功。设备会格式化数据并重启。", C.GREEN + C.BOLD))
    print("     首次开机较慢（重新加密数据），属正常现象。")
    print()
    return 0


def cmd_arb(args: argparse.Namespace) -> int:
    """ARB 熔断检测：判断降级是否会变砖。"""
    from .core.arb import (
        ArbVerdict,
        compare_arb,
        parse_xbl_config,
        ArbError,
        read_device_arb_adb,
        read_device_arb_fastboot,
    )
    from .device.discover import DeviceMode, detect
    from .device.runner import AdbRunner, FastbootRunner

    # ---- 包的 ARB ----
    pkg_arb = None
    img_dir = Path(args.images)
    candidates = [img_dir / "xbl_config.img", img_dir / "xbl_config_a.img"]
    if args.xbl_config:
        candidates.insert(0, Path(args.xbl_config))

    for cand in candidates:
        if cand.exists():
            try:
                pkg_arb = parse_xbl_config(cand)
                pkg_arb.source = str(cand)
                break
            except ArbError as exc:
                print(f"  {paint('!!', C.YELLOW)} 解析 {cand.name} 失败: {exc}")

    # ---- 设备的 ARB ----
    dev_arb = None
    dev_note = None
    dev = detect(adb_server_port=args.adb_port)
    if dev:
        if dev.mode is DeviceMode.ADB:
            adb = AdbRunner(server_port=args.adb_port)
            dev_arb = read_device_arb_adb(adb, dev.serial)
            if dev_arb is None:
                from .core.arb import arb_root_hint

                dev_note = (
                    "设备在 ADB 模式但无法读取 ARB。\n"
                    f"       {arb_root_hint()}\n"
                    "       也可以把设备切到 fastboot 模式用 fetch 读取，\n"
                    "       但部分一加机型（含平板 Pro）的 bootloader 不支持 fetch。"
                )
        elif dev.mode in (DeviceMode.FASTBOOT, DeviceMode.FASTBOOTD):
            dev_arb = read_device_arb_fastboot(
                FastbootRunner(),
                on_notice=lambda m: print(f"  {paint('·', C.DIM)} {m}"),
            )
    else:
        dev_note = "未连接设备。只能参考包侧 ARB 判断。"

    print()
    print(paint("╭─ ARB 熔断检测 " + "─" * 42, C.BOLD))
    if pkg_arb:
        print(f"│ 包内 xbl_config : {paint(pkg_arb.describe(), C.CYAN)}")
    else:
        print(f"│ 包内 xbl_config : {paint('未能读取', C.YELLOW)}")
    if dev_arb:
        print(f"│ 设备当前        : {paint(dev_arb.describe(), C.CYAN)}   [{dev_arb.source}]")
    else:
        print(f"│ 设备当前        : {paint('未能读取', C.YELLOW)}")
    print(paint("╰" + "─" * 56, C.BOLD))
    print()

    cmp = compare_arb(pkg_arb, dev_arb)
    colors = {
        ArbVerdict.SAFE: C.GREEN,
        ArbVerdict.UPGRADE: C.GREEN,
        ArbVerdict.BRICK: C.RED,
        ArbVerdict.UNKNOWN: C.YELLOW,
    }
    print(paint(f"  结论: {cmp.verdict.value}", colors[cmp.verdict] + C.BOLD))
    print(f"  {cmp.message}")
    print()

    if cmp.verdict is ArbVerdict.UNKNOWN:
        if dev_note:
            print(f"  原因：{dev_note}")
            print()
        print("   无法确认设备侧 ARB 时，请勿降级到更低的系统版本。")
        print()
        if pkg_arb is not None:
            if pkg_arb.arb_index >= 1:
                print(
                    paint(
                        f"  注意：本包 xbl_config 的 ARB = {pkg_arb.arb_index}。",
                        C.YELLOW + C.BOLD,
                    )
                )
                print("        ARB ≥ 1 表示该版本已引入防回滚熔断 ——")
                print("        一旦刷入，将无法再降级到 ARB 更低的版本（不可逆）。")
                print("        如果还没刷，请先在社区确认目标版本是否已熔断。")
            else:
                print(
                    paint(
                        f"  本包 xbl_config 的 ARB = {pkg_arb.arb_index}，"
                        "降级不会触发熔断。",
                        C.GREEN,
                    )
                )
        print()

    return 0 if cmp.verdict is not ArbVerdict.BRICK else 1


def cmd_selfcheck(args: argparse.Namespace) -> int:
    """环境自检。"""
    from .device.selfcheck import format_selfcheck, run_selfcheck

    print()
    print(paint("╭─ 环境自检 " + "─" * 45, C.BOLD))
    print()
    items = run_selfcheck()
    print(format_selfcheck(items))
    print()

    from .device.selfcheck import Level

    return 1 if any(i.level is Level.ERROR for i in items) else 0


def cmd_data_dir(args: argparse.Namespace) -> int:
    """查看或设置 .deb 版的统一自定义数据目录（不影响免安装便携 CLI 版）。"""
    if args.path:
        try:
            target = set_configured_data_dir(args.path)
        except ValueError as exc:
            print(paint(f"  设置失败：{exc}", C.RED))
            return 1
        print()
        print(paint(f"  已保存统一自定义数据目录：{target}", C.GREEN + C.BOLD))
        print(f"    · 解包镜像 (work)     : {target / 'work'}")
        print(f"    · Root 文件 (root-work): {target / 'root-work'}")
        print(f"    · 分区备份 (backups)  : {target / 'backups'}")
        print()
        return 0

    root = default_data_root()
    print()
    if root is not None:
        print(paint(f"  当前统一数据根目录：{root}", C.BOLD))
        print(f"    · work      : {root / 'work'}")
        print(f"    · root-work : {root / 'root-work'}")
        print(f"    · backups   : {root / 'backups'}")
    elif is_system_deb_install():
        print(paint("  当前为 .deb 安装形态，尚未设置统一自定义数据目录。", C.YELLOW))
        print("  请执行：lrom data-dir /path/to/your/LromDir")
        print("  或在桌面端（lrom-desktop）顶部直接选择目录。")
    else:
        print(paint("  当前为免安装便携 CLI 版，保持当前目录相对路径：", C.BOLD))
        print("    · work/ · root-work/ · backups/")
    print()
    return 0


def cmd_uninstall(args: argparse.Namespace) -> int:
    """安全卸载 Lrom 自身与所选缓存（永久保护 backups/）。"""
    from .core.uninstall import UninstallOptions, detect_install_info, execute_uninstall

    info = detect_install_info()
    print()
    print(paint(f"  Lrom 安全卸载 · 当前形态：{info.mode_label}", C.BOLD))
    print()
    for it in info.items:
        state = f"{format_bytes(it.size_bytes)}" if it.exists else "不存在"
        print(f"    · {it.label}: {it.path} ({state})")
    if info.protected_backups and info.protected_backups.exists:
        print(
            paint(
                f"    [受保护] {info.protected_backups.label}: "
                f"{info.protected_backups.path} ({format_bytes(info.protected_backups.size_bytes)})",
                C.GREEN,
            )
        )
    print()

    opts = UninstallOptions(
        remove_deb=bool(args.purge_deb),
        remove_path_link=True,
        remove_config=not bool(args.keep_config),
        remove_work=bool(args.remove_work),
        remove_root_work=bool(args.remove_root_work),
        dry_run=bool(args.dry_run),
        use_pkexec=False,
    )

    if not args.dry_run and not args.yes:
        ans = input("  确认执行以上卸载操作？(输入 yes 确认，其他取消): ").strip().lower()
        if ans != "yes":
            print("  已取消卸载。")
            return 0

    res = execute_uninstall(opts, on_log=lambda m, _lvl: print(f"  {m}"))
    print()
    return 0 if res.ok else 1


def _find_stock_image(explicit: Path | None) -> Path | None:
    """定位原厂 init_boot.img。

    优先级：
      1. 用户显式指定
      2. unpacked/rom/init_boot.img（全量包解出的，版本最可靠）
      3. unpacked/rom/boot.img（老设备，但会因无 ramdisk 被拦下）
    """
    if explicit:
        return Path(explicit)
    for cand in ("unpacked/rom/init_boot.img", "unpacked/rom/boot.img"):
        p = Path(cand)
        if p.is_file():
            return p
    return None


def cmd_root(args: argparse.Namespace) -> int:
    """自动化 root。"""
    from .core import root as rt
    from .device.discover import DeviceMode, detect

    print()
    print(paint("╭─ 自动化 Root " + "─" * 46, C.BOLD))
    print()

    # --- 定位镜像 ---
    image = _find_stock_image(args.image)
    if image is None:
        print(paint("   找不到原厂镜像。", C.RED))
        print()
        print("  请先从全量 ROM 包解出 init_boot：")
        print(f"    {paint('./lrom unpack <ROM包> --partitions init_boot', C.CYAN)}")
        print("  或用 -i 指定 init_boot.img 路径。")
        print()
        return 1

    # --- 设备状态 ---
    device = detect(adb_server_port=args.adb_port)
    if device is None:
        print(paint("   未检测到设备。", C.RED))
        print("  请先连接设备并确认能识别（./lrom devices）。")
        print()
        return 1

    if device.mode is DeviceMode.FASTBOOT or device.mode is DeviceMode.FASTBOOTD:
        print(paint("   设备当前在 fastboot 模式。", C.YELLOW))
        print("  root 流程需要先读取设备信息，请开机启动后再运行。")
        print()
        return 1

    if device.locked is None:
        print(
            paint(
                "   无法确认 Bootloader 是否已解锁，请自行确认。",
                C.YELLOW,
            )
        )
        print()
    elif str(device.locked) != "0":
        print(paint("   Bootloader 未解锁，无法刷写。", C.RED))
        print()
        print("  可能的原因：")
        print("    · 从未执行过 OEM 解锁（开发者选项 → OEM 解锁）")
        print("    · 使用了「临时 root」（fastboot boot）但未持久化")
        print()
        print("  注意：解锁会清空全部用户数据。")
        print()
        return 1

    # --- 选择刷入模式（由使用者选择，不替用户判断）---
    flash_mode = _choose_flash_mode(args.flash_mode)

    # --- 生成计划 ---
    method = rt.RootMethod(args.method)
    plan = rt.build_root_plan(
        image=image,
        method=method,
        partition=args.partition,
        device=device,
        flash_mode=flash_mode,
    )
    if args.kmi:
        plan.kmi = args.kmi

    print(plan.describe())

    if not plan.can_proceed:
        print(paint("  存在阻止执行的问题，已停止。", C.RED))
        print()
        return 1

    if args.dry_run:
        print(paint("  这是预演（--dry-run），未做任何修改。", C.YELLOW))
        print()
        return 0

    # --- 确认 ---
    if not args.yes:
        from .tui.menu import confirm

        if not confirm(
            f"确认 patch 并刷入 {plan.partition}？（会先记录原厂镜像指纹，可回滚）"
        ):
            print("\n  已取消。\n")
            return 0

    workdir = _resolve_cli_dir(args.workdir, "root-work")
    if workdir is None:
        return 1
    workdir.mkdir(parents=True, exist_ok=True)

    # --- 步骤 1：记录原厂底图指纹（回滚基础，必须在任何写操作之前）---
    # 若源镜像本身就是「解包出来的原厂镜像」（解包目录带 unpacked.json），
    # 则不再重复复制一份（冗余）；只记录路径+sha256+机型版本。
    # 只有用户用 -i 指定了外部镜像时，才复制一份独立副本。
    is_unpacked_stock = (image.parent / "unpacked.json").exists()
    print()
    print(paint("  [1/5] 记录原厂镜像指纹…" if is_unpacked_stock else "  [1/5] 留存原厂镜像…", C.CYAN))
    try:
        stock_copy = rt.save_stock_image(
            image,
            workdir=workdir,
            partition=plan.partition,
            device_model=getattr(device, "model", None),
            device_codename=getattr(device, "codename", None),
            device_build_id=getattr(device, "build_id", None),
            source_package=str(image),
            source_version=getattr(device, "build_id", None),
            copy_file=not is_unpacked_stock,
        )
    except OSError as exc:
        print(paint(f"   记录原厂镜像失败：{exc}", C.RED))
        print("  为安全起见已中止（没有底图指纹就不刷写）。")
        print()
        return 1
    print(f"        {stock_copy}")
    if is_unpacked_stock:
        print("        （源即解包出的原厂镜像，未重复复制；回滚时直接用该镜像）")
    print(f"        sha256 {plan.stock_sha256[:32]}…")

    # --- 步骤 2：patch ---
    print()
    patched: Path | None = None

    if method is rt.RootMethod.KSUD:
        print(paint("  [2/5] 用 ksud patch 镜像…", C.CYAN))
        out = workdir / f"{plan.partition}-patched-{time_str()}.img"
        result = rt.patch_with_ksud(
            image=image,
            output=out,
            ksud=plan.ksud_path,
            kmi=plan.kmi,
            on_line=lambda s: None,
        )
        if not result.ok:
            print(paint(f"   {result.message}", C.RED))
            print()
            return 1
        patched = result.output
        print(f"        产出 {patched}")
    elif method is rt.RootMethod.OFFLINE:
        # 脱机一键：自动获取 ksud 引擎（ksud 内置 LKM），PC 侧 patch
        from .core.offline_root import ensure_engine, offline_patch

        engine_key = getattr(args, "engine", None) or "ksu"
        print(paint(f"  [2/5] 脱机 patch（引擎 {engine_key}，自动获取 ksud）…", C.CYAN))
        try:
            eng = ensure_engine(
                workdir / "engine",
                kmi=plan.kmi,
                engine=engine_key,
                ksud_path=getattr(args, "ksud", None),
                allow_download=True,
                on_notice=lambda m: print(f"        {m}"),
            )
        except Exception as exc:  # noqa: BLE001
            print(paint(f"   获取 patch 引擎失败：{exc}", C.RED))
            print()
            return 1
        for w in eng.warnings:
            print(paint(f"         {w}", C.YELLOW))
        out = workdir / f"{plan.partition}-patched-{time_str()}.img"
        result = offline_patch(image, out, kmi=plan.kmi, engine=eng, on_line=lambda s: None)
        if not result.ok:
            print(paint(f"   {result.message}", C.RED))
            print()
            return 1
        patched = result.output
        print(f"        产出 {patched}")
    else:
        from .device.runner import AdbRunner

        print(paint("  [2/5] 推送镜像到设备…", C.CYAN))
        adb = AdbRunner(server_port=args.adb_port)
        try:
            remote = rt.push_for_app_patch(image=image, adb=adb)
        except rt.RootError as exc:
            print(paint(f"   {exc}", C.RED))
            print()
            return 1
        print(f"        已推送到 {remote}")
        print()
        print(paint("  请现在在手机上操作：", C.BOLD))
        print("    1. 安装 KernelSU Manager（或 Magisk）APK")
        print(f"    2. 打开后选择「安装 / Install」→「选择文件 / Select a file」")
        print(f"    3. 选中 {remote}")
        print("    4. 等待修补完成，确认已导出到 Download 目录")
        print()
        try:
            input(paint("  修补完成后按回车继续…", C.DIM))
        except (EOFError, KeyboardInterrupt):
            print("\n  已取消。\n")
            return 130

        print(paint("  [2b/5] 拉回修补后的镜像…", C.CYAN))
        try:
            patched = rt.pull_app_patched(dest_dir=workdir, adb=adb)
        except rt.RootError as exc:
            print(paint(f"   {exc}", C.RED))
            print()
            return 1
        if patched is None:
            print(paint("   没在设备上找到修补后的镜像。", C.RED))
            print("  请确认 Manager 已导出 .img 到 Download 目录。")
            print()
            return 1
        print(f"        已拉回 {patched}")

    # --- 步骤 3：校验 ---
    print()
    print(paint("  [3/5] 校验 patch 结果…", C.CYAN))
    ok, problems = rt.verify_patched_image(
        stock=image, patched=patched, partition_size=plan.partition_size
    )
    if not ok:
        print(paint("   校验未通过，已中止（不会刷入）：", C.RED))
        for p in problems:
            print(f"        - {p}")
        print()
        return 1
    print("         大小、header、ramdisk、AVB footer 均正常")
    print(f"        sha256 {rt._sha256(patched)[:32]}…")

    # --- 步骤 4：刷写 ---
    print()
    print(paint("  [4/5] 刷入…", C.CYAN))
    if plan.flash_mode.value == "fastboot":
        print(paint("        会先把设备切到 Fastboot 模式", C.DIM))
    else:
        print(paint("        会先把设备切到 FastbootD 模式", C.DIM))
    ok, detail = rt.flash_patched_image(
        image=patched,
        partition=plan.partition,
        partition_size=plan.partition_size,
        flash_mode=plan.flash_mode,
        on_notice=lambda msg: print(paint(f"        {msg}", C.YELLOW)),
    )
    if not ok:
        print(paint("   刷写失败：", C.RED))
        print(f"    {detail}")
        print()
        print(f"  原厂镜像已保存在：")
        print(f"    {stock_copy}")
        print()
        print("  可以这样恢复：")
        print(
            paint(
                f"    fastboot flash {plan.partition} {stock_copy}",
                C.CYAN,
            )
        )
        print()
        return 1
    print("         刷写完成")

    # --- 步骤 5：收尾（永不自动重启）---
    print()
    print(paint("  [5/5] 完成", C.GREEN + C.BOLD))
    print()
    print("  请手动重启设备：")
    print(paint("    fastboot reboot", C.CYAN))
    print()
    print("  重启后验证 root：")
    print(paint("    adb shell su -c id", C.CYAN))
    print()
    print("  出问题可随时用原厂镜像恢复：")
    print(paint(f"    fastboot flash {plan.partition} {stock_copy}", C.CYAN))
    print()
    return 0


def _choose_flash_mode(explicit: str | None):
    """决定刷入模式。未显式指定时交互询问。"""
    from .core.root import FlashMode
    from .tui.menu import ask

    if explicit == "fastboot":
        return FlashMode.FASTBOOT
    if explicit == "fastbootd":
        return FlashMode.FASTBOOTD

    print()
    print(paint("  选择刷入模式：", C.BOLD))
    print("    [1] Fastboot  （bootloader 模式，常规，默认）")
    print("    [2] FastbootD （用户空间模式）")
    print()
    print(paint("        提示：如果设备的 OCDT 分区被抹掉，bootloader 会进不去，", C.DIM))
    print(paint("              此时只能选 FastbootD（它由系统里的 fastbootd 服务启动，", C.DIM))
    print(paint("              不依赖 OCDT）。", C.DIM))
    print()
    choice = ask("请选择", "1")
    print()
    return FlashMode.FASTBOOTD if choice.strip() == "2" else FlashMode.FASTBOOT


def time_str() -> str:
    import time

    return time.strftime("%Y%m%d-%H%M%S")



def cmd_fetch_manager(args: argparse.Namespace) -> int:
    """下载 root 管理器 APK —— Lrom 唯一的联网命令。"""
    from .core import manager_fetch as mf

    print()
    print(paint("╭─ 下载 root 管理器 " + "─" * 40, C.BOLD))
    print()

    # 联网协议公示（每次都要打，不能只写在文档里）
    print(paint("  这是 Lrom 唯一会联网的功能。承诺如下：", C.BOLD))
    print("    · 只访问 api.github.com / github.com / objects.githubusercontent.com")
    print("    · 只下载文件，绝不执行任何远程代码或脚本")
    print("    · 下载后强制校验 sha256，不匹配立即丢弃")
    print("    · 不发送任何设备信息、序列号或统计（零遥测）")
    print()

    try:
        source = mf.resolve_manager_source(args.source)
    except mf.FetchError as exc:
        print(paint(f"   {exc}", C.RED))
        print()
        return 1

    channel_label = "正式版" if args.channel == "stable" else "测试版"
    print(f"  来源  : {source.label}  ({source.repo})")
    print(f"  渠道  : {channel_label}")
    print()

    print(paint("  正在查询最新版本…", C.CYAN))
    try:
        release = mf.fetch_latest_release(source, channel=args.channel)
    except mf.FetchError as exc:
        print(paint(f"   {exc}", C.RED))
        print()
        return 1

    tag_line = release.tag
    if release.prerelease:
        tag_line += paint("  (预发布)", C.YELLOW)
    print(f"  最新版本: {tag_line}")
    if release.published_at:
        print(f"  发布时间: {release.published_at}")
    print()

    # 读取设备架构，用于挑选匹配的 APK（无设备则按通用包处理）
    device_abi = None
    try:
        from .device.discover import DeviceMode as _DM
        from .device.discover import detect as _detect

        _dev = _detect(adb_server_port=getattr(args, "adb_port", None))
        if _dev is not None and _dev.mode is _DM.ADB:
            device_abi = getattr(_dev, "abi", None)
    except Exception:  # noqa: BLE001
        device_abi = None
    if device_abi:
        print(f"  设备架构: {device_abi}")
        print()

    try:
        if args.asset:
            asset = next(
                (a for a in release.assets if a.name == args.asset), None
            )
            if asset is None:
                names = ", ".join(a.name for a in release.assets)
                raise mf.FetchError(
                    f"Release 里没有 {args.asset!r}。可用：{names}"
                )
        else:
            asset = mf.pick_asset(release, source, device_abi=device_abi)
    except mf.FetchError as exc:
        print(paint(f"   {exc}", C.RED))
        print()
        return 1

    digest = asset.sha256
    print(f"  文件  : {asset.name}")
    print(f"  大小  : {asset.size:,} 字节 ({asset.size / 1024 / 1024:.1f} MB)")
    print(f"  sha256: {digest or paint('（未提供，将拒绝下载）', C.RED)}")
    print()

    if not args.yes:
        from .tui.menu import confirm

        if not confirm("确认下载？"):
            print("\n  已取消。\n")
            return 0

    dest = _resolve_cli_dir(args.dest, "root-work")
    if dest is None:
        return 1
    print()
    print(paint(f"  下载到 {dest}/ …", C.CYAN))

    last = {"pct": -1}

    def on_progress(done: int, total: int) -> None:
        if total <= 0:
            return
        pct = int(done * 100 / total)
        if pct != last["pct"]:
            last["pct"] = pct
            print(f"\r        {pct:3d}%  ({done:,}/{total:,})", end="", flush=True)

    try:
        path = mf.download_asset(
            asset, dest, expected_sha256=digest, on_progress=on_progress
        )
    except mf.FetchError as exc:
        print()
        print(paint(f"   {exc}", C.RED))
        print()
        return 1

    print("\r" + " " * 50 + "\r", end="")
    print(paint("   下载完成，校验通过", C.GREEN))
    print()
    # 下载后的本机物理位置要明确标注，避免用户找不到文件
    abs_path = path.resolve()
    print(f"  {paint('保存位置', C.BOLD)}: {abs_path}")
    print(f"  大小: {abs_path.stat().st_size / 1024 / 1024:.1f} MB")
    print()

    # 有设备就直接装进去；没有就提示插设备
    status, detail = mf.install_manager_apk(
        abs_path, adb_server_port=getattr(args, "adb_port", None)
    )
    if status == "installed":
        print(paint("   已自动安装到设备", C.GREEN))
        # 装进设备后就删掉本地安装包，避免残留在磁盘上
        # （只在安装成功时删；失败或没设备时必须留着，供手动安装）
        try:
            abs_path.unlink()
            print(paint("   已删除本地安装包（无需保留）", C.DIM))
        except OSError as exc:  # noqa: BLE001
            print(paint(f"  ! 本地安装包删除失败：{exc}", C.YELLOW))
            print(f"    {abs_path}")
    elif status == "no_device":
        print(paint("  ! 未检测到设备，APK 已保存在本机", C.YELLOW))
        print(f"    {detail}")
    else:
        print(paint("   自动安装失败", C.RED))
        print(f"    {detail}")
        print(paint(f"    可手动安装：adb install -r {abs_path}", C.CYAN))
    print()

    if status != "installed":
        print("  安装后可继续用 APP 方式跑 root：")
        print(paint("    ./lrom root --method app", C.CYAN))
        print()
    return 0
