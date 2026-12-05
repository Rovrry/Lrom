"""终端输出样式（ui.py）测试 + 「项目不再使用 emoji」回归闸。

本轮需求：
  · 按输出类别给不同文字底色；重要提示/报错 → 红色底色；
  · 去掉项目里的 emoji / 象形符号；
  · 备份时显示时长，避免误判卡死。
"""

from __future__ import annotations

import pathlib

from lrom import ui


def test_format_duration():
    assert ui.format_duration(0) == "00:00"
    assert ui.format_duration(65) == "01:05"
    assert ui.format_duration(3725) == "1:02:05"


def test_format_bytes():
    assert ui.format_bytes(512) == "512 B"
    assert ui.format_bytes(2 * 1024 ** 2) == "2.0 MB"
    assert ui.format_bytes(3 * 1024 ** 3) == "3.00 GB"


def test_status_is_plain_when_not_tty():
    # pytest 的 stdout 不是 TTY，应返回纯文本（便于断言/重定向）
    out = ui.status("error", "失败")
    assert "失败" in out
    assert "\033[" not in out


def test_no_pictograph_emoji_in_source():
    """项目源码里不应再残留 ✓ ✗ ⚠ ⛔ ★ ● ○ 🔒 或其它 emoji。"""
    bad = set("\u2713\u2717\u26a0\u26d4\u2605\u25cf\u25cb\U0001f512")
    root = pathlib.Path(__file__).resolve().parents[2] / "src" / "lrom"
    offenders = []
    for p in root.rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        for ch in text:
            if ch in bad or 0x1F000 <= ord(ch) <= 0x1FAFF:
                offenders.append((p.name, hex(ord(ch))))
                break
    assert not offenders, f"仍有 emoji/象形符号: {offenders}"


def test_display_width_and_pad():
    assert ui.display_width("adb") == 3
    assert ui.display_width("设备") == 4  # 全角按 2 列
    assert ui.display_width("\033[32m通过\033[0m") == 4  # 剥离 ANSI
    assert ui.pad("adb", 5) == "adb  "
    assert ui.pad("设备", 6) == "设备  "
    assert ui.pad("1", 3, align="right") == "  1"


def test_panel_borders_align_on_cjk_and_ansi():
    rendered = ui.panel(
        [
            ui.kv_line("设备", "OnePlus 13  [ADB]  槽位 _a", label_width=8),
            "---",
            ui.kv_line("ROM 包", "PJZ110_16.0.5.1201(CN01).zip", label_width=8),
        ],
        title="Lrom · 一加线刷工具箱",
        right_tag="v0.9.2",
        width=76,
    )
    widths = {ui.display_width(ln) for ln in rendered.splitlines()}
    # 含左侧 2 列缩进，每一行视觉宽度必须完全一致（右边框严格封口）
    assert widths == {78}


def test_format_table_aligns_cjk_headers():
    lines = ui.format_table(
        ["分区名", "大小(MB)", "类型"],
        [["system", "4,096", "REPLACE_XZ"], ["my_stock", "3,800", "REPLACE_XZ"]],
        aligns=["left", "right", "left"],
        header_color="",
        rule_color="",
    )
    assert len(lines) == 4
    # 表头与分隔线列数一致
    assert ui.display_width(lines[0]) >= ui.display_width(lines[1])


def test_menu_renders_wide_and_narrow_modes(monkeypatch):
    from lrom.tui import menu

    class _Sess:
        package = None
        unpacked = False
        image_dir = None

    monkeypatch.setenv("LROM_COLUMNS", "100")
    wide = menu.build_menu(_Sess(), True)
    monkeypatch.setenv("LROM_COLUMNS", "70")
    narrow = menu.build_menu(_Sess(), True)

    # 宽屏双列更紧凑（行数显著少于窄屏单列）
    assert len(wide.splitlines()) < len(narrow.splitlines())
    for text in (wide, narrow):
        for n in range(0, 18):
            assert f"{n})" in text


def test_no_personal_info_leaks_in_repo():
    """防止本机绝对路径、桌面路径或私人邮箱重新混入公开仓库。"""
    repo = pathlib.Path(__file__).resolve().parents[2]
    bad_tokens = ("$HOME/桌面", "/home/rov", "toymihing@gmail.com", "Kali GNU/Linux")
    targets = [
        repo / "README.md",
        repo / "pyproject.toml",
        repo / "install.sh",
        repo / "lrom",
        *list((repo / "src" / "lrom").rglob("*.py")),
        *list((repo / "docs").rglob("*.md")),
    ]
    hits = []
    for p in targets:
        if not p.exists():
            continue
        content = p.read_text(encoding="utf-8", errors="ignore")
        for tok in bad_tokens:
            if tok in content:
                hits.append((str(p.relative_to(repo)), tok))
    assert not hits, f"检测到疑似个人信息残留: {hits}"
