"""In-memory hexagonal test fakes implementing KakaoTalk ports."""

from __future__ import annotations

import contextlib
from typing import ContextManager, Iterator, Literal

from kakaotalk_mcp.domain.errors import (
    RoomNotFoundError,
    SendVerificationError,
)
from kakaotalk_mcp.domain.models import (
    ChatWindowSnapshot,
    KakaoEnvironmentSnapshot,
    MainListRow,
    ProbeCheck,
    ProbeReport,
)
from kakaotalk_mcp.ports.interfaces import (
    CapturedImageData,
    ResolvedRoomHandle,
    SearchScope,
)


class FakeKakaoAutomationAdapter:
    """Deterministic in-memory fake for testing ChatReaderService and ChatWriterService."""

    def __init__(self) -> None:
        self.env = KakaoEnvironmentSnapshot(
            running=True,
            desktop="Default",
            pids=(1234,),
            is_locked=False,
            main_hwnd=100,
            main_visible=True,
            open_chats=(
                ChatWindowSnapshot(hwnd=2001, title="나와의 채팅", has_input=True, has_history=True),
            ),
            other_windows_count=0,
        )
        self.main_rows: list[MainListRow] = [
            MainListRow(
                title="나와의 채팅",
                member_count=None,
                preview="메모",
                timestamp="오후 2:00",
                unread_count=None,
                click_x=100,
                click_y=40,
                raw_text="나와의 채팅 메모 오후 2:00",
            ),
            MainListRow(
                title="가족톡",
                member_count=4,
                preview="주말에 모이나요?",
                timestamp="오후 3:15",
                unread_count=3,
                click_x=100,
                click_y=120,
                raw_text="가족톡 4 주말에 모이나요? 오후 3:15 3",
            ),
        ]
        self.closed_rooms: dict[str, tuple[int, str, list[str]]] = {
            "가족톡": (
                2002,
                "chats",
                [
                    "2026년 12월 15일 화요일\n[엄마] [오후 3:10] 이번 주 일요일 어때?\n[나] [오후 3:15] 좋아요!",
                    "2026년 12월 14일 월요일\n[동생] [오후 8:00] 다들 잘 지내죠?\n2026년 12월 15일 화요일\n[엄마] [오후 3:10] 이번 주 일요일 어때?",
                ],
            ),
        }
        self.open_room_pages: dict[int, list[str]] = {
            2001: [
                "2026년 12월 15일 화요일\n[장우익] [오후 1:00] 오늘 할 일\n[장우익] [오후 2:00] 메모",
            ]
        }
        self.live_titles: dict[int, str] = {2001: "나와의 채팅"}
        self.closed_on_exit: list[int] = []
        self.guard_calls: list[tuple[bool, bool]] = []
        self.drafted: list[tuple[int, str, bool, bool]] = []
        self.sent_calls: list[tuple[int, str, str]] = []
        self.search_hits: dict[int, str] = {
            2001: "2026년 12월 10일 목요일\n[장우익] [오전 9:00] 중요한 계약서 확인"
        }

    def get_environment(self) -> KakaoEnvironmentSnapshot:
        return self.env

    def run_concurrency_probe(self) -> ProbeReport:
        return ProbeReport(
            desktop=self.env.desktop,
            running=self.env.running,
            is_locked=self.env.is_locked,
            main_hwnd=self.env.main_hwnd,
            open_chats_count=len(self.env.open_chats),
            checks=(ProbeCheck("fake_probe", True, "ok"),),
        )

    @contextlib.contextmanager
    def guard_session(
        self,
        *,
        restore_focus: bool = True,
        keep_open: bool = False,
    ) -> Iterator[list[int]]:
        self.guard_calls.append((restore_focus, keep_open))
        tracker: list[int] = []
        try:
            yield tracker
        finally:
            if not keep_open:
                for hwnd in tracker:
                    self.closed_on_exit.append(hwnd)
                    self.live_titles.pop(hwnd, None)

    def scan_main_list(
        self,
        tab: Literal["chats", "friends"] = "chats",
        scroll_pages: int = 1,
    ) -> list[MainListRow]:
        return list(self.main_rows)

    def resolve_room(
        self,
        chat_name: str,
        *,
        auto_open: bool = True,
        search_in: SearchScope = "auto",
        bring_to_front: bool = False,
        auto_opened_tracker: list[int] | None = None,
    ) -> ResolvedRoomHandle:
        for w in self.env.open_chats:
            if chat_name.lower() in w.title.lower():
                return ResolvedRoomHandle(
                    hwnd=w.hwnd,
                    title=w.title,
                    has_input=w.has_input,
                    has_history=w.has_history,
                    auto_opened=False,
                    opened_via="already_open",
                )
        if auto_open and chat_name in self.closed_rooms:
            hwnd, via, pages = self.closed_rooms[chat_name]
            self.open_room_pages[hwnd] = pages
            self.live_titles[hwnd] = chat_name
            if auto_opened_tracker is not None:
                auto_opened_tracker.append(hwnd)
            return ResolvedRoomHandle(
                hwnd=hwnd,
                title=chat_name,
                has_input=True,
                has_history=True,
                auto_opened=True,
                opened_via=via,
            )
        raise RoomNotFoundError(f"'{chat_name}' 방을 찾지 못했습니다.")

    def focus_window(self, hwnd: int) -> bool:
        return hwnd in self.live_titles

    def read_room_pages(self, hwnd: int, load_more_pages: int = 0) -> tuple[list[str], bool]:
        pages = self.open_room_pages.get(hwnd, [])
        if load_more_pages <= 0:
            return pages[:1], False
        take = min(len(pages), load_more_pages + 1)
        reached_top = load_more_pages >= len(pages)
        return pages[:take], reached_top

    def search_in_room(self, hwnd: int, query: str, match_index: int = 1) -> str:
        return self.search_hits.get(hwnd, "")

    def capture_room_attachment(
        self,
        hwnd: int,
        target_hint: str | None = None,
        run_ocr: bool = True,
        save_image: bool = True,
    ) -> CapturedImageData:
        return CapturedImageData(
            width=800,
            height=600,
            bgra=b"\x00" * (800 * 600 * 4),
            ocr_text="영수증 합계 15,000원" if run_ocr else "",
            image_path="C:\\temp\\att_test.png" if save_image else None,
            source="photo_viewer" if target_hint == "viewer_only" else "chat_list_view",
        )

    def draft_to_input(
        self,
        hwnd: int,
        message: str,
        *,
        replace_existing: bool = True,
        bring_to_front: bool = True,
    ) -> int:
        self.drafted.append((hwnd, message, replace_existing, bring_to_front))
        return len(message)

    def verify_room_live(self, hwnd: int, expected_title: str) -> str:
        live = self.live_titles.get(hwnd)
        if live != expected_title:
            raise SendVerificationError(f"제목 불일치: expected={expected_title}, actual={live}")
        return live

    def send_verified(self, hwnd: int, expected_title: str, message: str) -> tuple[int, bool]:
        self.verify_room_live(hwnd, expected_title)
        self.sent_calls.append((hwnd, expected_title, message))
        return len(message), True
