"""Win32 KakaoAutomationPort implementation with 2-track non-intrusive execution."""

from __future__ import annotations

import contextlib
import ctypes
import ctypes.wintypes as wt
import time
from typing import ContextManager, Literal

from kakaotalk_mcp.adapters.outbound.win32_api import (
    EM_SETSEL,
    VK_A,
    VK_BACK,
    VK_C,
    VK_CONTROL,
    VK_END,
    VK_ESCAPE,
    VK_F,
    VK_HOME,
    VK_PRIOR,
    VK_RETURN,
    VK_SPACE,
    VK_V,
    WM_CLOSE,
    WM_CLEAR,
    WM_COPY,
    WM_KEYDOWN,
    WM_KEYUP,
    WM_PASTE,
    click_client_point,
    click_control_center,
    get_control_text,
    get_control_text_length,
    get_window_text,
    kernel32,
    post_key,
    post_mouse_wheel,
    send_hotkey,
    send_single_key,
    user32,
)
from kakaotalk_mcp.adapters.outbound.win32_clipboard import (
    Win32ClipboardAdapter,
    read_clipboard_text,
    write_clipboard_text,
)
from kakaotalk_mcp.adapters.outbound.win32_discovery import (
    Win32ChatWindow,
    discover_kakaotalk_state,
    ensure_environment_ready,
    enum_children,
    find_in_room_search_edit,
    find_main_views,
)
from kakaotalk_mcp.adapters.outbound.win32_guard import (
    Win32ActivityAdapter,
    bring_window_to_front,
    cloak_window_invisible,
    ensure_visible_behind,
    focus_child_control,
    guard_window_session,
    is_same_process_window,
    pick_live_non_target_fg,
    refresh_cloak_anchor,
)
from kakaotalk_mcp.adapters.outbound.rapid_ocr import RapidOcrAdapter
from kakaotalk_mcp.domain.errors import (
    AmbiguousRoomError,
    AttachmentError,
    KakaoTalkError,
    RoomNotFoundError,
    SendVerificationError,
)
from kakaotalk_mcp.domain.list_matcher import deduplicate_rows, find_best_row_match
from kakaotalk_mcp.domain.models import (
    KakaoEnvironmentSnapshot,
    MainListRow,
    ProbeCheck,
    ProbeReport,
)
from kakaotalk_mcp.ports.interfaces import (
    ActivityPort,
    CapturedImageData,
    ClipboardPort,
    OcrPort,
    ResolvedRoomHandle,
    SearchScope,
)


def _match_open_windows(windows: list[Win32ChatWindow], chat_name: str) -> list[Win32ChatWindow]:
    q = chat_name.strip().lower()
    exact = [w for w in windows if w.title.strip().lower() == q]
    if exact:
        return exact
    return [w for w in windows if q in w.title.lower()]


def _title_matches(title: str, query: str) -> bool:
    t = title.strip().lower()
    q = query.strip().lower()
    return t == q or q in t


class Win32KakaoAutomationAdapter:
    """Concrete KakaoAutomationPort using Track 1 (behind/no-focus) and Track 2 fallback."""

    def __init__(
        self,
        ocr: OcrPort | None = None,
        clipboard: ClipboardPort | None = None,
        activity: ActivityPort | None = None,
    ) -> None:
        self._ocr: OcrPort = ocr or RapidOcrAdapter()
        self._clipboard: ClipboardPort = clipboard or Win32ClipboardAdapter()
        self._activity: ActivityPort = activity or Win32ActivityAdapter()

    def get_environment(self) -> KakaoEnvironmentSnapshot:
        return discover_kakaotalk_state().to_snapshot()

    def guard_session(
        self,
        *,
        restore_focus: bool = True,
        keep_open: bool = False,
    ) -> ContextManager[list[int]]:
        state = discover_kakaotalk_state()
        main_win = state.main_window
        return guard_window_session(
            main_hwnd=main_win.hwnd if main_win else None,
            main_initially_visible=main_win.visible if main_win else False,
            main_initially_iconic=main_win.iconic if main_win else False,
            restore_focus=restore_focus,
            keep_open=keep_open,
            target_pids=state.pids,
        )

    def run_concurrency_probe(self) -> ProbeReport:
        """Phase 0 non-destructive probe measuring focus-free Track 1 capabilities."""
        state = discover_kakaotalk_state()
        checks: list[ProbeCheck] = []
        fg_before = int(user32.GetForegroundWindow() or 0)

        if not state.pids or state.is_locked or state.main_window is None:
            checks.append(
                ProbeCheck(
                    name="environment",
                    supported_without_focus=False,
                    detail=f"desktop={state.desktop}, pids={state.pids}, locked={state.is_locked}, main={state.main_window is not None}",
                )
            )
            return ProbeReport(
                desktop=state.desktop,
                running=bool(state.pids),
                is_locked=state.is_locked,
                main_hwnd=state.main_window.hwnd if state.main_window else None,
                open_chats_count=len(state.chat_windows),
                checks=tuple(checks),
            )

        main_hwnd = state.main_window.hwnd
        with self.guard_session(restore_focus=True, keep_open=True):
            # 1. PrintWindow OCR behind foreground window
            ensure_visible_behind(main_hwnd)
            time.sleep(0.08)
            views = find_main_views(main_hwnd)
            list_ctrl = None
            for tab_key in ("chats", "friends"):
                info = views.get(tab_key)
                if isinstance(info, dict) and info.get("list_ctrl"):
                    list_ctrl = int(info["list_ctrl"])
                    break
            if list_ctrl:
                rows = self._ocr.scan_chat_list_rows(list_ctrl)
                fg_same = int(user32.GetForegroundWindow() or 0) == fg_before
                checks.append(
                    ProbeCheck(
                        name="print_window_behind_ocr",
                        supported_without_focus=bool(rows) and fg_same,
                        detail=f"rows={len(rows)}, fg_preserved={fg_same}",
                    )
                )
            else:
                checks.append(
                    ProbeCheck(
                        name="print_window_behind_ocr",
                        supported_without_focus=False,
                        detail="no visible main list_ctrl found",
                    )
                )

            # 2. Background WM_MOUSEWHEEL on main list
            if list_ctrl:
                post_mouse_wheel(list_ctrl, -120)
                time.sleep(0.08)
                post_mouse_wheel(list_ctrl, 120)
                time.sleep(0.08)
                fg_same = int(user32.GetForegroundWindow() or 0) == fg_before
                checks.append(
                    ProbeCheck(
                        name="background_mousewheel_main",
                        supported_without_focus=fg_same,
                        detail=f"WM_MOUSEWHEEL posted without focus change (fg_preserved={fg_same})",
                    )
                )

        # 3. Open chat history background KeyState copy & layered cloak capability
        if state.chat_windows and state.chat_windows[0].list_hwnd:
            chat = state.chat_windows[0]
            assert chat.list_hwnd is not None
            with self._clipboard.preserve():
                bg_text = self._try_background_copy(chat.hwnd, chat.list_hwnd)
                fg_same = int(user32.GetForegroundWindow() or 0) == fg_before
                checks.append(
                    ProbeCheck(
                        name="chat_background_keystate_copy",
                        supported_without_focus=bool(bg_text) and fg_same,
                        detail=f"chat='{chat.title}', text_len={len(bg_text or '')}, fg_preserved={fg_same}",
                    )
                )
            with cloak_window_invisible(chat.hwnd, anchor_fg=fg_before) as cloaked:
                checks.append(
                    ProbeCheck(
                        name="cloak_layered_supported",
                        supported_without_focus=cloaked,
                        detail=f"WS_EX_LAYERED alpha=0 cloak supported={cloaked}",
                    )
                )
        else:
            checks.append(
                ProbeCheck(
                    name="chat_background_keystate_copy",
                    supported_without_focus=False,
                    detail="skipped: no open chat window available for non-destructive probe",
                )
            )

        return ProbeReport(
            desktop=state.desktop,
            running=True,
            is_locked=state.is_locked,
            main_hwnd=main_hwnd,
            open_chats_count=len(state.chat_windows),
            checks=tuple(checks),
        )

    def _detect_active_main_tab(self, views: dict) -> Literal["chats", "friends"] | None:
        for tab_label in ("chats", "friends"):
            info = views.get(tab_label)
            if isinstance(info, dict) and info.get("view") and user32.IsWindowVisible(int(info["view"])):
                return tab_label  # type: ignore[return-value]
        return None

    def _clear_tab_search(
        self,
        main_hwnd: int,
        edit_hwnd: int | None,
        search_list_hwnd: int | None,
    ) -> None:
        """Clear any search query in edit_hwnd and dismiss SearchListCtrl back to the normal list."""
        if not edit_hwnd:
            return
        has_text = bool(get_control_text(edit_hwnd).strip())
        list_vis = bool(search_list_hwnd and user32.IsWindowVisible(search_list_hwnd))
        if not has_text and not list_vis:
            return

        user32.SendMessageW(edit_hwnd, EM_SETSEL, 0, -1)
        user32.SendMessageW(edit_hwnd, WM_CLEAR, 0, 0)
        post_key(edit_hwnd, VK_BACK)
        post_key(edit_hwnd, VK_ESCAPE)
        time.sleep(0.06)

        still_dirty = bool(get_control_text(edit_hwnd).strip()) or bool(
            search_list_hwnd and user32.IsWindowVisible(search_list_hwnd)
        )
        if still_dirty:
            bring_window_to_front(main_hwnd)
            focus_child_control(main_hwnd, edit_hwnd)
            user32.SendMessageW(edit_hwnd, EM_SETSEL, 0, -1)
            user32.SendMessageW(edit_hwnd, WM_CLEAR, 0, 0)
            send_single_key(VK_ESCAPE)
            time.sleep(0.06)

    def _switch_main_tab(self, main_hwnd: int, views: dict, tab_label: str) -> bool:
        tab_info = views.get(tab_label)
        if not isinstance(tab_info, dict):
            return False
        target_view = tab_info.get("view")
        if not target_view:
            return False
        if user32.IsWindowVisible(target_view):
            return True

        online_hwnd = views.get("online")
        if not isinstance(online_hwnd, int) or not online_hwnd:
            return False

        orect = wt.RECT()
        if not user32.GetWindowRect(online_hwnd, ctypes.byref(orect)):
            return False

        other_label = "chats" if tab_label == "friends" else "friends"
        other_info = views.get(other_label)
        other_view = other_info.get("view") if isinstance(other_info, dict) else None
        sidebar_w = 64
        if other_view:
            vrect = wt.RECT()
            if user32.GetWindowRect(other_view, ctypes.byref(vrect)) and vrect.left > orect.left + 20:
                sidebar_w = vrect.left - orect.left

        cx = max(16, sidebar_w // 2)
        # Candidate y-positions strictly within Friends (25..70) or Chats (85..130) icon bands; never hit 3rd tab (>=145).
        if tab_label == "friends":
            y_candidates = [max(28, min(68, int(sidebar_w * 0.60))), 48, 36]
        else:
            y_candidates = [max(88, min(128, int(sidebar_w * 1.32))), 105, 92, 120]
        for cy in y_candidates:
            click_client_point(online_hwnd, cx, cy)
            time.sleep(0.14)
            if user32.IsWindowVisible(target_view):
                return True
        return bool(user32.IsWindowVisible(target_view))

    def scan_main_list(
        self,
        tab: Literal["chats", "friends"] = "chats",
        scroll_pages: int = 1,
    ) -> list[MainListRow]:
        state = discover_kakaotalk_state()
        ensure_environment_ready(state)
        if state.main_window is None:
            raise KakaoTalkError("카카오톡 메인 창을 찾을 수 없습니다.")
        main_hwnd = state.main_window.hwnd
        prev_fg = int(user32.GetForegroundWindow() or 0)

        # Cloak main_hwnd so restoring from minimized or clicking tabs never flashes on top
        with cloak_window_invisible(main_hwnd, anchor_fg=prev_fg):
            ensure_visible_behind(main_hwnd, anchor_fg=prev_fg)
            time.sleep(0.06)
            views = find_main_views(main_hwnd)
            initial_tab = self._detect_active_main_tab(views)
            try:
                self._switch_main_tab(main_hwnd, views, tab)
                time.sleep(0.1)

                target_hwnd: int | None = None
                for c in enum_children(main_hwnd):
                    if c.visible and "listctrl" in c.text.lower():
                        target_hwnd = c.hwnd
                        break
                if target_hwnd is None:
                    raise KakaoTalkError("현재 화면에 표시된 채팅/친구 목록 컨트롤을 찾지 못했습니다.")

                pages: list[list[MainListRow]] = []
                clamped_pages = max(1, min(8, scroll_pages))
                for page_idx in range(clamped_pages):
                    rows = self._ocr.scan_chat_list_rows(target_hwnd, scale=2)
                    pages.append(rows)
                    if page_idx + 1 < clamped_pages:
                        for _ in range(4):
                            post_mouse_wheel(target_hwnd, -240)
                            time.sleep(0.03)
                        time.sleep(0.15)

                if clamped_pages > 1:
                    for _ in range(clamped_pages * 4):
                        post_mouse_wheel(target_hwnd, 240)
                        time.sleep(0.02)
            finally:
                if initial_tab is not None:
                    self._switch_main_tab(main_hwnd, find_main_views(main_hwnd), initial_tab)

        return deduplicate_rows(pages)

    def _search_and_open_in_tab(
        self,
        main_hwnd: int,
        tab_label: str,
        chat_name: str,
    ) -> tuple[Win32ChatWindow | None, list[str]]:
        views = find_main_views(main_hwnd)
        tab_info = views.get(tab_label)
        if not isinstance(tab_info, dict):
            return None, []
        target_view = tab_info.get("view")
        edit_hwnd = tab_info.get("edit")
        search_list_hwnd = tab_info.get("search_list")
        if not target_view or not edit_hwnd:
            return None, []

        ocr_candidates: list[str] = []
        prev_fg = int(user32.GetForegroundWindow() or 0)
        with self._clipboard.preserve(), cloak_window_invisible(main_hwnd, anchor_fg=prev_fg):
            ensure_visible_behind(main_hwnd, anchor_fg=prev_fg)
            time.sleep(0.05)
            if not self._switch_main_tab(main_hwnd, views, tab_label):
                return None, []

            # Fast path on Chats tab: OCR directly visible ChatRoomListCtrl without touching search box
            if tab_label == "chats":
                list_ctrl = tab_info.get("list_ctrl")
                if list_ctrl:
                    rows = self._ocr.scan_chat_list_rows(list_ctrl, scale=2)
                    direct = find_best_row_match(rows, chat_name, min_score=80)
                    if direct is not None:
                        known_now = {w.hwnd for w in discover_kakaotalk_state().chat_windows}
                        crect = wt.RECT()
                        cx = direct.click_x
                        if user32.GetWindowRect(list_ctrl, ctypes.byref(crect)):
                            cw = max(60, crect.right - crect.left)
                            cx = max(70, min(cw - 40, direct.click_x))
                        refresh_cloak_anchor(main_hwnd)
                        click_client_point(list_ctrl, cx, direct.click_y, double=True)
                        opened = self._poll_new_chat(known_now, chat_name, timeout_s=1.0)
                        if opened is not None:
                            if _title_matches(opened.title, chat_name):
                                return opened, []
                            user32.PostMessageW(opened.hwnd, WM_CLOSE, 0, 0)

            try:
                # Reveal search Edit if hidden (cloaked Ctrl+F; NEVER Ctrl+A on main window)
                if not user32.IsWindowVisible(edit_hwnd):
                    refresh_cloak_anchor(main_hwnd)
                    bring_window_to_front(main_hwnd)
                    time.sleep(0.04)
                    send_hotkey(VK_CONTROL, VK_F)
                    time.sleep(0.14)

                if not user32.IsWindowVisible(edit_hwnd):
                    return None, []

                write_clipboard_text(chat_name)
                click_control_center(edit_hwnd)
                user32.SendMessageW(edit_hwnd, EM_SETSEL, 0, -1)
                user32.SendMessageW(edit_hwnd, WM_PASTE, 0, 0)
                time.sleep(0.09)

                if not get_control_text(edit_hwnd).strip():
                    refresh_cloak_anchor(main_hwnd)
                    bring_window_to_front(main_hwnd)
                    focus_child_control(main_hwnd, edit_hwnd)
                    user32.SendMessageW(edit_hwnd, EM_SETSEL, 0, -1)
                    send_hotkey(VK_CONTROL, VK_V)
                    time.sleep(0.1)

                if search_list_hwnd:
                    deadline = time.monotonic() + 0.6
                    while time.monotonic() < deadline and not user32.IsWindowVisible(search_list_hwnd):
                        time.sleep(0.04)
                time.sleep(0.15)

                if search_list_hwnd and user32.IsWindowVisible(search_list_hwnd):
                    rows = self._ocr.scan_chat_list_rows(search_list_hwnd, scale=3)
                    ocr_candidates = [r.title for r in rows[:10]]
                    best = find_best_row_match(rows, chat_name, min_score=40)
                    if best is not None:
                        known_now = {w.hwnd for w in discover_kakaotalk_state().chat_windows}
                        srect = wt.RECT()
                        cx = best.click_x
                        if user32.GetWindowRect(search_list_hwnd, ctypes.byref(srect)):
                            sw = max(60, srect.right - srect.left)
                            cx = max(70, min(sw - 40, best.click_x))
                        refresh_cloak_anchor(main_hwnd)
                        click_client_point(search_list_hwnd, cx, best.click_y, double=True)
                        opened = self._poll_new_chat(known_now, chat_name, timeout_s=1.0)
                        if opened is not None:
                            if _title_matches(opened.title, chat_name):
                                return opened, ocr_candidates
                            user32.PostMessageW(opened.hwnd, WM_CLOSE, 0, 0)
            finally:
                self._clear_tab_search(main_hwnd, edit_hwnd, search_list_hwnd)
        return None, ocr_candidates

    def _poll_new_chat(
        self,
        known_hwnds: set[int],
        chat_name: str,
        timeout_s: float = 1.0,
    ) -> Win32ChatWindow | None:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            time.sleep(0.03)
            cur = discover_kakaotalk_state().chat_windows
            new_chats = [w for w in cur if w.hwnd not in known_hwnds]
            if new_chats:
                matched = _match_open_windows(new_chats, chat_name)
                return matched[0] if matched else new_chats[0]
        return None

    def resolve_room(
        self,
        chat_name: str,
        *,
        auto_open: bool = True,
        search_in: SearchScope = "auto",
        bring_to_front: bool = False,
        auto_opened_tracker: list[int] | None = None,
    ) -> ResolvedRoomHandle:
        state = discover_kakaotalk_state()
        ensure_environment_ready(state)

        matches = _match_open_windows(state.chat_windows, chat_name)
        if len(matches) == 1:
            win = matches[0]
            if bring_to_front:
                bring_window_to_front(win.hwnd)
            return ResolvedRoomHandle(
                hwnd=win.hwnd,
                title=win.title,
                has_input=win.input_hwnd is not None,
                has_history=win.list_hwnd is not None,
                auto_opened=False,
                opened_via="already_open",
            )
        if len(matches) > 1:
            titles = ", ".join(f"'{w.title}'" for w in matches)
            raise AmbiguousRoomError(
                f"'{chat_name}'와 일치하는 열린 채팅방이 여러 개 있습니다: {titles}. 정확한 이름을 지정해 주세요."
            )

        if not auto_open:
            open_titles = [w.title for w in state.chat_windows]
            titles_str = ", ".join(f"'{t}'" for t in open_titles) if open_titles else "(열린 채팅방 없음)"
            raise RoomNotFoundError(
                f"'{chat_name}' 채팅방이 열려 있지 않습니다. 현재 열린 채팅방: {titles_str}."
            )

        if state.main_window is None:
            raise RoomNotFoundError("카카오톡 메인 창을 찾을 수 없어 닫힌 채팅방을 검색할 수 없습니다.")

        main_hwnd = state.main_window.hwnd
        prev_fg = int(user32.GetForegroundWindow() or 0)
        latest_anchor = pick_live_non_target_fg(main_hwnd, fallback_fg=prev_fg, target_pids=state.pids)
        tab_plan = ["friends"] if search_in == "friends" else (["chats"] if search_in == "chats" else ["chats", "friends"])
        all_candidates: list[str] = []
        found_win: Win32ChatWindow | None = None
        found_tab = ""

        with cloak_window_invisible(main_hwnd, anchor_fg=latest_anchor):
            ensure_visible_behind(main_hwnd, anchor_fg=latest_anchor)
            initial_tab = self._detect_active_main_tab(find_main_views(main_hwnd))
            try:
                for tab in tab_plan:
                    latest_anchor = pick_live_non_target_fg(main_hwnd, fallback_fg=latest_anchor, target_pids=state.pids)
                    win, cands = self._search_and_open_in_tab(main_hwnd, tab, chat_name)
                    latest_anchor = pick_live_non_target_fg(main_hwnd, fallback_fg=latest_anchor, target_pids=state.pids)
                    for c in cands:
                        if c not in all_candidates:
                            all_candidates.append(c)
                    if win is not None:
                        found_win = win
                        found_tab = tab
                        break
            finally:
                if initial_tab is not None:
                    self._switch_main_tab(main_hwnd, find_main_views(main_hwnd), initial_tab)

        if found_win is not None:
            if auto_opened_tracker is not None:
                auto_opened_tracker.append(found_win.hwnd)
            if bring_to_front:
                bring_window_to_front(found_win.hwnd)
            else:
                live_fg = int(user32.GetForegroundWindow() or 0)
                restore_target = pick_live_non_target_fg(
                    found_win.hwnd,
                    fallback_fg=latest_anchor,
                    target_pids=state.pids,
                )
                if (
                    live_fg
                    and is_same_process_window(live_fg, found_win.hwnd)
                    and restore_target
                    and live_fg != restore_target
                ):
                    bring_window_to_front(restore_target)
                ensure_visible_behind(found_win.hwnd, anchor_fg=restore_target)
            return ResolvedRoomHandle(
                hwnd=found_win.hwnd,
                title=found_win.title,
                has_input=found_win.input_hwnd is not None,
                has_history=found_win.list_hwnd is not None,
                auto_opened=True,
                opened_via=found_tab,
            )

        hint = f" OCR 검색 후보: {', '.join(all_candidates[:10])}." if all_candidates else ""
        raise RoomNotFoundError(
            f"'{chat_name}'에 일치하는 채팅방을 찾지 못했습니다.{hint} 정확한 채팅방/친구 이름을 입력해 주세요."
        )

    def focus_window(self, hwnd: int) -> bool:
        return bring_window_to_front(hwnd)

    def _find_chat_controls(self, hwnd: int) -> Win32ChatWindow:
        state = discover_kakaotalk_state()
        for w in state.chat_windows:
            if w.hwnd == hwnd:
                return w
        raise RoomNotFoundError(f"대상 채팅창(hwnd={hwnd})이 더 이상 열려 있지 않습니다.")

    def _try_background_copy(
        self,
        chat_hwnd: int,
        list_hwnd: int,
        *,
        reset_to_bottom: bool = True,
    ) -> str | None:
        """Track 1 true zero-focus copy via AttachThreadInput + SetKeyboardState(Ctrl) + PostMessage."""
        cur_tid = kernel32.GetCurrentThreadId()
        target_tid = user32.GetWindowThreadProcessId(chat_hwnd, None)
        attached = False
        orig_kb = (ctypes.c_ubyte * 256)()
        kb_saved = False
        try:
            if target_tid and target_tid != cur_tid:
                attached = bool(user32.AttachThreadInput(cur_tid, target_tid, True))
            kb_saved = bool(user32.GetKeyboardState(orig_kb))
            mod_kb = (ctypes.c_ubyte * 256)(*orig_kb)
            mod_kb[VK_CONTROL] = 0x80
            user32.SetKeyboardState(mod_kb)

            seq_before = user32.GetClipboardSequenceNumber()
            user32.PostMessageW(list_hwnd, WM_KEYDOWN, VK_A, 0)
            user32.PostMessageW(list_hwnd, WM_KEYUP, VK_A, 0)
            time.sleep(0.05)
            user32.PostMessageW(list_hwnd, WM_KEYDOWN, VK_C, 0)
            user32.PostMessageW(list_hwnd, WM_KEYUP, VK_C, 0)
            time.sleep(0.09)
            user32.SendMessageW(list_hwnd, WM_COPY, 0, 0)

            copied: str | None = None
            deadline = time.monotonic() + 0.35
            while time.monotonic() < deadline:
                if user32.GetClipboardSequenceNumber() != seq_before:
                    copied = read_clipboard_text()
                    if copied is not None:
                        break
                time.sleep(0.03)

            click_control_center(list_hwnd)
            if reset_to_bottom:
                post_key(list_hwnd, VK_END)
            return copied
        finally:
            if kb_saved:
                user32.SetKeyboardState(orig_kb)
            if attached:
                user32.AttachThreadInput(cur_tid, target_tid, False)

    def _copy_list_history_once(
        self,
        chat_hwnd: int,
        list_hwnd: int,
        *,
        reset_to_bottom: bool = True,
    ) -> str:
        """Copy text from EVA_VH_ListControl: Track 1 zero-focus first, cloaked Track 2 fallback."""
        prev_fg = int(user32.GetForegroundWindow() or 0)
        ensure_visible_behind(chat_hwnd, anchor_fg=prev_fg)

        with self._clipboard.preserve():
            bg_copied = self._try_background_copy(chat_hwnd, list_hwnd, reset_to_bottom=reset_to_bottom)
            if bg_copied is not None:
                return bg_copied

            # Track 2 fallback: invisible WS_EX_LAYERED alpha=0 cloak -> brief copy -> restore behind prev_fg
            self._activity.wait_for_idle()
            with cloak_window_invisible(chat_hwnd, anchor_fg=prev_fg):
                if not bring_window_to_front(chat_hwnd):
                    raise KakaoTalkError(
                        f"채팅창(hwnd={chat_hwnd})의 대화 내역을 복사하지 못했습니다."
                    )
                time.sleep(0.04)
                focus_child_control(chat_hwnd, list_hwnd)
                time.sleep(0.03)

                seq_before = user32.GetClipboardSequenceNumber()
                send_hotkey(VK_CONTROL, VK_A)
                time.sleep(0.07)
                send_hotkey(VK_CONTROL, VK_C)

                copied: str | None = None
                deadline = time.monotonic() + 1.5
                while time.monotonic() < deadline:
                    if user32.GetClipboardSequenceNumber() != seq_before:
                        copied = read_clipboard_text()
                        if copied is not None:
                            break
                    time.sleep(0.04)

                click_control_center(list_hwnd)
                if reset_to_bottom:
                    post_key(list_hwnd, VK_END)
                if copied is None:
                    raise KakaoTalkError("채팅창 대화 내용을 복사하지 못했습니다. 대화가 비어 있거나 최소화 상태일 수 있습니다.")
                return copied

    def read_room_pages(
        self,
        hwnd: int,
        load_more_pages: int = 0,
    ) -> tuple[list[str], bool]:
        chat = self._find_chat_controls(hwnd)
        if chat.list_hwnd is None:
            raise KakaoTalkError(f"'{chat.title}' 채팅창에서 대화 내역 컨트롤을 찾지 못했습니다.")

        pages_to_load = max(0, min(15, load_more_pages))
        if pages_to_load == 0:
            first_page = self._copy_list_history_once(
                chat.hwnd, chat.list_hwnd, reset_to_bottom=True
            )
            return [first_page], False

        pages: list[str] = []
        reached_top = False
        stale_repeats = 0
        try:
            first_page = self._copy_list_history_once(
                chat.hwnd, chat.list_hwnd, reset_to_bottom=False
            )
            pages.append(first_page)

            for _ in range(pages_to_load):
                post_key(chat.list_hwnd, VK_HOME)
                time.sleep(0.04)
                for _ in range(6):
                    post_mouse_wheel(chat.list_hwnd, 360)
                    time.sleep(0.03)
                for _ in range(2):
                    post_key(chat.list_hwnd, VK_PRIOR)
                    time.sleep(0.04)
                time.sleep(0.35)

                next_page = self._copy_list_history_once(
                    chat.hwnd, chat.list_hwnd, reset_to_bottom=False
                )
                if next_page == pages[-1]:
                    stale_repeats += 1
                    if stale_repeats >= 2:
                        reached_top = True
                        break
                else:
                    stale_repeats = 0
                    pages.append(next_page)
        finally:
            click_control_center(chat.list_hwnd)
            post_key(chat.list_hwnd, VK_END)

        return pages, reached_top

    def search_in_room(
        self,
        hwnd: int,
        query: str,
        match_index: int = 1,
    ) -> str:
        chat = self._find_chat_controls(hwnd)
        if chat.list_hwnd is None:
            raise KakaoTalkError(f"'{chat.title}' 채팅창에서 대화 내역 컨트롤을 찾지 못했습니다.")

        prev_fg = int(user32.GetForegroundWindow() or 0)
        self._activity.wait_for_idle()
        with cloak_window_invisible(chat.hwnd, anchor_fg=prev_fg), self._clipboard.preserve():
            if not bring_window_to_front(chat.hwnd):
                raise KakaoTalkError(f"'{chat.title}' 채팅창 내 검색을 실행하지 못했습니다.")
            time.sleep(0.06)

            try:
                search_edit = find_in_room_search_edit(chat.hwnd, chat.input_hwnd)
                if search_edit is None:
                    send_hotkey(VK_CONTROL, VK_F)
                    time.sleep(0.22)
                    search_edit = find_in_room_search_edit(chat.hwnd, chat.input_hwnd)

                if search_edit is not None:
                    write_clipboard_text(query)
                    focus_child_control(chat.hwnd, search_edit)
                    user32.SendMessageW(search_edit, EM_SETSEL, 0, -1)
                    user32.SendMessageW(search_edit, WM_PASTE, 0, 0)
                    time.sleep(0.12)
                    for _ in range(max(1, min(20, match_index))):
                        post_key(search_edit, VK_RETURN)
                        time.sleep(0.22)
                else:
                    write_clipboard_text(query)
                    send_hotkey(VK_CONTROL, VK_V)
                    time.sleep(0.12)
                    for _ in range(max(1, min(20, match_index))):
                        send_single_key(VK_RETURN)
                        time.sleep(0.22)

                focus_child_control(chat.hwnd, chat.list_hwnd)
                time.sleep(0.06)
                return self._copy_list_history_once(
                    chat.hwnd, chat.list_hwnd, reset_to_bottom=False
                )
            finally:
                if user32.IsWindow(chat.hwnd):
                    active_search = find_in_room_search_edit(chat.hwnd, chat.input_hwnd)
                    if active_search is not None:
                        user32.SendMessageW(active_search, EM_SETSEL, 0, -1)
                        user32.SendMessageW(active_search, WM_CLEAR, 0, 0)
                        post_key(active_search, VK_ESCAPE)
                        time.sleep(0.04)
                    if user32.IsWindow(chat.hwnd):
                        click_control_center(chat.list_hwnd)
                        post_key(chat.list_hwnd, VK_END)

    def capture_room_attachment(
        self,
        hwnd: int,
        target_hint: str | None = None,
        run_ocr: bool = True,
        save_image: bool = True,
    ) -> CapturedImageData:
        state = discover_kakaotalk_state()
        if state.photo_viewers:
            viewer = state.photo_viewers[0]
            ensure_visible_behind(viewer.hwnd)
            time.sleep(0.06)
            return self._ocr.capture_image_and_ocr(
                viewer.image_hwnd,
                run_ocr=run_ocr,
                save_png=save_image,
                source="photo_viewer",
            )

        if target_hint == "viewer_only":
            raise AttachmentError("현재 열려 있는 카카오톡 사진 뷰어 창이 없습니다.")

        chat = self._find_chat_controls(hwnd)
        if chat.list_hwnd is None:
            raise AttachmentError(f"'{chat.title}' 채팅창에서 대화 영역을 찾지 못했습니다.")

        ensure_visible_behind(chat.hwnd)
        time.sleep(0.06)
        return self._ocr.capture_image_and_ocr(
            chat.list_hwnd,
            run_ocr=run_ocr,
            save_png=save_image,
            source="chat_list_view",
        )

    def draft_to_input(
        self,
        hwnd: int,
        message: str,
        *,
        replace_existing: bool = True,
        bring_to_front: bool = True,
    ) -> int:
        chat = self._find_chat_controls(hwnd)
        if chat.input_hwnd is None:
            raise KakaoTalkError(f"'{chat.title}' 채팅창에서 메시지 입력창(RichEdit)을 찾지 못했습니다.")

        normalized = message.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
        if bring_to_front:
            self._activity.wait_for_idle()
            bring_window_to_front(chat.hwnd)
            time.sleep(0.06)

        is_fg = user32.GetForegroundWindow() == chat.hwnd
        with self._clipboard.preserve():
            write_clipboard_text(normalized)
            if is_fg:
                focus_child_control(chat.hwnd, chat.input_hwnd)
                time.sleep(0.04)

            if replace_existing:
                user32.SendMessageW(chat.input_hwnd, EM_SETSEL, 0, -1)
                time.sleep(0.02)

            if is_fg and user32.GetForegroundWindow() == chat.hwnd:
                send_hotkey(VK_CONTROL, VK_V)
                time.sleep(0.09)
            else:
                user32.SendMessageW(chat.input_hwnd, WM_PASTE, 0, 0)
                time.sleep(0.08)

            length_after = get_control_text_length(chat.input_hwnd)
            if length_after == 0 and normalized:
                if is_fg:
                    if replace_existing:
                        user32.SendMessageW(chat.input_hwnd, EM_SETSEL, 0, -1)
                    user32.SendMessageW(chat.input_hwnd, WM_PASTE, 0, 0)
                    time.sleep(0.04)
                    focus_child_control(chat.hwnd, chat.input_hwnd)
                    if user32.GetForegroundWindow() == chat.hwnd:
                        send_single_key(VK_SPACE)
                        time.sleep(0.03)
                        send_single_key(VK_BACK)
                        time.sleep(0.05)
                    length_after = get_control_text_length(chat.input_hwnd)
                if length_after == 0:
                    raise KakaoTalkError(
                        f"'{chat.title}' 입력창에 초안을 붙여넣지 못했습니다. 창 상태를 확인한 뒤 다시 시도해 주세요."
                    )

        return length_after

    def verify_room_live(self, hwnd: int, expected_title: str) -> str:
        if not user32.IsWindow(hwnd):
            raise SendVerificationError(
                f"대상 채팅창(hwnd={hwnd}, '{expected_title}')이 닫혀 있어 전송을 중단했습니다."
            )
        live_title = get_window_text(hwnd).strip()
        if live_title != expected_title.strip():
            raise SendVerificationError(
                f"채팅방 제목이 변경되었습니다(예상: '{expected_title}', 실제: '{live_title}'). 오발송 방지를 위해 전송을 중단했습니다."
            )
        return live_title

    def send_verified(self, hwnd: int, expected_title: str, message: str) -> tuple[int, bool]:
        self.verify_room_live(hwnd, expected_title)
        chat = self._find_chat_controls(hwnd)
        if chat.input_hwnd is None:
            raise SendVerificationError(f"'{expected_title}' 채팅창에서 입력창을 찾을 수 없습니다.")

        self._activity.wait_for_idle()
        if not bring_window_to_front(chat.hwnd):
            raise SendVerificationError(f"'{expected_title}' 창에 포커스를 주지 못해 전송을 중단했습니다.")
        time.sleep(0.06)

        # Final re-verification right before filling & hitting Enter
        self.verify_room_live(hwnd, expected_title)
        filled_len = self.draft_to_input(
            hwnd,
            message,
            replace_existing=True,
            bring_to_front=True,
        )
        if filled_len == 0:
            raise SendVerificationError("입력창에 메시지가 채워지지 않아 전송을 중단했습니다.")

        focus_child_control(chat.hwnd, chat.input_hwnd)
        time.sleep(0.04)
        send_single_key(VK_RETURN)
        time.sleep(0.14)

        remaining_len = get_control_text_length(chat.input_hwnd)
        return len(message), (remaining_len == 0)
