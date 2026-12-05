"""终端输出样式与纯标准库排版组件层。

设计约定：
  · 零第三方依赖，仅使用 Python 标准库；
  · 重要提示 / 报错 / 危险保留「红色文字底色」；成功 / 警告 / 信息用前景色，
    避免整屏色块过重；
  · 全程不使用 emoji 或象形符号，保证各终端字体渲染一致；
  · 所有宽度计算均剥离 ANSI 转义序列并按中日韩全角字符占 2 列计量，
    解决中英文混排错位与断框问题；
  · 非 TTY（管道/重定向/测试）或设置 ``NO_COLOR`` 时自动退化为纯文本。
"""

from __future__ import annotations

import os
import re
import shutil
import sys
import unicodedata

__all__ = [
    "Style",
    "C",
    "use_color",
    "paint",
    "band",
    "status",
    "strip_ansi",
    "display_width",
    "pad",
    "truncate",
    "term_width",
    "section_rule",
    "panel",
    "kv_line",
    "format_table",
    "two_column",
    "format_duration",
    "format_bytes",
]

_ANSI_RE = re.compile(r"\033\[[0-9;]*m")


class Style:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    # 前景
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    BLACK = "\033[30m"
    WHITE = "\033[97m"
    # 背景
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_MAGENTA = "\033[45m"
    BG_CYAN = "\033[46m"
    BG_WHITE = "\033[47m"


# 兼容旧模块中 `C.RED` / `C.CYAN` 写法
C = Style


def use_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _style_to_bg(style: str) -> str:
    """只把红色前景转为红底白字（用于报错 / 危险 / 拦截）；其余保持前景色。"""
    if Style.RED in style and Style.BG_RED not in style:
        return style.replace(Style.RED, Style.BG_RED + Style.WHITE)
    return style


def paint(text: str, style: str = "") -> str:
    if not style or not use_color():
        return text
    return f"{_style_to_bg(style)}{text}{Style.RESET}"


def band(text: str, bg: str, fg: str = "", *, bold: bool = False) -> str:
    """把文字渲染成「底色块」。"""
    if not use_color():
        return text
    lead = Style.BOLD if bold else ""
    return f"{lead}{bg}{fg}{text}{Style.RESET}"


def status(kind: str, text: str) -> str:
    """按类别渲染状态文字。

    约定：**只保留红色文字底色**用于「重要 / 报错 / 危险」；
    成功 / 警告 / 信息等改用前景色（不再加底色），避免整屏色块过重。
    """
    if kind in ("error", "important", "danger"):
        return band(f" {text} ", Style.BG_RED, Style.WHITE, bold=True)

    fg_map = {
        "ok": Style.GREEN,
        "success": Style.GREEN,
        "warn": Style.YELLOW,
        "warning": Style.YELLOW,
        "info": Style.CYAN,
        "note": Style.DIM,
    }
    fg = fg_map.get(kind, Style.CYAN)
    return paint(f" {text} ", f"{fg}{Style.BOLD}")


def format_duration(seconds: float) -> str:
    """秒 → ``HH:MM:SS``（不足 1 小时则 ``MM:SS``）。"""
    s = max(0, int(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:d}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def format_bytes(n: float) -> str:
    """字节 → 人类可读（GB/MB）。"""
    if n >= 1 << 30:
        return f"{n / (1 << 30):.2f} GB"
    if n >= 1 << 20:
        return f"{n / (1 << 20):.1f} MB"
    if n >= 1 << 10:
        return f"{n / (1 << 10):.1f} KB"
    return f"{int(n)} B"


def strip_ansi(text: str) -> str:
    """剥离 ANSI 颜色转义序列。"""
    return _ANSI_RE.sub("", text)


def display_width(text: str) -> int:
    """终端显示宽度（剥离 ANSI；中日韩全角按 2 列，组合字符按 0 列，其余按 1 列）。"""
    plain = strip_ansi(text)
    width = 0
    for ch in plain:
        if unicodedata.combining(ch):
            continue
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def pad(text: str, width: int, fill: str = " ", *, align: str = "left") -> str:
    """按**显示宽度**补齐对齐（支持 ANSI 颜色与中文全角）。"""
    need = width - display_width(text)
    if need <= 0:
        return text
    if align == "right":
        return fill * need + text
    if align == "center":
        left = need // 2
        right = need - left
        return fill * left + text + fill * right
    return text + fill * need


def truncate(text: str, max_width: int, ellipsis: str = "...") -> str:
    """按终端显示宽度安全截断（保留前缀 ANSI 序列并在末尾复位）。"""
    if max_width <= 0:
        return ""
    if display_width(text) <= max_width:
        return text

    ell_w = display_width(ellipsis)
    limit = max(0, max_width - ell_w)

    out: list[str] = []
    cur_w = 0
    has_ansi = False
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "\033":
            m = _ANSI_RE.match(text, i)
            if m:
                out.append(m.group(0))
                has_ansi = True
                i = m.end()
                continue
        ch = text[i]
        ch_w = 0 if unicodedata.combining(ch) else (
            2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        )
        if cur_w + ch_w > limit:
            break
        out.append(ch)
        cur_w += ch_w
        i += 1

    res = "".join(out) + (ellipsis if limit > 0 or max_width >= ell_w else "")
    if has_ansi and not res.endswith(Style.RESET):
        res += Style.RESET
    return res


def term_width(
    default: int = 88, *, min_width: int = 62, max_width: int = 104
) -> int:
    """获取适配后的终端宽度（支持 ``LROM_COLUMNS`` 覆盖，便于脚本/预览）。"""
    env_cols = os.environ.get("LROM_COLUMNS")
    if env_cols and env_cols.isdigit():
        cols = int(env_cols)
    else:
        cols = shutil.get_terminal_size((default, 24)).columns
    return max(min_width, min(max_width, cols))


def section_rule(
    title: str,
    width: int = 60,
    *,
    indent: str = "  ",
    color: str = Style.DIM,
    title_color: str = Style.BOLD,
) -> str:
    """渲染单行分节横线：``  ── 标题 ──────────``。"""
    prefix = "── "
    suffix = " "
    used = display_width(prefix) + display_width(title) + display_width(suffix)
    tail_len = max(3, width - used)
    bar_l = paint(prefix, color)
    bar_r = paint("─" * tail_len, color)
    head = paint(title, title_color) if title_color else title
    return f"{indent}{bar_l}{head}{suffix}{bar_r}"


def kv_line(label: str, value: str, label_width: int = 10, *, sep: str = " : ") -> str:
    """按中文显示宽度对齐的键值对行。"""
    return f"{pad(label, label_width)}{sep}{value}"


def panel(
    lines: list[str],
    *,
    title: str = "",
    right_tag: str = "",
    width: int | None = None,
    indent: str = "  ",
    border_color: str = Style.DIM,
    title_color: str = Style.BOLD,
) -> str:
    """渲染圆角矩形面板，所有行按显示宽度精确封口右侧边框。"""
    if width is None:
        width = max(56, term_width() - display_width(indent) * 2)
    inner = max(20, width - 4)  # 左右各占 "│ " 与 " │"

    # 顶部边框：╭─ title ───────── right_tag ─╮
    top_inner_w = width - 2
    if title or right_tag:
        left_part = f"─ {paint(title, title_color)} " if title else "─"
        left_w = display_width(left_part)
        right_part = f" {right_tag} ─" if right_tag else ""
        right_w = display_width(right_part)
        fill_w = max(1, top_inner_w - left_w - right_w)
        top = (
            f"{indent}{paint('╭', border_color)}"
            f"{paint('─ ', border_color) if title else paint('─', border_color)}"
            f"{paint(title, title_color) if title else ''}"
            f"{paint(' ', border_color) if title else ''}"
            f"{paint('─' * fill_w, border_color)}"
            f"{(' ' + right_tag + ' ' + paint('─', border_color)) if right_tag else ''}"
            f"{paint('╮', border_color)}"
        )
    else:
        top = f"{indent}{paint('╭' + '─' * top_inner_w + '╮', border_color)}"

    out = [top]
    lb = paint("│ ", border_color)
    rb = paint(" │", border_color)
    for raw in lines:
        if raw == "---":
            out.append(f"{indent}{paint('├' + '─' * top_inner_w + '┤', border_color)}")
            continue
        clipped = truncate(raw, inner)
        padded = pad(clipped, inner)
        out.append(f"{indent}{lb}{padded}{rb}")

    out.append(f"{indent}{paint('╰' + '─' * top_inner_w + '╯', border_color)}")
    return "\n".join(out)


def format_table(
    headers: list[str],
    rows: list[list[str]],
    *,
    aligns: list[str] | None = None,
    indent: str = "  ",
    gap: int = 2,
    header_color: str = Style.BOLD,
    rule_color: str = Style.DIM,
) -> list[str]:
    """按终端显示宽度精确对齐的多列表格（解决中文表头/单元格错位）。"""
    ncols = len(headers)
    col_aligns = aligns or ["left"] * ncols
    widths = [display_width(h) for h in headers]
    for row in rows:
        for idx in range(min(ncols, len(row))):
            widths[idx] = max(widths[idx], display_width(row[idx]))

    spacer = " " * gap
    head_cells = [
        paint(pad(headers[i], widths[i], align=col_aligns[i]), header_color)
        for i in range(ncols)
    ]
    rule_cells = [paint("─" * widths[i], rule_color) for i in range(ncols)]

    lines = [
        indent + spacer.join(head_cells),
        indent + spacer.join(rule_cells),
    ]
    for row in rows:
        cells = []
        for i in range(ncols):
            val = row[i] if i < len(row) else ""
            # 最后一列若左对齐则不补尾空格，避免多余空白
            if i == ncols - 1 and col_aligns[i] == "left":
                cells.append(val)
            else:
                cells.append(pad(val, widths[i], align=col_aligns[i]))
        lines.append(indent + spacer.join(cells))
    return lines


def two_column(
    left: list[str],
    right: list[str],
    *,
    left_width: int,
    gap: int = 4,
    indent: str = "  ",
) -> list[str]:
    """将左右两栏文本按显示宽度精确并排拼接。"""
    n = max(len(left), len(right))
    spacer = " " * gap
    out: list[str] = []
    for i in range(n):
        l_txt = left[i] if i < len(left) else ""
        r_txt = right[i] if i < len(right) else ""
        l_cell = pad(truncate(l_txt, left_width), left_width)
        if r_txt:
            out.append(f"{indent}{l_cell}{spacer}{r_txt}")
        else:
            out.append(f"{indent}{l_txt}")
    return out
