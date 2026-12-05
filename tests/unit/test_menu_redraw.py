"""主菜单按需重绘与原地清屏测试（防无变化时反复刷屏堆叠滚动历史）。"""

from __future__ import annotations

import inspect
import io

from lrom.tui import menu


def test_clear_screen_uses_inplace_erase_without_scrollback_push(monkeypatch):
    """TTY 清屏应使用 \\033[H\\033[J（原地清屏），而非会向 GNOME Terminal 滚动历史堆叠副本的 \\033[2J。"""

    class _FakeTTY(io.StringIO):
        def isatty(self) -> bool:
            return True

    fake_in = _FakeTTY()
    fake_out = _FakeTTY()
    monkeypatch.delenv("LROM_NO_CLEAR", raising=False)
    monkeypatch.setattr(menu.sys, "stdin", fake_in)
    monkeypatch.setattr(menu.sys, "stdout", fake_out)

    menu._clear_screen()
    out = fake_out.getvalue()
    assert "\033[H\033[J" in out
    assert "\033[2J" not in out


def test_input_with_redraw_skips_redraw_when_state_unchanged(monkeypatch):
    """传入 state_key 且状态未变时，等待输入期间不得反复重绘；状态变化时只重绘一次。"""
    import select
    import termios
    import tty

    class _FakeStdin:
        def isatty(self) -> bool:
            return True

        def fileno(self) -> int:
            return 0

    fake_out = io.StringIO()
    monkeypatch.setattr(menu.sys, "stdin", _FakeStdin())
    monkeypatch.setattr(menu.sys, "stdout", fake_out)
    monkeypatch.setattr(termios, "tcgetattr", lambda fd: [])
    monkeypatch.setattr(termios, "tcsetattr", lambda fd, when, attrs: None)
    monkeypatch.setattr(tty, "setcbreak", lambda fd: None)

    # 模拟 5 轮轮询：前 2 轮无输入且状态不变，第 3 轮设备接入（状态改变），
    # 第 4 轮仍无变化，第 5 轮用户敲下回车。
    states = iter([("idle",), ("idle",), ("idle",), ("connected",), ("connected",), ("connected",)])
    cur_state = ("idle",)

    def _state_key():
        nonlocal cur_state
        try:
            cur_state = next(states)
        except StopIteration:
            pass
        return cur_state

    tick = {"n": 0}
    fake_now = {"t": 100.0}

    def _fake_select(r, w, x, timeout):
        tick["n"] += 1
        fake_now["t"] += 2.0  # 远超 interval，验证不会因超时盲目重绘
        if tick["n"] >= 5:
            return ([0], [], [])
        return ([], [], [])

    monkeypatch.setattr(select, "select", _fake_select)
    monkeypatch.setattr(menu.time, "time", lambda: fake_now["t"])
    monkeypatch.setattr(menu.os, "read", lambda fd, n: b"\n")

    draw_count = {"n": 0}

    def _redraw():
        draw_count["n"] += 1

    res = menu.input_with_redraw(
        "请选择: ", redraw=_redraw, interval=0.5, state_key=_state_key
    )
    assert res == ""
    # 初始绘制 1 次 + 状态变为 connected 时重绘 1 次 = 恰好 2 次（而非 5 次）
    assert draw_count["n"] == 2


def test_run_menu_does_not_double_draw_before_input():
    """run_menu 不应在进入 input_with_redraw 前先冗余调用一次 _draw()。"""
    src = inspect.getsource(menu.run_menu)
    loop_part = src[src.index("while True:") :]
    before_input = loop_part[: loop_part.index("input_with_redraw(")]
    assert "_draw()" not in before_input
    assert "state_key=" in loop_part
