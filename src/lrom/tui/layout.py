"""TUI 布局与面板渲染（纯标准库，自适应宽屏双列 / 窄屏单列）。"""

from __future__ import annotations

from typing import Callable

from .. import __version__
from ..ui import (
    Style,
    kv_line,
    pad,
    paint,
    panel,
    section_rule,
    status,
    term_width,
    two_column,
)

__all__ = [
    "MODE_LABEL",
    "render_banner",
    "render_header",
    "build_menu",
    "render_flash_mode_panel",
    "render_about_panel",
]

MODE_LABEL: dict[str, tuple[str, str]] = {
    "adb": ("ADB", Style.GREEN),
    "fastboot": ("Fastboot", Style.CYAN),
    "fastbootd": ("FastbootD", Style.CYAN),
    "unauthorized": ("未授权", Style.YELLOW),
    "": ("未连接", Style.RED),
}

# 菜单分组定义：(编号, 标签, 简短说明)
_LEFT_SECTIONS: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "刷写流程",
        [
            ("1", "解全量包", "选择 ROM 包并解出镜像"),
            ("2", "预演检查", "不写设备，选模式预演"),
            ("3", "线刷全量包", "普通/强力/回锁/仅FBD"),
            ("4", "只刷指定分区", "手动挑选目标分区"),
        ],
    ),
    (
        "安全与防护",
        [
            ("5", "全量备份", "全分区+GPT+XML(root)"),
            ("6", "ARB 熔断检测", "防降级硬砖校验"),
        ],
    ),
    (
        "Root 管理",
        [
            ("7", "获取 Root", "patch init_boot 并刷入"),
            ("8", "只下载管理器", "单独下载 APK 不走 root"),
            ("9", "回滚 Root", "刷回原厂 init_boot"),
        ],
    ),
]

_RIGHT_SECTIONS: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "设备工具",
        [
            ("10", "设备信息", "型号/版本/槽位/分区"),
            ("11", "重启设备", "Fastboot / FBD / 系统"),
            ("12", "环境自检", "adb / fastboot / udev"),
            ("13", "修复FastbootD", "刷回 recovery 恢复 FBD"),
            ("14", "关于", "项目定位与设计原则"),
        ],
    ),
    (
        "高级（高风险）",
        [
            ("15", "BL 解锁", "解锁 BL（会清空数据）"),
            ("16", "BL 回锁", "回锁 BL（需两槽原厂）"),
            ("17", "诊断/救砖", "只读诊断救砖路径"),
        ],
    ),
]


def _layout_width() -> int:
    """主界面内容区总宽度（扣除两侧各 2 列边距）。"""
    return max(58, term_width(default=92, min_width=62, max_width=100) - 4)


def render_banner(subtitle: str = "一加（OnePlus）Linux 线刷工具箱") -> str:
    """渲染启动页顶部标题栏。"""
    w = _layout_width()
    return panel(
        [f"{paint('Lrom', Style.BOLD + Style.CYAN)}  ·  {subtitle}"],
        title="OnePlus Toolkit",
        right_tag=paint(f"v{__version__}", Style.DIM),
        width=w,
        border_color=Style.CYAN,
        title_color=Style.BOLD + Style.CYAN,
    )


def render_header(
    sess,
    mon=None,
    *,
    edl_checker: Callable | None = None,
) -> str:
    """渲染主菜单顶部一体化状态仪表盘（设备实时状态 + 当前 ROM 包）。"""
    from ..core.edl_db import EdlRisk

    w = _layout_width()
    body: list[str] = []

    snap = mon.snapshot if mon else None
    if snap and snap.present:
        label, color = MODE_LABEL.get(snap.mode, (snap.mode, Style.GREEN))
        model_name = snap.model or snap.codename or "未知型号"
        dev_parts = [
            paint(model_name, Style.BOLD),
            paint(f"[{label}]", color + Style.BOLD),
        ]
        if snap.slot:
            dev_parts.append(paint(f"槽位 _{snap.slot}", Style.CYAN))
        body.append(kv_line("设备", "  ".join(dev_parts), label_width=8))

        facts: list[str] = []
        if snap.android_version:
            facts.append(f"Android {snap.android_version}")
        if snap.build_id:
            facts.append(paint(snap.build_id, Style.DIM))
        if snap.locked == "0":
            facts.append(paint("BL 已解锁", Style.GREEN))
        elif snap.locked == "1":
            facts.append(paint("BL 已锁定", Style.RED))
        else:
            facts.append(paint("BL 状态未知", Style.YELLOW))
        if facts:
            body.append(kv_line("系统", "  ·  ".join(facts), label_width=8))

        if edl_checker is not None:
            edl_res, _ = edl_checker(snap, snap.build_id or None)
            if edl_res is not None and edl_res.risk is EdlRisk.LIKELY_FUSED:
                body.append(
                    kv_line(
                        "9008",
                        paint("! 9008 免授权已熔断（不可逆，降级无效）", Style.YELLOW),
                        label_width=8,
                    )
                )
    else:
        body.append(
            kv_line(
                "设备",
                f"{paint('未连接', Style.RED)}  {paint('请检查数据线与 USB 调试', Style.DIM)}",
                label_width=8,
            )
        )

    body.append("---")

    if sess.package:
        info = sess.package_info()
        size_txt = ""
        try:
            size_txt = f"  ·  {sess.package.stat().st_size / (1024 ** 3):.2f} GB"
        except OSError:
            size_txt = ""
        body.append(
            kv_line(
                "ROM 包",
                f"{paint(sess.package.name, Style.CYAN)}{paint(size_txt, Style.DIM)}",
                label_width=8,
            )
        )

        spec: list[str] = []
        if info and info.product_name:
            model = info.product_name
            if info.pre_device:
                model += f"（{info.pre_device}）"
            spec.append(f"机型 {paint(model, Style.BOLD)}")
        if info and info.android_version:
            spec.append(f"Android {info.android_version}")
        if info and info.version_name:
            spec.append(f"版本 {info.version_name}")
        if spec:
            body.append(kv_line("规格", "  ·  ".join(spec), label_width=8))

        pkg_status: list[str] = []
        if info and info.manifest:
            pkg_status.append(f"分区 {len(info.manifest.partitions)}")
        if sess.unpacked:
            n = len(list(sess.image_dir.glob("*.img")))
            pkg_status.append(paint(f"已解包 {n} 个镜像", Style.GREEN))
        else:
            pkg_status.append(paint("尚未解包", Style.DIM))
        if pkg_status:
            body.append(kv_line("状态", "  ·  ".join(pkg_status), label_width=8))

        body.append(kv_line("路径", paint(str(sess.package), Style.DIM), label_width=8))
    else:
        body.append(
            kv_line(
                "ROM 包",
                f"{paint('未选择', Style.DIM)}  {paint('输入 1 选择并解包一加全量包', Style.DIM)}",
                label_width=8,
            )
        )

    return panel(
        body,
        title="Lrom · 一加（OnePlus）Linux 线刷工具箱",
        right_tag=paint(f"v{__version__}", Style.DIM),
        width=w,
        border_color=Style.CYAN,
        title_color=Style.BOLD + Style.CYAN,
    )


def _format_menu_item(
    num: str,
    title: str,
    desc: str,
    *,
    num_w: int = 2,
    title_w: int = 14,
) -> str:
    num_s = paint(pad(num, num_w, align="right"), Style.CYAN + Style.BOLD)
    label_s = pad(title, title_w)
    desc_s = paint(desc, Style.DIM)
    return f" {num_s}) {label_s} {desc_s}"


def _build_section_block(
    sections: list[tuple[str, list[tuple[str, str, str]]]],
    col_width: int,
    *,
    title_w: int,
) -> list[str]:
    lines: list[str] = []
    for idx, (sec_title, items) in enumerate(sections):
        if idx > 0:
            lines.append("")
        lines.append(
            section_rule(
                sec_title,
                width=col_width,
                indent="",
                color=Style.DIM,
                title_color=Style.BOLD,
            )
        )
        for num, label, desc in items:
            lines.append(_format_menu_item(num, label, desc, num_w=2, title_w=title_w))
    return lines


def build_menu(sess, env_ok: bool) -> str:
    """渲染主菜单（宽终端自动双列一屏显示，窄终端自动单列折排）。"""
    total_w = _layout_width()
    lines: list[str] = []

    if not env_ok:
        lines.append(
            "  " + status("error", "环境未通过检测，设备功能可能不可用（输入 12 查看修复命令）")
        )
        lines.append("")

    # 宽屏（内容区 >= 86 列）采用紧凑双列，避免在 24~30 行终端里溢出滚动
    if total_w >= 86:
        gap = 4
        left_w = (total_w - gap) // 2
        right_w = total_w - gap - left_w

        left_col = _build_section_block(_LEFT_SECTIONS, left_w, title_w=13)
        right_col = _build_section_block(_RIGHT_SECTIONS, right_w, title_w=14)

        # 在右列底部放置退出与快捷提示，让左右高度尽量均衡
        right_col.append("")
        right_col.append(paint("─" * right_w, Style.DIM))
        right_col.append(
            _format_menu_item("0", "退出", "Ctrl+C 随时返回上级", num_w=2, title_w=14)
        )

        lines.extend(two_column(left_col, right_col, left_width=left_w, gap=gap, indent="  "))
    else:
        all_sections = _LEFT_SECTIONS + _RIGHT_SECTIONS
        block = _build_section_block(all_sections, total_w, title_w=14)
        lines.extend(f"  {ln}" if ln else "" for ln in block)
        lines.append("")
        lines.append(f"  {paint('─' * total_w, Style.DIM)}")
        lines.append(
            "  " + _format_menu_item("0", "退出", "Ctrl+C 随时返回上级", num_w=2, title_w=14)
        )

    return "\n".join(lines)


def render_flash_mode_panel(dry_run: bool) -> str:
    """渲染线刷模式选择面板。"""
    w = _layout_width()
    title = "选择线刷模式（预演，不写设备）" if dry_run else "选择一加线刷模式"
    rows = [
        _format_menu_item("1", "普通线刷", "刷当前槽，不重建逻辑分区（常规升级/降级）", num_w=1, title_w=12),
        _format_menu_item("2", "强力线刷", "刷当前槽，重建逻辑分区（修 super / 扩容失败）", num_w=1, title_w=12),
        _format_menu_item("3", "回锁线刷", "刷到另一槽并重建逻辑分区（回锁前洗双槽）", num_w=1, title_w=12),
        _format_menu_item("4", "仅FBD救砖", "进不了BL时：仅在FastbootD刷逻辑分区，不碰BL", num_w=1, title_w=12),
        "---",
        _format_menu_item("0", "返回上级", "取消并返回主菜单", num_w=1, title_w=12),
    ]
    return panel(
        rows,
        title=title,
        width=w,
        border_color=Style.CYAN,
        title_color=Style.BOLD,
    )


def render_about_panel() -> str:
    """渲染关于页卡片。"""
    w = _layout_width()
    rows = [
        kv_line("项目", f"{paint('Lrom', Style.BOLD + Style.CYAN)} v{__version__} · GPL-3.0-or-later", label_width=8),
        kv_line("定位", "面向一加（OnePlus）设备的 Linux 原生线刷工具箱", label_width=8),
        "---",
        paint("设计原则", Style.BOLD),
        "  · 不砖机 > 功能多：强制校验全量包、型号与 ARB 熔断",
        "  · 离线优先，零遥测（唯一联网：下载 Root 管理器 APK）",
        "  · 先出计划与预演，确认后再写入设备",
        "  · 永不自动重启设备，重启决策权完全交给用户",
        "---",
        kv_line("依赖", "零第三方依赖（仅 Python >= 3.10 标准库 + adb/fastboot）", label_width=8),
        kv_line("卸载", "直接删除本仓库目录即可，不在系统遗留文件", label_width=8),
    ]
    return panel(
        rows,
        title="关于 Lrom",
        width=w,
        border_color=Style.CYAN,
        title_color=Style.BOLD + Style.CYAN,
    )
