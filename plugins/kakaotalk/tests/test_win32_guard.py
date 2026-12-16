"""Tests for hexagonal architecture boundaries, zero HWND_TOPMOST usage, and Win32ActivityAdapter."""

from __future__ import annotations

import ast
import contextlib
from pathlib import Path

import pytest

from kakaotalk_mcp.adapters.outbound import win32_automation, win32_guard
from kakaotalk_mcp.adapters.outbound.win32_api import (
    EM_SETSEL,
    GWL_EXSTYLE,
    LWA_ALPHA,
    VK_END,
    VK_ESCAPE,
    VK_HOME,
    VK_PRIOR,
    WM_CLEAR,
    WS_EX_LAYERED,
)
from kakaotalk_mcp.adapters.outbound.win32_discovery import Win32ChatWindow
from kakaotalk_mcp.adapters.outbound.win32_guard import (
    Win32ActivityAdapter,
    cloak_window_invisible,
    guard_window_session,
    refresh_cloak_anchor,
)
from kakaotalk_mcp.adapters.outbound.winrt_ocr import encode_bgra_to_png, has_red_badge_pixels
from kakaotalk_mcp.domain.errors import UserInputActiveError

SRC_ROOT = Path(__file__).resolve().parents[1] / "src" / "kakaotalk_mcp"


def test_zero_topmost_anywhere_in_src() -> None:
    for py_file in SRC_ROOT.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        assert "HWND_TOPMOST" not in content, f"Forbidden HWND_TOPMOST found in {py_file}"


def test_hexagonal_dependency_boundaries() -> None:
    forbidden_for_domain = {"ctypes", "winrt", "mcp", "kakaotalk_mcp.adapters", "kakaotalk_mcp.application"}
    forbidden_for_app = {"ctypes", "winrt", "mcp", "kakaotalk_mcp.adapters"}

    for layer, forbidden in (
        ("domain", forbidden_for_domain),
        ("ports", forbidden_for_domain),
        ("application", forbidden_for_app),
    ):
        for py_file in (SRC_ROOT / layer).rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        for bad in forbidden:
                            assert not alias.name.startswith(bad), (
                                f"Hexagonal violation in {py_file}: imports {alias.name}"
                            )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    for bad in forbidden:
                        assert not node.module.startswith(bad), (
                            f"Hexagonal violation in {py_file}: imports from {node.module}"
                        )


def test_activity_adapter_waits_for_idle_then_succeeds() -> None:
    ticks = [0.0]
    idle_samples = [100, 200, 450]
    idx = [0]

    def _idle() -> int:
        val = idle_samples[min(idx[0], len(idle_samples) - 1)]
        idx[0] += 1
        return val

    def _sleep(dt: float) -> None:
        ticks[0] += dt

    act = Win32ActivityAdapter(idle_reader=_idle, sleeper=_sleep, clock=lambda: ticks[0])
    act.wait_for_idle(idle_ms=400, timeout_s=3.0)
    assert idx[0] == 3


def test_activity_adapter_raises_when_user_continuously_active() -> None:
    ticks = [0.0]

    def _sleep(dt: float) -> None:
        ticks[0] += dt

    act = Win32ActivityAdapter(idle_reader=lambda: 50, sleeper=_sleep, clock=lambda: ticks[0])
    with pytest.raises(UserInputActiveError):
        act.wait_for_idle(idle_ms=400, timeout_s=0.3)


def test_guard_window_session_restores_prev_fg_and_closes_auto_opened(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, tuple]] = []

    class _FakeUser32:
        def __init__(self) -> None:
            self.fg = 999

        def GetForegroundWindow(self) -> int:
            return self.fg

        def IsWindow(self, hwnd: int) -> bool:
            return True

        def PostMessageW(self, hwnd: int, msg: int, wp: int, lp: int) -> bool:
            calls.append(("PostMessageW", (hwnd, msg)))
            return True

        def ShowWindow(self, hwnd: int, cmd: int) -> bool:
            calls.append(("ShowWindow", (hwnd, cmd)))
            return True

        def SetWindowPos(self, *args) -> bool:
            calls.append(("SetWindowPos", args))
            return True

    fake_u32 = _FakeUser32()
    monkeypatch.setattr(win32_guard, "user32", fake_u32)
    monkeypatch.setattr(win32_guard, "bring_window_to_front", lambda h: calls.append(("restore_fg", (h,))) or True)

    with guard_window_session(
        main_hwnd=100,
        main_initially_visible=True,
        main_initially_iconic=True,
        restore_focus=True,
        keep_open=False,
    ) as tracker:
        tracker.append(555)
        fake_u32.fg = 555

    assert any(c[0] == "PostMessageW" and c[1][0] == 555 for c in calls)
    assert any(c[0] == "ShowWindow" and c[1][0] == 100 for c in calls)
    assert ("restore_fg", (999,)) in calls


def test_png_encoder_and_red_badge_detector() -> None:
    # 4x4 BGRA image with red pixels (B=20, G=30, R=240, A=255)
    pixel = bytes([20, 30, 240, 255])
    bgra = pixel * 16
    png = encode_bgra_to_png(4, 4, bgra)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert b"IHDR" in png and b"IEND" in png
    assert has_red_badge_pixels(bgra, 4, 4, 0, 0, 4, 4, scale=1) is True

    gray_bgra = bytes([120, 120, 120, 255]) * 16
    assert has_red_badge_pixels(gray_bgra, 4, 4, 0, 0, 4, 4, scale=1) is False


def test_cloak_window_invisible_restores_opacity_and_style_on_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[tuple] = []

    class _FakeUser32:
        def __init__(self) -> None:
            self.fg = 999

        def IsWindow(self, hwnd: int) -> bool:
            return True

        def GetForegroundWindow(self) -> int:
            return self.fg

        def GetWindowLongPtrW(self, hwnd: int, idx: int) -> int:
            assert idx == GWL_EXSTYLE
            return 0x00000100

        def SetWindowLongPtrW(self, hwnd: int, idx: int, val: int) -> int:
            events.append(("SetWindowLongPtrW", hwnd, idx, val))
            return 1

        def SetLayeredWindowAttributes(self, hwnd: int, key: int, alpha: int, flags: int) -> bool:
            events.append(("SetLayeredWindowAttributes", hwnd, alpha, flags))
            return True

        def SetWindowPos(self, hwnd: int, after: int, *args) -> bool:
            events.append(("SetWindowPos", hwnd, after))
            return True

    fake_u32 = _FakeUser32()
    monkeypatch.setattr(win32_guard, "user32", fake_u32)
    monkeypatch.setattr(win32_guard, "bring_window_to_front", lambda h: events.append(("restore_fg", h)) or True)

    with pytest.raises(RuntimeError):
        with cloak_window_invisible(555, anchor_fg=999) as cloaked:
            assert cloaked is True
            fake_u32.fg = 555
            raise RuntimeError("boom")

    assert ("SetWindowLongPtrW", 555, GWL_EXSTYLE, 0x00000100 | WS_EX_LAYERED) in events
    assert ("SetLayeredWindowAttributes", 555, 0, LWA_ALPHA) in events
    # Order invariant: restore_fg and SetWindowPos behind 999 MUST precede uncloaking (alpha=255)
    idx_pos = events.index(("SetWindowPos", 555, 999))
    idx_uncloak = events.index(("SetLayeredWindowAttributes", 555, 255, LWA_ALPHA))
    idx_style_restore = events.index(("SetWindowLongPtrW", 555, GWL_EXSTYLE, 0x00000100))
    assert idx_pos < idx_uncloak < idx_style_restore


def test_nested_cloak_window_invisible_restores_once_on_outer_exit(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[tuple] = []

    class _FakeUser32:
        def __init__(self) -> None:
            self.fg = 999
            self.ex = 0x00000100

        def IsWindow(self, hwnd: int) -> bool:
            return True

        def GetForegroundWindow(self) -> int:
            return self.fg

        def GetWindowLongPtrW(self, hwnd: int, idx: int) -> int:
            return self.ex

        def SetWindowLongPtrW(self, hwnd: int, idx: int, val: int) -> int:
            self.ex = val
            events.append(("SetWindowLongPtrW", val))
            return 1

        def SetLayeredWindowAttributes(self, hwnd: int, key: int, alpha: int, flags: int) -> bool:
            events.append(("SetLayeredWindowAttributes", alpha))
            return True

        def SetWindowPos(self, hwnd: int, after: int, *args) -> bool:
            events.append(("SetWindowPos", after))
            return True

    fake_u32 = _FakeUser32()
    monkeypatch.setattr(win32_guard, "user32", fake_u32)
    monkeypatch.setattr(win32_guard, "bring_window_to_front", lambda h: True)
    win32_guard._CLOAK_STATE.clear()

    with cloak_window_invisible(100, anchor_fg=999):
        with cloak_window_invisible(100, anchor_fg=999):
            # Inner exit must NOT uncloak
            pass
        assert ("SetLayeredWindowAttributes", 255) not in events
        assert fake_u32.ex == (0x00000100 | WS_EX_LAYERED)

    assert ("SetLayeredWindowAttributes", 255) in events
    assert fake_u32.ex == 0x00000100
    assert events.count(("SetLayeredWindowAttributes", 0)) == 1
    assert events.count(("SetLayeredWindowAttributes", 255)) == 1


def test_clear_tab_search_clears_edit_and_sends_escape(monkeypatch: pytest.MonkeyPatch) -> None:
    sent_msgs: list[tuple[int, int, int, int]] = []
    posted_keys: list[tuple[int, int]] = []

    class _FakeU32:
        def __init__(self) -> None:
            self.list_vis = True

        def IsWindowVisible(self, hwnd: int) -> bool:
            return self.list_vis if hwnd == 30 else True

        def SendMessageW(self, hwnd: int, msg: int, wp: int, lp: int) -> int:
            sent_msgs.append((hwnd, msg, wp, lp))
            return 1

    fake_u32 = _FakeU32()
    text_state = ["건운"]
    monkeypatch.setattr(win32_automation, "user32", fake_u32)
    monkeypatch.setattr(win32_automation, "get_control_text", lambda h: text_state[0])

    def _fake_post_key(hwnd: int, vk: int) -> None:
        posted_keys.append((hwnd, vk))
        if vk == VK_ESCAPE:
            text_state[0] = ""
            fake_u32.list_vis = False

    monkeypatch.setattr(win32_automation, "post_key", _fake_post_key)

    adapter = win32_automation.Win32KakaoAutomationAdapter()
    adapter._clear_tab_search(main_hwnd=10, edit_hwnd=20, search_list_hwnd=30)

    assert (20, EM_SETSEL, 0, -1) in sent_msgs
    assert (20, WM_CLEAR, 0, 0) in sent_msgs
    assert (20, VK_ESCAPE) in posted_keys
    assert fake_u32.list_vis is False


def test_read_room_pages_does_not_reset_to_bottom_mid_pagination(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[tuple] = []
    pages_iter = iter(["page0", "page1", "page2", "page3"])

    adapter = win32_automation.Win32KakaoAutomationAdapter()
    chat = Win32ChatWindow(
        hwnd=500,
        title="문딩",
        class_name="EVA_Window_Dblclk",
        visible=True,
        input_hwnd=501,
        list_hwnd=502,
    )
    monkeypatch.setattr(adapter, "_find_chat_controls", lambda h: chat)
    monkeypatch.setattr(
        adapter,
        "_copy_list_history_once",
        lambda ch, lh, *, reset_to_bottom=True: events.append(("copy", reset_to_bottom)) or next(pages_iter),
    )
    monkeypatch.setattr(win32_automation, "post_key", lambda h, vk: events.append(("post_key", h, vk)))
    monkeypatch.setattr(win32_automation, "post_mouse_wheel", lambda h, d: events.append(("wheel", h, d)))
    monkeypatch.setattr(win32_automation, "click_control_center", lambda h: events.append(("click_center", h)))
    monkeypatch.setattr(win32_automation.time, "sleep", lambda _: None)

    pages, reached_top = adapter.read_room_pages(500, load_more_pages=3)

    assert reached_top is False
    assert pages == ["page0", "page1", "page2", "page3"]
    copy_calls = [e for e in events if e[0] == "copy"]
    assert copy_calls == [("copy", False)] * 4
    vk_end_indices = [i for i, e in enumerate(events) if e == ("post_key", 502, VK_END)]
    assert len(vk_end_indices) == 1
    assert vk_end_indices[0] == len(events) - 1
    assert ("post_key", 502, VK_HOME) in events
    assert ("post_key", 502, VK_PRIOR) in events


def test_search_in_room_copies_before_cleanup_and_never_sends_global_escape(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[tuple] = []

    class _FakeU32:
        def GetForegroundWindow(self) -> int:
            return 999

        def IsWindow(self, hwnd: int) -> bool:
            return True

        def SendMessageW(self, hwnd: int, msg: int, wp: int, lp: int) -> int:
            events.append(("SendMessageW", hwnd, msg))
            return 1

    adapter = win32_automation.Win32KakaoAutomationAdapter()
    chat = Win32ChatWindow(
        hwnd=600,
        title="문딩",
        class_name="EVA_Window_Dblclk",
        visible=True,
        input_hwnd=601,
        list_hwnd=602,
    )
    monkeypatch.setattr(win32_automation, "user32", _FakeU32())
    monkeypatch.setattr(win32_automation, "cloak_window_invisible", lambda h, anchor_fg=0: contextlib.nullcontext(True))
    monkeypatch.setattr(adapter._clipboard, "preserve", lambda: contextlib.nullcontext())
    monkeypatch.setattr(adapter._activity, "wait_for_idle", lambda: None)
    monkeypatch.setattr(adapter, "_find_chat_controls", lambda h: chat)
    monkeypatch.setattr(win32_automation, "bring_window_to_front", lambda h: True)
    monkeypatch.setattr(win32_automation, "find_in_room_search_edit", lambda h, ih: None)
    monkeypatch.setattr(win32_automation, "send_hotkey", lambda *keys: events.append(("hotkey", keys)))
    monkeypatch.setattr(win32_automation, "send_single_key", lambda vk: events.append(("single_key", vk)))
    monkeypatch.setattr(win32_automation, "write_clipboard_text", lambda t: events.append(("write_clip", t)))
    monkeypatch.setattr(win32_automation, "focus_child_control", lambda ch, child: events.append(("focus", child)))
    monkeypatch.setattr(win32_automation, "click_control_center", lambda h: events.append(("click_center", h)))
    monkeypatch.setattr(win32_automation, "post_key", lambda h, vk: events.append(("post_key", h, vk)))
    monkeypatch.setattr(win32_automation.time, "sleep", lambda _: None)
    monkeypatch.setattr(
        adapter,
        "_copy_list_history_once",
        lambda ch, lh, *, reset_to_bottom=True: events.append(("copy", reset_to_bottom))
        or "2026년 12월 10일 목요일\n[홍길동] [오후 7:00] 예약 확인",
    )

    out = adapter.search_in_room(600, "예약", match_index=2)

    assert "예약 확인" in out
    assert ("single_key", VK_ESCAPE) not in events
    assert ("copy", False) in events
    assert events.index(("copy", False)) < events.index(("post_key", 602, VK_END))


def test_guard_window_session_does_not_pull_old_app_when_user_switched_apps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, tuple]] = []

    class _FakeUser32:
        def __init__(self) -> None:
            self.fg = 999  # Antigravity at t=0

        def GetForegroundWindow(self) -> int:
            return self.fg

        def IsWindow(self, hwnd: int) -> bool:
            return True

        def PostMessageW(self, hwnd: int, msg: int, wp: int, lp: int) -> bool:
            calls.append(("PostMessageW", (hwnd, msg)))
            return True

        def ShowWindow(self, hwnd: int, cmd: int) -> bool:
            calls.append(("ShowWindow", (hwnd, cmd)))
            return True

        def SetWindowPos(self, *args) -> bool:
            calls.append(("SetWindowPos", args))
            return True

    fake_u32 = _FakeUser32()
    monkeypatch.setattr(win32_guard, "user32", fake_u32)
    monkeypatch.setattr(win32_guard, "bring_window_to_front", lambda h: calls.append(("restore_fg", (h,))) or True)

    with guard_window_session(
        main_hwnd=100,
        main_initially_visible=True,
        main_initially_iconic=False,
        restore_focus=True,
        keep_open=False,
    ) as tracker:
        tracker.append(555)
        fake_u32.fg = 777  # User switched to Chrome mid-operation

    assert not any(c[0] == "restore_fg" for c in calls)


def test_cloak_window_invisible_does_not_restore_stale_anchor_when_user_switched_apps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[tuple] = []

    class _FakeUser32:
        def __init__(self) -> None:
            self.fg = 999

        def IsWindow(self, hwnd: int) -> bool:
            return True

        def GetForegroundWindow(self) -> int:
            return self.fg

        def GetWindowLongPtrW(self, hwnd: int, idx: int) -> int:
            return 0x00000100

        def SetWindowLongPtrW(self, hwnd: int, idx: int, val: int) -> int:
            events.append(("SetWindowLongPtrW", hwnd, val))
            return 1

        def SetLayeredWindowAttributes(self, hwnd: int, key: int, alpha: int, flags: int) -> bool:
            events.append(("SetLayeredWindowAttributes", hwnd, alpha))
            return True

        def SetWindowPos(self, hwnd: int, after: int, *args) -> bool:
            events.append(("SetWindowPos", hwnd, after))
            return True

    fake_u32 = _FakeUser32()
    monkeypatch.setattr(win32_guard, "user32", fake_u32)
    monkeypatch.setattr(win32_guard, "bring_window_to_front", lambda h: events.append(("restore_fg", h)) or True)
    win32_guard._CLOAK_STATE.clear()

    with cloak_window_invisible(555, anchor_fg=999):
        fake_u32.fg = 777  # User switched to Chrome

    assert not any(e[0] == "restore_fg" for e in events)
    idx_pos = events.index(("SetWindowPos", 555, 777))
    idx_uncloak = events.index(("SetLayeredWindowAttributes", 555, 255))
    assert idx_pos < idx_uncloak


def test_cloak_window_invisible_refresh_anchor_restores_latest_app_not_stale_app(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[tuple] = []

    class _FakeUser32:
        def __init__(self) -> None:
            self.fg = 999

        def IsWindow(self, hwnd: int) -> bool:
            return True

        def GetForegroundWindow(self) -> int:
            return self.fg

        def GetWindowLongPtrW(self, hwnd: int, idx: int) -> int:
            return 0x00000100

        def SetWindowLongPtrW(self, hwnd: int, idx: int, val: int) -> int:
            return 1

        def SetLayeredWindowAttributes(self, hwnd: int, key: int, alpha: int, flags: int) -> bool:
            events.append(("SetLayeredWindowAttributes", hwnd, alpha))
            return True

        def SetWindowPos(self, hwnd: int, after: int, *args) -> bool:
            events.append(("SetWindowPos", hwnd, after))
            return True

    fake_u32 = _FakeUser32()
    monkeypatch.setattr(win32_guard, "user32", fake_u32)
    monkeypatch.setattr(win32_guard, "bring_window_to_front", lambda h: events.append(("restore_fg", h)) or True)
    win32_guard._CLOAK_STATE.clear()

    with cloak_window_invisible(555, anchor_fg=999):
        fake_u32.fg = 777  # User switched to Chrome
        assert refresh_cloak_anchor(555) == 777
        fake_u32.fg = 555  # KakaoTalk briefly took focus

    assert ("restore_fg", 777) in events
    assert ("restore_fg", 999) not in events
    assert events.index(("SetWindowPos", 555, 777)) < events.index(("SetLayeredWindowAttributes", 555, 255))
