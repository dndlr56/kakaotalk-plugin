"""Zero-intrusion window guard, invisible cloak, and user input activity adapter."""

from __future__ import annotations

import contextlib
import ctypes
import ctypes.wintypes as wt
import threading
import time
from typing import Callable, Iterator

from kakaotalk_mcp.adapters.outbound.win32_api import (
    GWL_EXSTYLE,
    HWND_BOTTOM,
    LWA_ALPHA,
    SW_HIDE,
    SW_MINIMIZE,
    SW_RESTORE,
    SW_SHOW,
    SW_SHOWNOACTIVATE,
    SWP_NOACTIVATE,
    SWP_NOMOVE,
    SWP_NOSIZE,
    SWP_SHOWWINDOW,
    WM_CLOSE,
    WS_EX_LAYERED,
    click_control_center,
    get_user_idle_ms,
    kernel32,
    user32,
)
from kakaotalk_mcp.domain.errors import UserInputActiveError


class Win32ActivityAdapter:
    """ActivityPort implementation waiting briefly for input idle before focus switches."""

    def __init__(
        self,
        idle_reader: Callable[[], int] = get_user_idle_ms,
        sleeper: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._idle_reader = idle_reader
        self._sleeper = sleeper
        self._clock = clock

    def wait_for_idle(self, idle_ms: int = 400, timeout_s: float = 3.0) -> None:
        deadline = self._clock() + timeout_s
        while True:
            elapsed = self._idle_reader()
            if elapsed >= idle_ms:
                return
            if self._clock() >= deadline:
                raise UserInputActiveError(
                    "사용자가 키보드 또는 마우스를 사용 중이어서 화면 전환을 중단했습니다. "
                    "입력을 잠시 멈춘 뒤 다시 시도해 주세요."
                )
            self._sleeper(0.08)


def bring_window_to_front(hwnd: int) -> bool:
    """Restore if iconic and bring hwnd to foreground WITHOUT using topmost."""
    if not user32.IsWindow(hwnd):
        return False
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    else:
        user32.ShowWindow(hwnd, SW_SHOW)

    fg = user32.GetForegroundWindow()
    cur_tid = kernel32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    target_tid = user32.GetWindowThreadProcessId(hwnd, None)

    attached_fg = False
    attached_target = False
    try:
        if fg_tid and fg_tid != cur_tid:
            attached_fg = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
        if target_tid and target_tid != cur_tid:
            attached_target = bool(user32.AttachThreadInput(cur_tid, target_tid, True))
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached_target:
            user32.AttachThreadInput(cur_tid, target_tid, False)
        if attached_fg:
            user32.AttachThreadInput(cur_tid, fg_tid, False)

    if user32.GetForegroundWindow() == hwnd:
        return True

    user32.SetWindowPos(hwnd, ctypes.c_void_p(0), 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
    time.sleep(0.04)
    user32.SetForegroundWindow(hwnd)
    return user32.GetForegroundWindow() == hwnd


def _window_pid(hwnd: int) -> int:
    if not hwnd or not user32.IsWindow(hwnd):
        return 0
    fn = getattr(user32, "GetWindowThreadProcessId", None)
    if fn is None:
        return 0
    pid = wt.DWORD()
    fn(hwnd, ctypes.byref(pid))
    return int(pid.value)


def is_same_process_window(hwnd_a: int, hwnd_b: int) -> bool:
    """Return True if hwnd_a and hwnd_b are the same handle or belong to the same PID."""
    if not hwnd_a or not hwnd_b:
        return False
    if hwnd_a == hwnd_b:
        return True
    pid_a = _window_pid(hwnd_a)
    pid_b = _window_pid(hwnd_b)
    return bool(pid_a and pid_a == pid_b)


def pick_live_non_target_fg(
    target_hwnd: int,
    fallback_fg: int | None = None,
    target_pids: tuple[int, ...] = (),
) -> int:
    """Prefer current foreground window over stale fallback unless it belongs to the target process."""
    def _is_target(cand: int) -> bool:
        if not cand:
            return True
        if target_hwnd and is_same_process_window(cand, target_hwnd):
            return True
        if target_pids and _window_pid(cand) in target_pids:
            return True
        return False

    live_fg = int(user32.GetForegroundWindow() or 0)
    if live_fg and user32.IsWindow(live_fg) and not _is_target(live_fg):
        return live_fg
    if fallback_fg and user32.IsWindow(fallback_fg) and not _is_target(fallback_fg):
        return int(fallback_fg)
    return 0


_CLOAK_LOCK = threading.Lock()
_CLOAK_STATE: dict[int, list[int]] = {}


def refresh_cloak_anchor(hwnd: int) -> int:
    """Refresh stored cloak anchor to the user's current non-target foreground window."""
    if not hwnd:
        return 0
    live_fg = int(user32.GetForegroundWindow() or 0)
    live_ok = bool(live_fg and user32.IsWindow(live_fg) and not is_same_process_window(live_fg, hwnd))
    with _CLOAK_LOCK:
        entry = _CLOAK_STATE.get(hwnd)
        if live_ok:
            if entry is not None:
                entry[2] = live_fg
            return live_fg
        if entry is not None:
            return entry[2]
    return 0


@contextlib.contextmanager
def cloak_window_invisible(hwnd: int, anchor_fg: int | None = None) -> Iterator[bool]:
    """Re-entrantly make hwnd transparent (alpha=0) and place behind current/anchor fg before uncloaking."""
    if not hwnd or not user32.IsWindow(hwnd):
        yield False
        return

    with _CLOAK_LOCK:
        active = _CLOAK_STATE.get(hwnd)
        if active is not None:
            active[0] += 1
            live_anchor = pick_live_non_target_fg(hwnd, fallback_fg=anchor_fg or active[2])
            if live_anchor:
                active[2] = live_anchor
            nested = True
        else:
            orig_ex = int(user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE))
            init_anchor = pick_live_non_target_fg(hwnd, fallback_fg=anchor_fg)
            _CLOAK_STATE[hwnd] = [1, orig_ex, init_anchor]
            nested = False

    if nested:
        try:
            yield True
        finally:
            with _CLOAK_LOCK:
                cur = _CLOAK_STATE.get(hwnd)
                if cur is not None and cur[0] > 1:
                    cur[0] -= 1
        return

    cloaked = False
    try:
        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, orig_ex | WS_EX_LAYERED)
        cloaked = bool(user32.SetLayeredWindowAttributes(hwnd, 0, 0, LWA_ALPHA))
        yield cloaked
    finally:
        with _CLOAK_LOCK:
            state_entry = _CLOAK_STATE.pop(hwnd, None)
        effective_anchor = state_entry[2] if state_entry is not None else 0
        live_fg = int(user32.GetForegroundWindow() or 0)
        stole_focus = bool(live_fg and is_same_process_window(live_fg, hwnd))

        # Critical ordering: only pull effective_anchor forward if KakaoTalk actually holds focus;
        # otherwise keep user's current foreground window untouched and tuck hwnd behind it before uncloaking.
        if stole_focus:
            if (
                effective_anchor
                and user32.IsWindow(effective_anchor)
                and not is_same_process_window(effective_anchor, hwnd)
            ):
                bring_window_to_front(effective_anchor)
                user32.SetWindowPos(
                    hwnd,
                    effective_anchor,
                    0,
                    0,
                    0,
                    0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
                )
            else:
                user32.SetWindowPos(
                    hwnd,
                    HWND_BOTTOM,
                    0,
                    0,
                    0,
                    0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
                )
        else:
            z_after = (
                live_fg
                if (live_fg and user32.IsWindow(live_fg) and live_fg != hwnd)
                else HWND_BOTTOM
            )
            user32.SetWindowPos(
                hwnd,
                z_after,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
            )
        user32.SetLayeredWindowAttributes(hwnd, 0, 255, LWA_ALPHA)
        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, orig_ex)


def ensure_visible_behind(hwnd: int, anchor_fg: int | None = None) -> bool:
    """Ensure hwnd (even if iconic or hidden) is renderable behind current non-target fg without popup."""
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    fg = pick_live_non_target_fg(hwnd, fallback_fg=anchor_fg)

    if user32.IsIconic(hwnd) or not user32.IsWindowVisible(hwnd):
        with cloak_window_invisible(hwnd, anchor_fg=fg):
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, SW_RESTORE)
            else:
                user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
            time.sleep(0.06)
    else:
        z_after = fg if (fg and fg != hwnd and user32.IsWindow(fg)) else HWND_BOTTOM
        user32.SetWindowPos(
            hwnd,
            z_after,
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )
    return bool(user32.IsWindowVisible(hwnd))


def focus_child_control(top_hwnd: int, child_hwnd: int) -> None:
    """Attach thread input and set focus to child_hwnd inside top_hwnd."""
    cur_tid = kernel32.GetCurrentThreadId()
    target_tid = user32.GetWindowThreadProcessId(top_hwnd, None)
    attached = False
    try:
        if target_tid and target_tid != cur_tid:
            attached = bool(user32.AttachThreadInput(cur_tid, target_tid, True))
        click_control_center(child_hwnd)
        user32.SetFocus(child_hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(cur_tid, target_tid, False)


@contextlib.contextmanager
def guard_window_session(
    *,
    main_hwnd: int | None,
    main_initially_visible: bool,
    main_initially_iconic: bool,
    restore_focus: bool = True,
    keep_open: bool = False,
    target_pids: tuple[int, ...] = (),
) -> Iterator[list[int]]:
    """Preserve user focus without overriding user-initiated app switches, and clean up auto-opened rooms."""
    prev_fg = int(user32.GetForegroundWindow() or 0)
    auto_opened_hwnds: list[int] = []
    try:
        yield auto_opened_hwnds
    finally:
        if not keep_open:
            for room_hwnd in reversed(auto_opened_hwnds):
                if room_hwnd and user32.IsWindow(room_hwnd):
                    user32.PostMessageW(room_hwnd, WM_CLOSE, 0, 0)
                    time.sleep(0.05)

        if main_hwnd and user32.IsWindow(main_hwnd):
            if not main_initially_visible:
                user32.ShowWindow(main_hwnd, SW_HIDE)
            elif main_initially_iconic:
                user32.ShowWindow(main_hwnd, SW_MINIMIZE)
            else:
                user32.SetWindowPos(
                    main_hwnd,
                    HWND_BOTTOM,
                    0,
                    0,
                    0,
                    0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
                )

        live_fg = int(user32.GetForegroundWindow() or 0)
        live_is_kakao = bool(
            live_fg
            and (
                live_fg in auto_opened_hwnds
                or (main_hwnd is not None and is_same_process_window(live_fg, main_hwnd))
                or (bool(target_pids) and _window_pid(live_fg) in target_pids)
            )
        )
        prev_is_kakao = bool(
            prev_fg
            and (
                (main_hwnd is not None and is_same_process_window(prev_fg, main_hwnd))
                or (bool(target_pids) and _window_pid(prev_fg) in target_pids)
            )
        )
        if (
            restore_focus
            and live_is_kakao
            and prev_fg
            and not prev_is_kakao
            and user32.IsWindow(prev_fg)
            and live_fg != prev_fg
        ):
            bring_window_to_front(prev_fg)
