"""Win32 window, child control, search bar, and photo viewer discovery for KakaoTalk."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import subprocess
from dataclasses import dataclass, field

from kakaotalk_mcp.adapters.outbound.win32_api import (
    PROCESSENTRY32W,
    TH32CS_SNAPPROCESS,
    UOI_NAME,
    WNDENUMPROC,
    get_class_name,
    get_window_text,
    kernel32,
    user32,
)
from kakaotalk_mcp.domain.errors import IsolatedDesktopError, LockedError, NotRunningError
from kakaotalk_mcp.domain.models import ChatWindowSnapshot, KakaoEnvironmentSnapshot


@dataclass
class ChildControlInfo:
    hwnd: int
    visible: bool
    class_name: str
    text: str


@dataclass
class Win32ChatWindow:
    hwnd: int
    title: str
    class_name: str
    visible: bool
    input_hwnd: int | None
    list_hwnd: int | None
    children: list[ChildControlInfo] = field(default_factory=list)


@dataclass
class Win32MainWindow:
    hwnd: int
    title: str
    class_name: str
    visible: bool
    iconic: bool
    children: list[ChildControlInfo] = field(default_factory=list)


@dataclass
class Win32PhotoViewer:
    hwnd: int
    title: str
    class_name: str
    image_hwnd: int


@dataclass
class Win32KakaoState:
    desktop: str
    pids: tuple[int, ...]
    main_window: Win32MainWindow | None
    is_locked: bool
    chat_windows: list[Win32ChatWindow]
    photo_viewers: list[Win32PhotoViewer]
    other_windows_count: int

    def to_snapshot(self) -> KakaoEnvironmentSnapshot:
        return KakaoEnvironmentSnapshot(
            running=bool(self.pids),
            desktop=self.desktop,
            pids=self.pids,
            is_locked=self.is_locked,
            main_hwnd=self.main_window.hwnd if self.main_window else None,
            main_visible=self.main_window.visible if self.main_window else False,
            open_chats=tuple(
                ChatWindowSnapshot(
                    hwnd=w.hwnd,
                    title=w.title,
                    has_input=w.input_hwnd is not None,
                    has_history=w.list_hwnd is not None,
                    visible=w.visible,
                )
                for w in self.chat_windows
            ),
            other_windows_count=self.other_windows_count,
        )


def is_input_class(class_name: str) -> bool:
    low = class_name.lower()
    return "richedit" in low or low == "edit"


def is_list_class(class_name: str) -> bool:
    low = class_name.lower()
    return "eva_vh_listcontrol" in low or "listcontrol" in low


def enum_children(hwnd: int) -> list[ChildControlInfo]:
    items: list[ChildControlInfo] = []

    def _cb(ch: int, _lparam: int) -> bool:
        items.append(
            ChildControlInfo(
                hwnd=int(ch),
                visible=bool(user32.IsWindowVisible(ch)),
                class_name=get_class_name(ch),
                text=get_window_text(ch),
            )
        )
        return True

    user32.EnumChildWindows(hwnd, WNDENUMPROC(_cb), 0)
    return items


def get_desktop_name() -> str:
    hdesk = user32.GetThreadDesktop(kernel32.GetCurrentThreadId())
    if not hdesk:
        return "unknown"
    buf = ctypes.create_unicode_buffer(256)
    needed = wt.DWORD()
    if user32.GetUserObjectInformationW(
        hdesk, UOI_NAME, buf, ctypes.sizeof(buf), ctypes.byref(needed)
    ):
        return buf.value
    return "unknown"


def get_kakaotalk_pids() -> tuple[int, ...]:
    pids: list[int] = []
    invalid_handle = ctypes.c_void_p(-1).value
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap and snap != invalid_handle:
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                if entry.szExeFile.lower() == "kakaotalk.exe":
                    pids.append(int(entry.th32ProcessID))
                ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(snap)

    if pids:
        return tuple(pids)

    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq KakaoTalk.exe", "/FO", "CSV", "/NH"],
            text=True,
            errors="replace",
            stdin=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=1.5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        for line in out.strip().splitlines():
            parts = [p.strip('"') for p in line.split(",")]
            if len(parts) >= 2 and parts[1].isdigit():
                pids.append(int(parts[1]))
    except Exception:
        pass
    return tuple(pids)


def discover_kakaotalk_state() -> Win32KakaoState:
    """Enumerate all KakaoTalk.exe windows and classify main/chat/photo-viewer handles."""
    desktop = get_desktop_name()
    pids = get_kakaotalk_pids()
    pid_set = set(pids)

    raw_windows: list[dict] = []
    if pid_set:
        def _cb(hwnd: int, _lparam: int) -> bool:
            pid = wt.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in pid_set:
                raw_windows.append(
                    {
                        "hwnd": int(hwnd),
                        "visible": bool(user32.IsWindowVisible(hwnd)),
                        "iconic": bool(user32.IsIconic(hwnd)),
                        "class_name": get_class_name(hwnd),
                        "title": get_window_text(hwnd),
                        "children": enum_children(hwnd),
                    }
                )
            return True

        user32.EnumWindows(WNDENUMPROC(_cb), 0)

    main_window: Win32MainWindow | None = None
    is_locked = False
    chat_windows: list[Win32ChatWindow] = []
    photo_viewers: list[Win32PhotoViewer] = []
    other_count = 0

    for w in raw_windows:
        children: list[ChildControlInfo] = w["children"]
        title: str = w["title"]
        cls: str = w["class_name"]

        has_main_child = any(
            "onlinemainview" in c.class_name.lower()
            or "onlinemainview" in c.text.lower()
            or "lockmodeview" in c.class_name.lower()
            or "lockmodeview" in c.text.lower()
            for c in children
        )
        is_main_title = title in ("카카오톡", "KakaoTalk")

        if main_window is None and (is_main_title or has_main_child):
            main_window = Win32MainWindow(
                hwnd=w["hwnd"],
                title=title,
                class_name=cls,
                visible=w["visible"],
                iconic=w["iconic"],
                children=children,
            )
            is_locked = any(
                c.visible
                and ("lockmodeview" in c.class_name.lower() or "lockmodeview" in c.text.lower())
                for c in children
            )
            continue

        if not w["visible"]:
            continue

        input_hwnd = next((c.hwnd for c in children if is_input_class(c.class_name)), None)
        list_hwnd = next((c.hwnd for c in children if is_list_class(c.class_name)), None)

        if title and (input_hwnd is not None or list_hwnd is not None):
            chat_windows.append(
                Win32ChatWindow(
                    hwnd=w["hwnd"],
                    title=title,
                    class_name=cls,
                    visible=True,
                    input_hwnd=input_hwnd,
                    list_hwnd=list_hwnd,
                    children=children,
                )
            )
        elif "eva_window" in cls.lower() and (
            "사진" in title or "이미지" in title or "photo" in title.lower() or "image" in title.lower()
        ):
            best_child = _find_largest_visible_child(children) or w["hwnd"]
            photo_viewers.append(
                Win32PhotoViewer(
                    hwnd=w["hwnd"],
                    title=title,
                    class_name=cls,
                    image_hwnd=best_child,
                )
            )
        else:
            other_count += 1

    return Win32KakaoState(
        desktop=desktop,
        pids=pids,
        main_window=main_window,
        is_locked=is_locked,
        chat_windows=chat_windows,
        photo_viewers=photo_viewers,
        other_windows_count=other_count,
    )


def _find_largest_visible_child(children: list[ChildControlInfo]) -> int | None:
    best_hwnd: int | None = None
    best_area = 0
    for c in children:
        if not c.visible:
            continue
        rect = wt.RECT()
        if user32.GetClientRect(c.hwnd, ctypes.byref(rect)):
            area = max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)
            if area > best_area:
                best_area = area
                best_hwnd = c.hwnd
    return best_hwnd


def ensure_environment_ready(state: Win32KakaoState) -> None:
    if not state.pids:
        raise NotRunningError(
            "KakaoTalk.exe가 실행 중이 아닙니다. PC 카카오톡을 먼저 실행하고 로그인해 주세요."
        )
    if state.main_window is None and not state.chat_windows and state.other_windows_count == 0:
        if state.desktop.lower() != "default":
            raise IsolatedDesktopError(
                f"현재 프로세스가 격리 데스크톱('{state.desktop}')에서 실행 중이라 카카오톡 창에 접근할 수 없습니다. "
                "PowerShell에서 Streamable HTTP 모드(README 참고)로 서버를 실행해 주세요."
            )
        raise NotRunningError(
            "KakaoTalk.exe 프로세스는 실행 중이지만 접근 가능한 창을 찾지 못했습니다. "
            "관리자 권한 실행 여부나 트레이 상태를 확인해 주세요."
        )
    if state.is_locked:
        raise LockedError("카카오톡이 잠금 모드 상태입니다. 잠금을 해제한 뒤 다시 시도해 주세요.")


def find_main_views(main_hwnd: int) -> dict[str, dict[str, int | None] | int | None]:
    """Map OnlineMainView, ContactListView, ChatRoomListView and their Edit/List children."""
    children = enum_children(main_hwnd)
    online_hwnd: int | None = None
    contact_hwnd: int | None = None
    chat_hwnd: int | None = None

    for c in children:
        low = c.text.lower()
        if online_hwnd is None and "onlinemainview" in low:
            online_hwnd = c.hwnd
        elif contact_hwnd is None and "contactlistview" in low:
            contact_hwnd = c.hwnd
        elif chat_hwnd is None and "chatroomlistview" in low:
            chat_hwnd = c.hwnd

    def _collect(view_hwnd: int | None) -> dict[str, int | None]:
        if view_hwnd is None:
            return {"view": None, "edit": None, "search_list": None, "list_ctrl": None}
        view_children = enum_children(view_hwnd)
        edit_hwnd = next((c.hwnd for c in view_children if c.class_name.lower() == "edit"), None)
        search_list = next(
            (c.hwnd for c in view_children if "searchlistctrl" in c.text.lower()),
            None,
        )
        list_ctrl = next(
            (
                c.hwnd
                for c in view_children
                if ("chatroomlistctrl" in c.text.lower() or "contactlistctrl" in c.text.lower())
                and c.visible
            ),
            None,
        )
        return {
            "view": view_hwnd,
            "edit": edit_hwnd,
            "search_list": search_list,
            "list_ctrl": list_ctrl,
        }

    return {
        "online": online_hwnd,
        "friends": _collect(contact_hwnd),
        "chats": _collect(chat_hwnd),
    }


def find_in_room_search_edit(chat_hwnd: int, input_hwnd: int | None) -> int | None:
    """Locate the in-room Ctrl+F search Edit control (distinct from the bottom message input)."""
    for c in enum_children(chat_hwnd):
        if c.hwnd == input_hwnd or not c.visible:
            continue
        cls = c.class_name.lower()
        if cls == "edit" or "richedit" in cls:
            return c.hwnd
    return None
